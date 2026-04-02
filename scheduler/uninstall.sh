#!/bin/bash
set -e

LABEL="com.linkedin-outreach.daily"
PLIST_DEST="$HOME/Library/LaunchAgents/com.linkedin-outreach.daily.plist"

echo "Uninstalling LinkedIn Outreach daily scheduler..."

MACOS_MAJOR="$(sw_vers -productVersion | cut -d. -f1)"
if [ "$MACOS_MAJOR" -ge 13 ]; then
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null && echo "  Job unloaded." || echo "  Job was not loaded (already stopped)."
else
    launchctl unload "$PLIST_DEST" 2>/dev/null && echo "  Job unloaded." || echo "  Job was not loaded (already stopped)."
fi

if [ -f "$PLIST_DEST" ]; then
    rm "$PLIST_DEST"
    echo "  Plist removed: $PLIST_DEST"
else
    echo "  Plist not found (already removed)."
fi

echo ""
echo "Scheduler uninstalled. Log files (if any) are preserved in logs/."
