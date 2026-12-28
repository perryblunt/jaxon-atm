#!/usr/bin/env bash
# Install or upgrade Jaxon's ATM on a Raspberry Pi.
#
#   sudo deploy/install.sh [--kiosk-user <desktop-user>] [SOURCE_DIR]
#
# SOURCE_DIR is an extracted release (or a repo checkout) containing app/ and deploy/.
# Defaults to the directory above this script.
#
# Layout:
#   /opt/jaxon-atm/releases/<id>/   release code (root-owned, read-only to the service)
#   /opt/jaxon-atm/current -> releases/<id>
#   /opt/jaxon-atm/venv            Python virtualenv (system site packages for gpiozero)
#   /var/lib/jaxon-atm/            SQLite ledger + nightly backups (owned by jaxon-atm)
#   /etc/jaxon-atm/                env file + hashed initial Parent PIN
#
# Idempotent: safe to re-run for upgrades. Never overwrites the ledger or an existing PIN hash.
set -euo pipefail

SERVICE_USER="jaxon-atm"
PREFIX="/opt/jaxon-atm"
STATE_DIR="/var/lib/jaxon-atm"
CONF_DIR="/etc/jaxon-atm"
KEEP_RELEASES=3
KIOSK_USER=""

while [ $# -gt 0 ]; do
  case "$1" in
    --kiosk-user) KIOSK_USER="${2:-}"; shift 2 ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    --*) echo "Unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_DIR="${1:-$(dirname "$SCRIPT_DIR")}"
SOURCE_DIR="$(cd "$SOURCE_DIR" && pwd)"

if [ "$(id -u)" -ne 0 ]; then
  echo "Please run with sudo:  sudo deploy/install.sh" >&2
  exit 1
fi
for d in app deploy; do
  if [ ! -d "$SOURCE_DIR/$d" ]; then
    echo "$SOURCE_DIR does not look like a release (missing $d/)." >&2
    exit 1
  fi
done

if [ -f "$SOURCE_DIR/VERSION" ]; then
  RELEASE_ID="$(tr -cd 'A-Za-z0-9._-' < "$SOURCE_DIR/VERSION")"
else
  RELEASE_ID="manual"
fi
RELEASE_ID="${RELEASE_ID:-manual}-$(date -u +%Y%m%d%H%M%S)"

echo "== Jaxon's ATM install: release $RELEASE_ID from $SOURCE_DIR =="

# 1. System packages
if command -v apt-get >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq python3 python3-venv python3-pip curl unattended-upgrades
  apt-get install -y -qq python3-gpiozero || echo "python3-gpiozero not installed (demo mode still works)."
fi

# 2. Dedicated non-root service user with GPIO access
if ! getent group gpio >/dev/null; then
  groupadd --system gpio
fi
if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --user-group --home-dir "$STATE_DIR" --no-create-home \
    --shell /usr/sbin/nologin --comment "Jaxon's ATM service" "$SERVICE_USER"
fi
usermod -aG gpio "$SERVICE_USER"

# 3. Directories
install -d -m 0755 -o root -g root "$PREFIX" "$PREFIX/releases"
install -d -m 0750 -o "$SERVICE_USER" -g "$SERVICE_USER" "$STATE_DIR" "$STATE_DIR/backups"
install -d -m 0750 -o root -g "$SERVICE_USER" "$CONF_DIR"

# 4. Release directory (root-owned so the service cannot modify its own code)
RELEASE_DIR="$PREFIX/releases/$RELEASE_ID"
install -d -m 0755 "$RELEASE_DIR"
cp -a "$SOURCE_DIR/app" "$SOURCE_DIR/deploy" "$RELEASE_DIR/"
[ -f "$SOURCE_DIR/VERSION" ] && cp -a "$SOURCE_DIR/VERSION" "$RELEASE_DIR/"
rm -rf "${RELEASE_DIR:?}/app/data" "${RELEASE_DIR:?}/app/.env" "${RELEASE_DIR:?}/app/venv"
chown -R root:root "$RELEASE_DIR"
chmod -R go-w,a+rX "$RELEASE_DIR"

# 5. Python environment
if [ ! -x "$PREFIX/venv/bin/python" ]; then
  python3 -m venv --system-site-packages "$PREFIX/venv"
fi
"$PREFIX/venv/bin/pip" install -q --upgrade pip
"$PREFIX/venv/bin/pip" install -q -r "$RELEASE_DIR/app/requirements.txt"

# 6. Configuration and initial Parent PIN (hashed)
if [ ! -f "$CONF_DIR/jaxon-atm.env" ]; then
  install -m 0640 -o root -g "$SERVICE_USER" "$RELEASE_DIR/deploy/jaxon-atm.env.example" "$CONF_DIR/jaxon-atm.env"
fi
if [ ! -f "$CONF_DIR/parent-pin.hash" ]; then
  echo "--> No initial Parent PIN configured; generating a random one (shown once below)."
  APP_ROOT="$RELEASE_DIR/app" PYTHON="$PREFIX/venv/bin/python" \
    bash "$RELEASE_DIR/deploy/set-parent-pin.sh" --random
  echo "--> Write that PIN down, then change it in Parent Mode."
fi

# 7. Switch current symlink (remember previous release for rollback)
PREVIOUS=""
if [ -L "$PREFIX/current" ]; then
  PREVIOUS="$(readlink -f "$PREFIX/current")"
fi
ln -sfn "$RELEASE_DIR" "$PREFIX/current.new"
mv -Tf "$PREFIX/current.new" "$PREFIX/current"

# 8. systemd units
install -m 0644 "$RELEASE_DIR/deploy/systemd/jaxon-atm.service" /etc/systemd/system/jaxon-atm.service
install -m 0644 "$RELEASE_DIR/deploy/systemd/jaxon-atm-backup.service" /etc/systemd/system/jaxon-atm-backup.service
install -m 0644 "$RELEASE_DIR/deploy/systemd/jaxon-atm-backup.timer" /etc/systemd/system/jaxon-atm-backup.timer
systemctl daemon-reload
systemctl enable jaxon-atm.service >/dev/null
systemctl enable --now jaxon-atm-backup.timer >/dev/null
systemctl restart jaxon-atm.service

# 9. Health check, with automatic rollback on failure
healthy=0
for _ in $(seq 1 30); do
  if curl -fs -o /dev/null http://127.0.0.1:8000/api/state; then healthy=1; break; fi
  sleep 1
done
if [ "$healthy" -ne 1 ]; then
  echo "!! Backend did not become healthy." >&2
  journalctl -u jaxon-atm.service -n 40 --no-pager >&2 || true
  if [ -n "$PREVIOUS" ] && [ -d "$PREVIOUS" ]; then
    echo "--> Rolling back to $PREVIOUS" >&2
    ln -sfn "$PREVIOUS" "$PREFIX/current.new"
    mv -Tf "$PREFIX/current.new" "$PREFIX/current"
    systemctl restart jaxon-atm.service || true
  fi
  exit 1
fi
echo "--> Backend healthy at http://127.0.0.1:8000/"

# 10. Optional kiosk autostart for the desktop user
if [ -n "$KIOSK_USER" ]; then
  KIOSK_HOME="$(getent passwd "$KIOSK_USER" | cut -d: -f6)"
  if [ -n "$KIOSK_HOME" ] && [ -d "$KIOSK_HOME" ]; then
    install -d -m 0755 -o "$KIOSK_USER" -g "$KIOSK_USER" "$KIOSK_HOME/.config/autostart"
    cat > "$KIOSK_HOME/.config/autostart/jaxon-atm-kiosk.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Jaxon's Bank Kiosk
Exec=$PREFIX/current/app/start-kiosk.sh
X-GNOME-Autostart-enabled=true
DESK
    chown "$KIOSK_USER:$KIOSK_USER" "$KIOSK_HOME/.config/autostart/jaxon-atm-kiosk.desktop"
    echo "--> Kiosk autostart installed for $KIOSK_USER."
  else
    echo "!! Kiosk user $KIOSK_USER not found; skipping kiosk setup." >&2
  fi
fi

# 11. Prune old releases (keep current, previous and KEEP_RELEASES total)
current_real="$(readlink -f "$PREFIX/current")"
# shellcheck disable=SC2012  # release names are generated by this script (no special characters)
ls -1dt "$PREFIX"/releases/*/ 2>/dev/null | tail -n +"$((KEEP_RELEASES + 1))" | while read -r old; do
  old="${old%/}"
  if [ "$old" != "$current_real" ] && [ "$old" != "$PREVIOUS" ]; then
    rm -rf "$old"
  fi
done

echo "Done. Status: systemctl status jaxon-atm   Logs: journalctl -u jaxon-atm -f"
