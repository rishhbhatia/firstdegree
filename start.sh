#!/usr/bin/env bash
# start.sh — Single entry point for LinkedIn Outreach.
# Usage: bash start.sh
#
# First run:   detects missing venv → runs setup.sh → drops into wizard
# No contacts: detects empty DB → drops into wizard
# Returning:   shows main menu

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── Colours ────────────────────────────────────────────────────────────────────
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
DIM='\033[2m'
RESET='\033[0m'

PYTHON="$SCRIPT_DIR/venv/bin/python"
DB_PATH="$SCRIPT_DIR/data/contacts.db"

# ── Helpers ────────────────────────────────────────────────────────────────────
divider() { printf "${DIM}─────────────────────────────────────${RESET}\n"; }

pending_count() {
    "$PYTHON" -c "
import sqlite3, sys
try:
    c = sqlite3.connect('$DB_PATH')
    print(c.execute(\"SELECT COUNT(*) FROM contacts WHERE status='pending'\").fetchone()[0])
except Exception:
    print(0)
" 2>/dev/null || echo 0
}

total_count() {
    "$PYTHON" -c "
import sqlite3
try:
    c = sqlite3.connect('$DB_PATH')
    print(c.execute('SELECT COUNT(*) FROM contacts').fetchone()[0])
except Exception:
    print(0)
" 2>/dev/null || echo 0
}

# ── 1. First-run: setup if venv is missing ─────────────────────────────────────
if [ ! -f "$PYTHON" ]; then
    printf "\n${BOLD}First run detected — running one-time setup...${RESET}\n\n"
    bash "$SCRIPT_DIR/setup.sh"
    printf "\n"
fi

# ── 2. No contacts: drop straight into wizard ──────────────────────────────────
if [ "$(total_count)" -eq 0 ]; then
    printf "\n${BOLD}No contacts found — launching setup wizard...${RESET}\n\n"
    "$PYTHON" "$SCRIPT_DIR/setup_wizard.py"
    exit 0
fi

# ── 3. Main menu ───────────────────────────────────────────────────────────────
while true; do
    pending=$(pending_count)

    printf "\n"
    printf "${BOLD}LinkedIn Outreach${RESET}\n"
    divider
    printf "  ${GREEN}[1]${RESET} Run today's outreach       ${DIM}(${pending} pending)${RESET}\n"
    printf "  ${GREEN}[2]${RESET} Check status\n"
    printf "  ${GREEN}[3]${RESET} Start a new campaign\n"
    printf "  ${GREEN}[4]${RESET} Edit message template\n"
    printf "  ${GREEN}[5]${RESET} Import more contacts\n"
    printf "  ${GREEN}[6]${RESET} Re-run setup wizard\n"
    printf "  ${GREEN}[7]${RESET} Install daily scheduler\n"
    printf "  ${GREEN}[q]${RESET} Quit\n"
    divider
    printf "Choose: "
    read -r choice

    case "$choice" in

        # ── Run outreach ───────────────────────────────────────────────────────
        1)
            printf "\nHow many requests today? [press Enter for default 18]: "
            read -r limit
            if [[ -n "$limit" && "$limit" =~ ^[0-9]+$ ]]; then
                "$PYTHON" "$SCRIPT_DIR/run.py" --limit "$limit"
            else
                "$PYTHON" "$SCRIPT_DIR/run.py"
            fi
            ;;

        # ── Status ─────────────────────────────────────────────────────────────
        2)
            printf "\n"
            "$PYTHON" "$SCRIPT_DIR/tracker.py" status
            printf "\n"
            divider
            printf "  ${GREEN}[1]${RESET} Show pending contacts\n"
            printf "  ${GREEN}[2]${RESET} Show contacted\n"
            printf "  ${GREEN}[3]${RESET} Show failed / retry them\n"
            printf "  ${GREEN}[4]${RESET} View run logs\n"
            printf "  ${GREEN}[b]${RESET} Back\n"
            divider
            printf "Choose: "
            read -r sub
            case "$sub" in
                1) "$PYTHON" "$SCRIPT_DIR/tracker.py" list --status pending ;;
                2) "$PYTHON" "$SCRIPT_DIR/tracker.py" list --status contacted ;;
                3)
                    "$PYTHON" "$SCRIPT_DIR/tracker.py" list --status failed
                    printf "\nReset failed contacts back to pending? [y/N]: "
                    read -r reset
                    if [[ "$reset" =~ ^[Yy]$ ]]; then
                        "$PYTHON" "$SCRIPT_DIR/tracker.py" reset-failed
                        printf "${GREEN}Done — failed contacts reset to pending.${RESET}\n"
                    fi
                    ;;
                4) "$PYTHON" "$SCRIPT_DIR/tracker.py" logs ;;
                *) ;;
            esac
            ;;

        # ── New campaign ───────────────────────────────────────────────────────
        3)
            printf "\n"
            printf "${YELLOW}${BOLD}Start a new campaign${RESET}\n"
            printf "${YELLOW}This will delete all current contacts and start fresh.${RESET}\n"
            printf "${YELLOW}Your run history (daily logs) will be preserved.${RESET}\n"
            printf "\n"
            printf "Type ${BOLD}yes${RESET} to confirm, or press Enter to cancel: "
            read -r confirm
            if [ "$confirm" = "yes" ]; then
                printf "\nClearing contacts table...\n"
                "$PYTHON" -c "
import sqlite3
c = sqlite3.connect('$DB_PATH')
c.execute('DELETE FROM contacts')
c.commit()
print('Contacts cleared.')
"
                printf "\n"
                "$PYTHON" "$SCRIPT_DIR/setup_wizard.py"
            else
                printf "Cancelled.\n"
            fi
            ;;

        # ── Edit template ──────────────────────────────────────────────────────
        4)
            EDITOR_CMD="${EDITOR:-}"
            if [ -z "$EDITOR_CMD" ]; then
                # pick a sensible default
                for ed in nano vim vi; do
                    if command -v "$ed" &>/dev/null; then
                        EDITOR_CMD="$ed"
                        break
                    fi
                done
            fi
            if [ -n "$EDITOR_CMD" ]; then
                "$EDITOR_CMD" "$SCRIPT_DIR/message_template.txt"
            else
                printf "\n${YELLOW}No editor found. Edit the file manually:${RESET}\n"
                printf "  open %s/message_template.txt\n" "$SCRIPT_DIR"
            fi
            char_count=$("$PYTHON" -c "print(len(open('$SCRIPT_DIR/message_template.txt').read().strip()))")
            printf "\nTemplate saved — ${char_count} characters"
            if [ "$char_count" -gt 300 ]; then
                printf " ${RED}(OVER 300 — LinkedIn will reject this!)${RESET}\n"
            elif [ "$char_count" -gt 270 ]; then
                printf " ${YELLOW}(over 270 — trimming recommended)${RESET}\n"
            else
                printf " ${GREEN}(OK)${RESET}\n"
            fi
            ;;

        # ── Import contacts ────────────────────────────────────────────────────
        5)
            printf "\nPath to CSV file (required columns: first_name, last_name, company, linkedin_url): "
            read -r csv_path
            csv_path="${csv_path/#\~/$HOME}"   # expand ~ manually
            if [ -f "$csv_path" ]; then
                "$PYTHON" "$SCRIPT_DIR/import_contacts.py" "$csv_path"
            else
                printf "${RED}File not found: %s${RESET}\n" "$csv_path"
            fi
            ;;

        # ── Re-run wizard ──────────────────────────────────────────────────────
        6)
            "$PYTHON" "$SCRIPT_DIR/setup_wizard.py"
            ;;

        # ── Scheduler ─────────────────────────────────────────────────────────
        7)
            printf "\n"
            if [[ "$(uname)" == "Darwin" ]]; then
                bash "$SCRIPT_DIR/scheduler/install.sh"
            else
                printf "Scheduler install is macOS-only (launchd).\n"
                printf "For Linux, add this to your crontab (crontab -e):\n\n"
                printf "  ${YELLOW}0 12 * * * cd %s && venv/bin/python run.py${RESET}\n\n" "$SCRIPT_DIR"
                printf "For Windows, see the scheduler/ directory for install_windows.bat.\n"
            fi
            ;;

        # ── Quit ───────────────────────────────────────────────────────────────
        q|Q)
            printf "\nGoodbye!\n\n"
            exit 0
            ;;

        *)
            printf "\n${RED}Invalid choice — enter 1–7 or q.${RESET}\n"
            ;;
    esac
done
