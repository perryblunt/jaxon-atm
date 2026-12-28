#!/usr/bin/env bash
# Called by the self-hosted GitHub Actions runner on the Pi (label: jaxon-pi).
#   sudo /usr/local/sbin/jaxon-atm-deploy <release.tar.gz> <release.tar.gz.sha256>
#
# Installed once, as root, OUTSIDE the workspace the runner checks out, so a
# workflow cannot change what this privileged helper does without sudo access.
# It verifies the checksum, extracts safely, and runs the release's install.sh.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Must run as root via sudo." >&2
  exit 1
fi
if [ $# -ne 2 ]; then
  echo "Usage: $0 <release.tar.gz> <release.tar.gz.sha256>" >&2
  exit 2
fi

ARCHIVE="$(realpath "$1")"
CHECKSUM="$(realpath "$2")"
case "$(basename "$ARCHIVE")" in
  jaxon-atm-*.tar.gz) ;;
  *) echo "Unexpected archive name: $ARCHIVE" >&2; exit 2 ;;
esac

WORK="$(mktemp -d /var/tmp/jaxon-atm-deploy.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT

cp "$ARCHIVE" "$WORK/release.tar.gz"
expected="$(awk 'NR==1 {print $1}' "$CHECKSUM")"
actual="$(sha256sum "$WORK/release.tar.gz" | awk '{print $1}')"
if [ "$expected" != "$actual" ]; then
  echo "Checksum mismatch: expected $expected, got $actual" >&2
  exit 1
fi

# Refuse absolute paths or parent-directory traversal inside the archive.
listing="$(tar -tzf "$WORK/release.tar.gz")"
if grep -Eq '(^/|(^|/)\.\.(/|$))' <<<"$listing"; then
  echo "Archive contains unsafe paths." >&2
  exit 1
fi
mkdir "$WORK/src"
tar -xzf "$WORK/release.tar.gz" --no-same-owner --no-same-permissions -C "$WORK/src"

SRC="$(find "$WORK/src" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
if [ -z "$SRC" ] || [ ! -f "$SRC/deploy/install.sh" ]; then
  echo "Release does not contain deploy/install.sh." >&2
  exit 1
fi
bash "$SRC/deploy/install.sh" "$SRC"
