#!/usr/bin/env bash
# Jaxon's ATM piggy bank - Raspberry Pi setup.
# Run from this folder as your normal user (NOT with sudo):
#     bash install.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="$(id -un)"

if [ "$(id -u)" -eq 0 ]; then
  echo "Please run as your normal user, not root:  bash install.sh"
  exit 1
fi

echo "== Jaxon's ATM setup =="
echo "Folder: $APP_DIR"
echo "User:   $RUN_USER"

# 1. System packages
echo "--> Installing system packages (asks for your password)..."
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip curl chromium || sudo apt-get install -y python3 python3-venv python3-pip curl chromium-browser
sudo apt-get install -y python3-gpiozero unclutter || true

# 2. Python virtual environment
echo "--> Creating Python environment..."
# --system-site-packages lets the venv use the apt-installed gpiozero / lgpio.
python3 -m venv --system-site-packages "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip >/dev/null
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

# 3. Configuration
if [ ! -f "$APP_DIR/.env" ]; then
  cp "$APP_DIR/.env.example" "$APP_DIR/.env"
  if grep -qi "raspberry pi" /proc/device-tree/model 2>/dev/null; then
    sed -i 's/^DEMO_MODE=.*/DEMO_MODE=0/' "$APP_DIR/.env"
    echo "--> Raspberry Pi detected: .env set to hardware mode (DEMO_MODE=0)."
  fi
fi
mkdir -p "$APP_DIR/data"
chmod +x "$APP_DIR/start-kiosk.sh"

# 4. Let this user use GPIO without sudo
sudo usermod -aG gpio "$RUN_USER" 2>/dev/null || true

# 5. systemd service (starts the backend on every boot)
echo "--> Installing background service..."
sed -e "s|__USER__|$RUN_USER|g" -e "s|__APP_DIR__|$APP_DIR|g" \
  "$APP_DIR/jaxon-atm.service" | sudo tee /etc/systemd/system/jaxon-atm.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now jaxon-atm.service

# 6. Chromium kiosk at login
echo "--> Setting up kiosk auto-start..."
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/jaxon-atm-kiosk.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Jaxon's Bank Kiosk
Exec=$APP_DIR/start-kiosk.sh
X-GNOME-Autostart-enabled=true
DESK

# Raspberry Pi OS desktop must log in automatically for the kiosk to start on boot.
if command -v raspi-config >/dev/null 2>&1; then
  sudo raspi-config nonint do_boot_behaviour B4 || true
fi

sleep 2
if curl -fs http://localhost:8000/api/state >/dev/null; then
  echo "--> Backend is running at http://localhost:8000/"
else
  echo "--> Backend not responding yet. Check: sudo systemctl status jaxon-atm"
fi

echo
echo "Done! Reboot to see Jaxon's Bank full screen:  sudo reboot"
echo "Parent Mode PIN: see the hashed PIN setup in ../deploy/README.md (no built-in default)."
