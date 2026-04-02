#!/bin/bash

LABEL="com.linkedin-outreach.daily"
REPO_PATH="$(cd "$(dirname "$0")/.." && pwd)"
STDOUT_LOG="$REPO_PATH/logs/scheduler_stdout.log"
STDERR_LOG="$REPO_PATH/logs/scheduler_stderr.log"

echo "=== LinkedIn Outreach Scheduler Status ==="
echo ""

# Check if the job is loaded
if launchctl list | grep -q "$LABEL"; then
    echo "Status: LOADED (job is active)"
    echo ""
    # Show last exit code / PID from launchctl
    launchctl list "$LABEL" 2>/dev/null || true
else
    echo "Status: NOT LOADED (run install.sh to activate)"
fi

echo ""
echo "=== Last 20 lines of stdout log ==="
if [ -f "$STDOUT_LOG" ]; then
    tail -20 "$STDOUT_LOG"
else
    echo "(no stdout log yet — job hasn't run)"
fi

echo ""
echo "=== Last 20 lines of stderr log ==="
if [ -f "$STDERR_LOG" ]; then
    tail -20 "$STDERR_LOG"
else
    echo "(no stderr log yet)"
fi
