# 🔄 rsync backup utility

A simple macOS app to easily backup your data with rsync. Features a clean GUI with progress tracking, speed estimation, and automatic logging.

## 🎯 Requirements

- **uv** - Python package manager ([install here](https://docs.astral.sh/uv/))
- macOS (tested on Tahoe)

## 🛠️ Development

To check and reformat the code with ruff:

```bash
ruff check --select I,F401 --fix rsync_backup_utility.py && ruff format rsync_backup_utility.py
```

## ⚙️ Configuration

Edit the `RSYNC_COMMAND` variable in `rsync_backup_utility.py` to configure your source/destination paths and rsync options.

## 🚀 Deployment

Run the deployment script to package the app:

```bash
./deploy_to_bundle.sh
```

This will:
- Unpack the app bundle
- Copy the Python script into the app
- Create a compressed zip file for distribution
- Open Finder at the app location

Finder will open in a directory containing:
- **The .app file** - Ready to be tested locally or dragged to your Applications folder
- **The .zip file** - Ready to be sent to other users for distribution

**Note**: The app bundle is courtesy of [Platypus](https://sveinbjorn.org/platypus), a fantastic tool for creating native macOS apps from scripts.

## 📝 Logs

Backup logs are automatically saved to `~/.rsync_backups_logs/` organized by date (e.g., `2026/01/`). You can open the logs folder from the application itself.

Log filenames follow this pattern:
- **In progress**: `inprogress_YYYY-MM-DD-HH-MM-SS_out.txt` / `_err.txt`
- **Success**: `YYYY-MM-DD-HH-MM-SS_successful_out.txt` / `_err.txt`
- **Failed**: `YYYY-MM-DD-HH-MM-SS_failedN_out.txt` / `_err.txt` (where N is the exit code)

## ⚠️ Disclaimer

This is a personal project I made for my own use. It's not really meant to be distributed or used by others, but feel free to adapt it if you find it useful! 😄 Also, a lot of ✨ vibe coding ✨ was used.

## 📄 License

This project is licensed under the GNU General Public License v3.0 (GPL-3.0).
