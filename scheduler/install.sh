#!/bin/bash
set -e

# Detect paths
PYTHON3_PATH="$(which python3)"
REPO_PATH="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_TEMPLATE="$REPO_PATH/scheduler/com.linkedin-outreach.daily.plist"
LAUNCH_AGENTS_DIR="$HOME/Library/LaunchAgents"
PLIST_DEST="$LAUNCH_AGENTS_DIR/com.linkedin-outreach.daily.plist"
LABEL="com.linkedin-outreach.daily"

echo "Installing LinkedIn Outreach daily scheduler..."
echo "  Python: $PYTHON3_PATH"
echo "  Repo:   $REPO_PATH"

# Validate python3 exists
if [ -z "$PYTHON3_PATH" ]; then
    echo "ERROR: python3 not found in PATH. Install Python 3 and retry."
    exit 1
fi

# Ensure LaunchAgents dir exists
mkdir -p "$LAUNCH_AGENTS_DIR"

# Ensure logs dir exists
mkdir -p "$REPO_PATH/logs"

# Fill in paths into plist template
sed -e "s|__PYTHON3_PATH__|$PYTHON3_PATH|g" \
    -e "s|__REPO_PATH__|$REPO_PATH|g" \
    "$PLIST_TEMPLATE" > "$PLIST_DEST"

echo "  Plist:  $PLIST_DEST"

# Unload existing job if already loaded (suppress errors)
MACOS_MAJOR="$(sw_vers -productVersion | cut -d. -f1)"
if [ "$MACOS_MAJOR" -ge 13 ]; then
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$PLIST_DEST"
else
    launchctl unload "$PLIST_DEST" 2>/dev/null || true
    launchctl load "$PLIST_DEST"
fi

echo ""
echo "Scheduler installed successfully."
echo "The job will run daily at 12:00 PM (noon)."
echo "Logs will be written to:"
echo "  $REPO_PATH/logs/scheduler_stdout.log"
echo "  $REPO_PATH/logs/scheduler_stderr.log"
echo ""
echo "To check status:   $REPO_PATH/scheduler/status.sh"
echo "To uninstall:      $REPO_PATH/scheduler/uninstall.sh"
