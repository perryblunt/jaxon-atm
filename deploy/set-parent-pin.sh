#!/usr/bin/env bash
# Set or rotate the INITIAL Parent Mode PIN hash used when a new database is created.
#   sudo deploy/set-parent-pin.sh            # prompt for a PIN
#   sudo deploy/set-parent-pin.sh --random   # generate a random PIN, shown once
# Note: if the database already exists, change the PIN in Parent Mode instead;
# this file is only read when the database is first created.
set -euo pipefail

APP_ROOT="${APP_ROOT:-/opt/jaxon-atm/current/app}"
PYTHON="${PYTHON:-/opt/jaxon-atm/venv/bin/python}"
HASH_FILE="/etc/jaxon-atm/parent-pin.hash"
SERVICE_USER="jaxon-atm"

if [ "$(id -u)" -ne 0 ]; then
  echo "Run with sudo." >&2
  exit 1
fi
[ -x "$PYTHON" ] || PYTHON=python3

install -d -m 0750 -o root -g "$SERVICE_USER" /etc/jaxon-atm
tmp="$(mktemp /etc/jaxon-atm/.parent-pin.hash.XXXXXX)"
trap 'rm -f "$tmp"' EXIT
(cd "$APP_ROOT" && "$PYTHON" -m pin_hash "$@" --out "$tmp")
chown root:"$SERVICE_USER" "$tmp"
chmod 0640 "$tmp"
mv -f "$tmp" "$HASH_FILE"
trap - EXIT
echo "Wrote $HASH_FILE (root:$SERVICE_USER 0640)."
