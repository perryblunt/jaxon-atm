#!/usr/bin/env bash
# Launches Chromium full-screen (kiosk) on Jaxon's Bank once the backend is up.
# Started automatically at login by ~/.config/autostart/jaxon-atm-kiosk.desktop
set -u

URL="http://localhost:${PORT:-8000}/"

# 1. Wait (up to 60 s) for the backend to answer.
for _ in $(seq 1 60); do
  if curl -fs -o /dev/null "$URL"; then break; fi
  sleep 1
done

# 2. Stop the screen from blanking / sleeping (X11 and Wayland tools, whichever exist).
if command -v xset >/dev/null 2>&1; then
  xset s off || true
  xset s noblank || true
  xset -dpms || true
fi
if command -v wlopm >/dev/null 2>&1; then wlopm --on '*' || true; fi
# Hide the mouse cursor when idle, if unclutter is installed.
if command -v unclutter >/dev/null 2>&1; then unclutter -idle 0.5 -root & fi

# 3. Find Chromium (Raspberry Pi OS names it "chromium" or "chromium-browser").
BROWSER=""
for b in chromium chromium-browser; do
  if command -v "$b" >/dev/null 2>&1; then BROWSER="$b"; break; fi
done
if [ -z "$BROWSER" ]; then
  echo "Chromium not found. Install it with: sudo apt install chromium" >&2
  exit 1
fi

# 4. Clear the "restore pages?" bubble after an unclean shutdown.
PROFILE="$HOME/.config/chromium"
if [ -f "$PROFILE/Default/Preferences" ]; then
  sed -i 's/"exit_type":"Crashed"/"exit_type":"Normal"/; s/"exited_cleanly":false/"exited_cleanly":true/' \
    "$PROFILE/Default/Preferences" || true
fi

# 5. Launch. --autoplay-policy lets the celebration sounds play without a tap.
exec "$BROWSER" \
  --kiosk \
  --noerrdialogs \
  --disable-infobars \
  --disable-session-crashed-bubble \
  --disable-pinch \
  --overscroll-history-navigation=0 \
  --check-for-update-interval=31536000 \
  --autoplay-policy=no-user-gesture-required \
  --touch-events=enabled \
  "$URL"
