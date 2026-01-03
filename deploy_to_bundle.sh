#!/bin/bash

set -e

# Create temporary directory
TEMP_DIR=$(mktemp -d)
echo "Created temporary directory: $TEMP_DIR"

# Unpack the bundle.zip file
echo "Unpacking bundle.zip..."
unzip -q bundle.zip -d "$TEMP_DIR"

# Find the .app bundle (exclude __MACOSX metadata directories)
APP_BUNDLE=$(find "$TEMP_DIR" -name "*.app" -type d ! -path "*/__MACOSX/*" -print -quit)

if [ -z "$APP_BUNDLE" ]; then
    echo "Error: No .app bundle found in bundle.zip"
    exit 1
fi

echo "Found app bundle: $APP_BUNDLE"

# Find Resources directory containing a file named 'script'
RESOURCES_DIR=$(find "$APP_BUNDLE" -type d -name "Resources" -exec test -f "{}/script" \; -print -quit)

if [ -z "$RESOURCES_DIR" ]; then
    echo "Error: Could not find Resources directory with 'script' file"
    exit 1
fi

echo "Found Resources directory: $RESOURCES_DIR"

# Copy the Python script to Resources directory
echo "Copying rsync_backup_utility.py to $RESOURCES_DIR..."
cp rsync_backup_utility.py "$RESOURCES_DIR/"

# Make the script executable
echo "Making rsync_backup_utility.py executable..."
chmod +x "$RESOURCES_DIR/rsync_backup_utility.py"

# Get the app name without .app extension
APP_NAME=$(basename "$APP_BUNDLE" .app)
APP_NAME_UNDERSCORES=$(echo "$APP_NAME" | tr ' ' '_')

# Create zip file with maximum compression
ZIP_FILE="$TEMP_DIR/${APP_NAME_UNDERSCORES}.zip"
echo "Creating compressed zip file: $ZIP_FILE"

# Change to temp directory to ensure .app is at root of zip
cd "$TEMP_DIR"
zip -r -9 -q "$ZIP_FILE" "$(basename "$APP_BUNDLE")"

echo "Deployment complete!"
echo "Opening Finder at: $TEMP_DIR"

# Open Finder at the directory containing the .app bundle
open "$TEMP_DIR"
