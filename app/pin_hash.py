"""Create a hashed initial Parent Mode PIN for Jaxon's ATM.

Usage:
    python3 -m pin_hash                 # prompt for a 4-digit PIN (not echoed)
    python3 -m pin_hash --random        # generate a random PIN and print it once
    python3 -m pin_hash --out FILE      # also write the hash to FILE (mode 0640)

Only the salted PBKDF2 hash is written; the plaintext PIN is never stored.
"""
from __future__ import annotations

import argparse
import getpass
import os
import secrets
import sys
from pathlib import Path

import db


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hash an initial Parent Mode PIN.")
    parser.add_argument("--random", action="store_true", help="generate a random 4-digit PIN")
    parser.add_argument("--out", type=Path, help="write the hash to this file (mode 0640)")
    args = parser.parse_args(argv)

    if args.random:
        pin = f"{secrets.randbelow(10000):04d}"
        print(f"Generated initial Parent Mode PIN: {pin}  (shown only once)", file=sys.stderr)
    else:
        pin = getpass.getpass("New 4-digit Parent Mode PIN: ")
        if pin != getpass.getpass("Repeat PIN: "):
            print("PINs do not match.", file=sys.stderr)
            return 2
    if not (len(pin) == 4 and pin.isdigit()):
        print("PIN must be exactly 4 digits.", file=sys.stderr)
        return 2

    encoded = db.encode_pin_hash(pin)
    if args.out:
        fd = os.open(args.out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(encoded + "\n")
        os.chmod(args.out, 0o640)
        print(f"Wrote PIN hash to {args.out}", file=sys.stderr)
    else:
        print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
