#!/usr/bin/env -S uv run --script
# Format: ruff check --select I,F401 --fix rsync_backup_utility.py && ruff format rsync_backup_utility.py

# /// script
# requires-python = ">=3.12"
# dependencies = [
# ]
# ///

import queue
import re
import shlex
import subprocess
import threading
import time
import tkinter as tk
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import IntEnum
from pathlib import Path
from tkinter import messagebox, ttk

UPDATE_BYTES_THRESHOLD = 100_000_000  # Minimum byte change to trigger update
TIME_AVERAGE_WINDOW_SIZE = 25  # Number of samples for moving average
LOGS_DIRECTORY = Path.home() / ".rsync_backups_logs"

RSYNC_COMMAND = """
rsync -avz
      --delete
      --delete-excluded
      --no-inc-recursive
      --info=progress2
      --exclude Library/
      --include /.zsh*
      --include /.bash*
      --exclude /.*
      /Users/berzano.dc/Devel/de-cf-dnalib/
      /tmp/TestDirectoryBackup2/
"""


@dataclass
class BackupStatus:
    """Status of last backup process"""

    exitcode: int
    time_taken_seconds: int
    data_transferred_bytes: int


class UserInterfaceUpdateType(IntEnum):
    INIT = 0
    STATUS = 1
    START_INDETERMINATE = 2
    SWITCH_DETERMINATE = 3
    PROGRESS = 4
    COMPLETE = 5


backup_in_progress = False
update_queue = queue.Queue()
time_estimates = deque(maxlen=TIME_AVERAGE_WINDOW_SIZE)
rsync_process = None
LAST_BACKUP_STATUS: BackupStatus | None = None


def format_bytes(bytes_val: int) -> tuple[float, str]:
    """Convert bytes to most appropriate unit (k, M, G, T)

    Args:
        bytes_val: Number of bytes as integer

    Returns:
        Tuple of (value, unit) where value is float with 2 decimals
    """
    if bytes_val < 1000:
        return (float(bytes_val), "bytes")
    elif bytes_val < 1_000_000:
        return (bytes_val / 1000, "kB")
    elif bytes_val < 1_000_000_000:
        return (bytes_val / 1_000_000, "MB")
    elif bytes_val < 1_000_000_000_000:
        return (bytes_val / 1_000_000_000, "GB")
    else:
        return (bytes_val / 1_000_000_000_000, "TB")


def format_seconds(seconds: float) -> str:
    """Format seconds into human-readable time string

    Args:
        seconds: Number of seconds as float

    Returns:
        Formatted string like '1h 3min 4s' or '5d 1h 0min 4s'
        Leading zero components are omitted, but zeros after first non-zero are kept
    """
    total_secs = int(seconds)

    days = total_secs // 86400
    hours = (total_secs % 86400) // 3600
    minutes = (total_secs % 3600) // 60
    secs = total_secs % 60

    parts = []
    started = False

    if days > 0:
        parts.append(f"{days}d")
        started = True

    if started or hours > 0:
        parts.append(f"{hours}h")
        started = True

    if started or minutes > 0:
        parts.append(f"{minutes}min")
        started = True

    parts.append(f"{secs}s")

    return " ".join(parts)


def run_rsync():
    global backup_in_progress, rsync_process, LAST_BACKUP_STATUS
    backup_in_progress = True
    update_queue.put((UserInterfaceUpdateType.STATUS, "Collecting file list..."))
    update_queue.put((UserInterfaceUpdateType.START_INDETERMINATE, None))

    # Track backup metrics
    backup_start_time = time.time()
    bytes_transferred = 0

    # Create log directory structure
    now_utc = datetime.now(timezone.utc)
    timestamp = now_utc.strftime("%Y-%m-%d-%H-%M-%S")
    log_subdir = LOGS_DIRECTORY / now_utc.strftime("%Y/%m")
    log_subdir.mkdir(parents=True, exist_ok=True)

    stdout_log_inprogress = log_subdir / f"inprogress_{timestamp}_out.txt"
    stderr_log_inprogress = log_subdir / f"inprogress_{timestamp}_err.txt"

    command = shlex.split(RSYNC_COMMAND)

    # Start in indeterminate mode
    is_determinate = False
    start_time = None

    with (
        open(stdout_log_inprogress, "w") as out_f,
        open(stderr_log_inprogress, "w") as err_f,
    ):
        rsync_process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=err_f, text=True
        )
        process = rsync_process
        old_bytes = -1
        while True:
            output = process.stdout.readline()
            if output:
                # Write to log file
                out_f.write(output)
                out_f.flush()

                if output.startswith(" "):
                    # Match: "     56,101,136   0%   ..." -> captures bytes and percentage
                    if match := re.search(r"\s+([\d,]+)\s+(\d+)%", output):
                        bytes_str = match.group(1).replace(",", "")
                        bytes_transferred = int(bytes_str)
                        pct = int(match.group(2))

                        if not is_determinate:
                            update_queue.put(
                                (UserInterfaceUpdateType.SWITCH_DETERMINATE, None)
                            )
                            is_determinate = True
                            start_time = time.time()
                        if bytes_transferred - old_bytes > UPDATE_BYTES_THRESHOLD:
                            old_bytes = bytes_transferred
                            elapsed_seconds = (
                                time.time() - start_time if start_time else 0
                            )
                            update_queue.put(
                                (
                                    UserInterfaceUpdateType.PROGRESS,
                                    (pct, bytes_transferred, elapsed_seconds),
                                )
                            )
            if process.poll() is not None:
                break

    # Calculate metrics
    time_taken = int(time.time() - backup_start_time)
    exit_code = process.returncode

    # Save last backup status
    LAST_BACKUP_STATUS = BackupStatus(
        exitcode=exit_code,
        time_taken_seconds=time_taken,
        data_transferred_bytes=bytes_transferred,
    )

    # Rename log files based on exit code
    if exit_code == 0:
        status_suffix = "successful"
    else:
        status_suffix = f"failed{exit_code}"

    stdout_log_final = log_subdir / f"{timestamp}_{status_suffix}_out.txt"
    stderr_log_final = log_subdir / f"{timestamp}_{status_suffix}_err.txt"

    if stdout_log_inprogress.exists():
        stdout_log_inprogress.rename(stdout_log_final)
    if stderr_log_inprogress.exists():
        stderr_log_inprogress.rename(stderr_log_final)

    update_queue.put((UserInterfaceUpdateType.INIT, None))
    backup_in_progress = False


def start_or_stop_backup():
    global rsync_process
    if backup_in_progress:
        start_button.config(state="disabled")
        if rsync_process and rsync_process.poll() is None:
            rsync_process.terminate()
    else:
        start_button.config(text="Stop Backup")
        threading.Thread(target=run_rsync, daemon=True).start()


def open_logs_directory():
    """Open the logs directory in Finder"""
    LOGS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["open", str(LOGS_DIRECTORY)])  # opens with Finder on macOS


def reset_ui_to_initial_state():
    """Reset progress bar and status label to initial values"""
    progress_bar.stop()
    progress_bar.configure(mode="indeterminate")
    progress_bar["value"] = 0

    # Show last backup info if available
    start_text = "Press the button to start backup"
    if LAST_BACKUP_STATUS:
        status = LAST_BACKUP_STATUS
        bytes_val, bytes_unit = format_bytes(status.data_transferred_bytes)
        time_str = format_seconds(status.time_taken_seconds)
        exit_str = (
            "Success" if status.exitcode == 0 else f"Failed (exit {status.exitcode})"
        )
        status_text = f"Last backup: {exit_str} - {bytes_val:.2f} {bytes_unit} in {time_str}\n{start_text}"
    else:
        status_text = start_text

    status_label.config(text=status_text)
    start_button.config(text="Start Backup", state="normal")
    time_estimates.clear()


def process_queue():
    """Process messages from worker thread and update GUI"""
    try:
        while True:
            msg_type, value = update_queue.get_nowait()

            if msg_type == UserInterfaceUpdateType.STATUS:
                status_label.config(text=value)
            elif msg_type == UserInterfaceUpdateType.START_INDETERMINATE:
                progress_bar.start(10)
            elif msg_type == UserInterfaceUpdateType.SWITCH_DETERMINATE:
                progress_bar.stop()
                progress_bar.configure(mode="determinate", maximum=100)
            elif msg_type == UserInterfaceUpdateType.PROGRESS:
                pct, bytes_transferred, elapsed_seconds = value
                progress_bar["value"] = pct

                # Format bytes
                bytes_val, bytes_unit = format_bytes(bytes_transferred)

                # Calculate estimated time remaining
                if pct > 0:
                    total_seconds = elapsed_seconds * 100 / pct
                    remaining_seconds = int(total_seconds - elapsed_seconds)

                    # Add to moving average
                    time_estimates.append(remaining_seconds)
                    avg_remaining = int(sum(time_estimates) / len(time_estimates))

                    time_str = f" - {format_seconds(avg_remaining)} left"
                else:
                    time_str = ""

                status_label.config(
                    text=f"{pct}% ({bytes_val:.2f} {bytes_unit}){time_str}"
                )
            elif msg_type == UserInterfaceUpdateType.COMPLETE:
                progress_bar.configure(mode="determinate", maximum=100)
                progress_bar["value"] = 100
                status_label.config(text="100%")
            elif msg_type == UserInterfaceUpdateType.INIT:
                reset_ui_to_initial_state()
    except queue.Empty:
        pass

    # Schedule next check
    root.after(100, process_queue)


def on_closing():
    if backup_in_progress:
        if messagebox.askokcancel(
            "Quit", "A backup is in progress. Do you really want to quit?"
        ):
            root.destroy()
    else:
        root.destroy()


# Create GUI window
root = tk.Tk()
root.title("rsync backup utility")
root.resizable(False, False)
root.protocol("WM_DELETE_WINDOW", on_closing)

# Apply aqua theme
style = ttk.Style()
# Available tk themes: ('aqua', 'clam', 'alt', 'default', 'classic')
# print("Available tk themes:", style.theme_names())
style.theme_use("alt")

# Status Label
status_label = tk.Label(
    root, text="Press the button to start backup", font=("Arial", 12)
)
status_label.pack(pady=5)

# Progress Bar
progress_bar = ttk.Progressbar(root, mode="indeterminate", length=400, maximum=100)
progress_bar.pack(pady=10, padx=20)

# Buttons frame
buttons_frame = tk.Frame(root)
buttons_frame.pack(pady=10)

# Start Button
start_button = tk.Button(buttons_frame, text="not set", command=start_or_stop_backup)
start_button.pack(side=tk.LEFT, padx=5)

# Open Logs Button
logs_button = tk.Button(buttons_frame, text="Open Logs", command=open_logs_directory)
logs_button.pack(side=tk.LEFT, padx=5)

# Set initial UI state
reset_ui_to_initial_state()

# Center window on screen
root.update_idletasks()
window_width = root.winfo_width()
window_height = root.winfo_height()
screen_width = root.winfo_screenwidth()
screen_height = root.winfo_screenheight()
x = (screen_width // 2) - (window_width // 2)
y = (screen_height // 2) - (window_height // 2)
root.geometry(f"+{x}+{y}")

# Bring window to front and focus
root.lift()
root.attributes("-topmost", True)
root.after_idle(root.attributes, "-topmost", False)
root.focus_force()

# Start queue processor
root.after(100, process_queue)

# Start the GUI loop
root.mainloop()
