#!/usr/bin/env bash
# setup.sh — One-command setup for LinkedIn Outreach
# Usage: bash setup.sh
# Safe to re-run (idempotent).

set -euo pipefail

# ── Colours ───────────────────────────────────────────────────────────────────
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
RESET='\033[0m'

info()    { printf "${GREEN}[setup]${RESET} %s\n" "$*"; }
warn()    { printf "${YELLOW}[setup]${RESET} %s\n" "$*"; }
error()   { printf "${RED}[setup] ERROR:${RESET} %s\n" "$*" >&2; }
header()  { printf "\n${BOLD}%s${RESET}\n" "$*"; }

# ── Resolve project root (directory containing this script) ───────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

header "LinkedIn Outreach — Setup"

# ── 1. Check Python 3.9+ ──────────────────────────────────────────────────────
info "Checking Python version..."

PYTHON_BIN=""
# Check versioned binaries first (most specific), then generic names, then common paths
for candidate in \
    python3.13 python3.12 python3.11 python3.10 python3.9 \
    python3 python \
    /usr/local/bin/python3 /opt/homebrew/bin/python3 \
    /usr/local/bin/python3.13 /opt/homebrew/bin/python3.13; do
    if command -v "$candidate" &>/dev/null 2>&1 || [ -x "$candidate" ]; then
        major=$("$candidate" -c "import sys; print(sys.version_info.major)" 2>/dev/null || echo 0)
        minor=$("$candidate" -c "import sys; print(sys.version_info.minor)" 2>/dev/null || echo 0)
        if [ "$major" -ge 3 ] && [ "$minor" -ge 9 ]; then
            version_output=$("$candidate" --version 2>&1)
            PYTHON_BIN="$candidate"
            info "Found $version_output (at $(command -v "$candidate" 2>/dev/null || echo "$candidate"))"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    error "Python 3.9 or higher is required but was not found."
    error "Install it from https://www.python.org/downloads/ or via your package manager:"
    error "  macOS:  brew install python@3.11"
    error "  Ubuntu: sudo apt install python3.11"
    exit 1
fi

# ── 2. Create virtual environment ─────────────────────────────────────────────
VENV_DIR="$SCRIPT_DIR/venv"
if [ -d "$VENV_DIR" ]; then
    info "Virtual environment already exists at venv/ — skipping creation."
else
    info "Creating virtual environment at venv/..."
    "$PYTHON_BIN" -m venv "$VENV_DIR"
    info "Virtual environment created."
fi

VENV_PYTHON="$VENV_DIR/bin/python"
VENV_PIP="$VENV_DIR/bin/pip"

# ── 3. Install Python dependencies ────────────────────────────────────────────
info "Installing Python dependencies from requirements.txt..."
"$VENV_PIP" install --upgrade pip --quiet
"$VENV_PIP" install -r requirements.txt --quiet
info "Dependencies installed."

# ── 4. Install Playwright Chromium browser ────────────────────────────────────
info "Installing Playwright Chromium browser..."
"$VENV_DIR/bin/playwright" install chromium
info "Chromium installed."

# ── 5. Create data/ and logs/ directories ─────────────────────────────────────
info "Ensuring data/ and logs/ directories exist..."
mkdir -p "$SCRIPT_DIR/data"
mkdir -p "$SCRIPT_DIR/logs"
info "Directories ready."

# ── 6. Initialise SQLite database (only if it doesn't exist yet) ──────────────
DB_PATH="$SCRIPT_DIR/data/contacts.db"
if [ -f "$DB_PATH" ]; then
    info "Database already exists at data/contacts.db — skipping init."
else
    info "Initialising SQLite database at data/contacts.db..."
    "$VENV_PYTHON" -c "import sys; sys.path.insert(0, '$SCRIPT_DIR'); import db; db.init_db('$DB_PATH')"
    info "Database initialised."
fi

# ── 7. Done — print next steps ────────────────────────────────────────────────
printf "\n"
printf "${GREEN}${BOLD}Setup complete!${RESET}\n"
printf "\n"
printf "${BOLD}Next steps:${RESET}\n"
printf "  1. Import your contact CSV:\n"
printf "       ${YELLOW}venv/bin/python import_contacts.py your_contacts.csv${RESET}\n"
printf "\n"
printf "  2. Edit the message template (keep under ~270 chars):\n"
printf "       ${YELLOW}nano message_template.txt${RESET}\n"
printf "\n"
printf "  3. Preview a dry run (no requests sent):\n"
printf "       ${YELLOW}venv/bin/python run.py --dry-run${RESET}\n"
printf "\n"
printf "  4. Run the outreach:\n"
printf "       ${YELLOW}venv/bin/python run.py${RESET}\n"
printf "\n"
printf "Run ${YELLOW}venv/bin/python tracker.py status${RESET} at any time to check progress.\n"
printf "\n"
printf "Tip: run  ${YELLOW}source venv/bin/activate${RESET}  once per terminal session to use\n"
printf "     plain 'python' and 'playwright' commands without the venv/bin/ prefix.\n"
