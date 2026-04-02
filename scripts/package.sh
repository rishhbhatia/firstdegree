#!/usr/bin/env bash
# scripts/package.sh
# Produces a clean, distributable .zip of the LinkedIn Outreach project.
# Strips dev/runtime artifacts and sensitive data files before packaging.
#
# Usage:
#   bash scripts/package.sh
#
# Output: linkedin-outreach-v{VERSION}.zip in the project root

set -euo pipefail

# ── Resolve project root (one level up from scripts/) ─────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# ── Read version ───────────────────────────────────────────────────────────────
VERSION_FILE="$PROJECT_ROOT/VERSION"
if [[ -f "$VERSION_FILE" ]]; then
  VERSION="$(tr -d '[:space:]' < "$VERSION_FILE")"
else
  VERSION="1.0.0"
fi

ZIP_NAME="linkedin-outreach-v${VERSION}.zip"
ZIP_PATH="$PROJECT_ROOT/$ZIP_NAME"
PACKAGE_DIR_NAME="linkedin-outreach-v${VERSION}"

echo "📦  Building $ZIP_NAME ..."
echo "    Project root : $PROJECT_ROOT"
echo "    Version      : $VERSION"
echo ""

# ── Create temp directory ──────────────────────────────────────────────────────
TMPDIR_BASE="$(mktemp -d)"
PACKAGE_DIR="$TMPDIR_BASE/$PACKAGE_DIR_NAME"
mkdir -p "$PACKAGE_DIR"

# Ensure cleanup on exit (success or failure)
cleanup() {
  rm -rf "$TMPDIR_BASE"
}
trap cleanup EXIT

# ── Helper: copy a file if it exists ──────────────────────────────────────────
copy_if_exists() {
  local src="$PROJECT_ROOT/$1"
  local dst_dir="$PACKAGE_DIR/$(dirname "$1")"
  if [[ -f "$src" ]]; then
    mkdir -p "$dst_dir"
    cp "$src" "$dst_dir/"
    echo "  [+] $1"
  fi
}

# ── Helper: copy a directory (with exclusions) if it exists ───────────────────
copy_dir_if_exists() {
  local rel_dir="$1"
  local src="$PROJECT_ROOT/$rel_dir"
  if [[ -d "$src" ]]; then
    mkdir -p "$PACKAGE_DIR/$rel_dir"
    # Use rsync to copy, skipping __pycache__ and .pyc files
    rsync -a \
      --exclude='__pycache__/' \
      --exclude='*.pyc' \
      --exclude='.DS_Store' \
      "$src/" "$PACKAGE_DIR/$rel_dir/"
    echo "  [+] $rel_dir/"
  fi
}

echo "Including files:"

# ── Root-level Python source files ────────────────────────────────────────────
for py_file in "$PROJECT_ROOT"/*.py; do
  [[ -f "$py_file" ]] || continue
  filename="$(basename "$py_file")"
  # Exclude files that should not be distributed
  case "$filename" in
    test_bot.py)
      echo "  [-] $filename (excluded: test file)"
      continue
      ;;
  esac
  cp "$py_file" "$PACKAGE_DIR/"
  echo "  [+] $filename"
done

# ── Root-level non-Python files ───────────────────────────────────────────────
copy_if_exists "requirements.txt"
copy_if_exists "message_template.txt"
copy_if_exists "contacts_sample.csv"
copy_if_exists "README.md"
copy_if_exists "CLAUDE.md"
copy_if_exists "VERSION"
copy_if_exists "setup.sh"
copy_if_exists "LICENSE"

# ── data/ — only include .gitkeep (never session.json or contacts.db) ─────────
DATA_GITKEEP="$PROJECT_ROOT/data/.gitkeep"
if [[ -f "$DATA_GITKEEP" ]]; then
  mkdir -p "$PACKAGE_DIR/data"
  cp "$DATA_GITKEEP" "$PACKAGE_DIR/data/.gitkeep"
  echo "  [+] data/.gitkeep"
else
  # Create the directory and an empty .gitkeep so the dir is preserved in the zip
  mkdir -p "$PACKAGE_DIR/data"
  touch "$PACKAGE_DIR/data/.gitkeep"
  echo "  [+] data/.gitkeep (created)"
fi

# ── logs/ — only include .gitkeep ─────────────────────────────────────────────
LOGS_GITKEEP="$PROJECT_ROOT/logs/.gitkeep"
if [[ -f "$LOGS_GITKEEP" ]]; then
  mkdir -p "$PACKAGE_DIR/logs"
  cp "$LOGS_GITKEEP" "$PACKAGE_DIR/logs/.gitkeep"
  echo "  [+] logs/.gitkeep"
else
  mkdir -p "$PACKAGE_DIR/logs"
  touch "$PACKAGE_DIR/logs/.gitkeep"
  echo "  [+] logs/.gitkeep (created)"
fi

# ── scheduler/ ────────────────────────────────────────────────────────────────
copy_dir_if_exists "scheduler"

# ── dashboard/ ────────────────────────────────────────────────────────────────
copy_dir_if_exists "dashboard"

# ── scripts/ itself ───────────────────────────────────────────────────────────
copy_dir_if_exists "scripts"

# ── Explicitly excluded (log for transparency) ────────────────────────────────
echo ""
echo "Excluding:"
for excluded in venv/ __pycache__/ data/session.json data/contacts.db \
                logs/ .git/ reference_images/ results.csv test_bot.py \
                fix.md feature_list.md feature_request.md CHANGELOG.md; do
  echo "  [-] $excluded"
done

# ── Build the zip ─────────────────────────────────────────────────────────────
echo ""
echo "Creating zip..."
rm -f "$ZIP_PATH"
(cd "$TMPDIR_BASE" && zip -r "$ZIP_PATH" "$PACKAGE_DIR_NAME" -x "*.DS_Store")

# ── Summary ───────────────────────────────────────────────────────────────────
ZIP_SIZE="$(du -sh "$ZIP_PATH" | cut -f1)"
FILE_COUNT="$(unzip -l "$ZIP_PATH" | tail -1 | awk '{print $2}')"

echo ""
echo "✅  Done!"
echo "    Output : $ZIP_PATH"
echo "    Size   : $ZIP_SIZE"
echo "    Files  : $FILE_COUNT"
echo ""
echo "Contents:"
unzip -l "$ZIP_PATH"
