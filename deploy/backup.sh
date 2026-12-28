#!/usr/bin/env bash
# Consistent online backup of the SQLite ledger using Python's sqlite3 backup API
# (safe while the app is running, including WAL mode). Keeps BACKUP_KEEP_DAYS days.
set -euo pipefail

DB_PATH="${DB_PATH:-/var/lib/jaxon-atm/jaxon_atm.db}"
BACKUP_DIR="${BACKUP_DIR:-/var/lib/jaxon-atm/backups}"
BACKUP_KEEP_DAYS="${BACKUP_KEEP_DAYS:-30}"

if [ ! -f "$DB_PATH" ]; then
  echo "No database at $DB_PATH yet; nothing to back up."
  exit 0
fi

mkdir -p "$BACKUP_DIR"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
out="$BACKUP_DIR/jaxon_atm-$stamp.db"

python3 - "$DB_PATH" "$out" <<'PY'
import sqlite3, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
dst = sqlite3.connect(dst_path)
with dst:
    src.backup(dst)
result = dst.execute("PRAGMA integrity_check").fetchone()[0]
dst.close()
src.close()
if result != "ok":
    sys.exit(f"Backup integrity check failed: {result}")
PY

chmod 0640 "$out"
find "$BACKUP_DIR" -name 'jaxon_atm-*.db' -type f -mtime "+$BACKUP_KEEP_DAYS" -delete
echo "Backup written: $out"
