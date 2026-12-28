"""Central configuration for Jaxon's ATM piggy bank.

Every setting can be overridden with an environment variable or a line in the
``.env`` file next to this file (see ``.env.example``).  Nothing secret lives
here: the parent PIN is stored (salted + hashed) in the SQLite database, and the
initial PIN for a new database comes from a *hashed* secret (see below).
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - dotenv is in requirements.txt
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent

if load_dotenv is not None:
    load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------------------------------- #
# Small parsing helpers
# --------------------------------------------------------------------------- #
def _env(name: str, default: str) -> str:
    value = os.environ.get(name)
    return default if value is None or value.strip() == "" else value.strip()


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


def _env_pulse_map(name: str, default: dict[int, int]) -> dict[int, int]:
    """Parse an override like ``BILL_PULSE_MAP="1:100,2:500,4:1000"``.

    Format is ``pulses:cents`` pairs separated by commas.  Invalid input is
    ignored and the default map is used.
    """
    raw = os.environ.get(name)
    if not raw:
        return dict(default)
    try:
        parsed: dict[int, int] = {}
        for pair in raw.split(","):
            pulses, cents = pair.split(":")
            parsed[int(pulses.strip())] = int(cents.strip())
        return parsed or dict(default)
    except ValueError:
        return dict(default)


def is_raspberry_pi() -> bool:
    """True when running on Raspberry Pi hardware."""
    try:
        model = Path("/proc/device-tree/model").read_text(errors="ignore")
        return "raspberry pi" in model.lower()
    except OSError:
        return False


def gpiozero_available() -> bool:
    try:
        return importlib.util.find_spec("gpiozero") is not None
    except (ImportError, ValueError):
        return False


def _resolve_demo_mode() -> bool:
    """DEMO_MODE=1/0 wins if set; otherwise demo unless we are on a Pi with gpiozero."""
    raw = os.environ.get("DEMO_MODE")
    if raw is not None and raw.strip() != "":
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return not (is_raspberry_pi() and gpiozero_available())


# --------------------------------------------------------------------------- #
# Server
# --------------------------------------------------------------------------- #
DEMO_MODE: bool = _resolve_demo_mode()
HOST: str = _env("HOST", "127.0.0.1")
PORT: int = _env_int("PORT", 8000)

_db_path = Path(_env("DB_PATH", "./data/jaxon_atm.db"))
DB_PATH: Path = _db_path if _db_path.is_absolute() else (BASE_DIR / _db_path).resolve()

STATIC_DIR: Path = BASE_DIR / "static"
BANK_NAME: str = _env("BANK_NAME", "JAXON'S BANK")

# --------------------------------------------------------------------------- #
# GPIO (Raspberry Pi, BCM numbering)
# --------------------------------------------------------------------------- #
# Pulse wires from the 12V acceptors MUST pass through a PC817 optocoupler
# board first. Never connect an acceptor's pulse wire directly to a Pi pin.
BILL_PULSE_PIN: int = _env_int("BILL_PULSE_PIN", 17)   # physical pin 11
COIN_PULSE_PIN: int = _env_int("COIN_PULSE_PIN", 27)   # physical pin 13

# true  = the optocoupler output pulls the GPIO LOW during each pulse
#         (the normal wiring: opto output -> GPIO, opto GND -> Pi GND,
#         Pi internal pull-up enabled).
# false = the GPIO goes HIGH during each pulse.
ACTIVE_LOW: bool = _env_bool("ACTIVE_LOW", True)

# Ignore edges closer together than this (electrical noise / switch bounce).
DEBOUNCE_MS: int = _env_int("DEBOUNCE_MS", 8)

# A pulse train is "finished" after this many milliseconds with no new pulse.
# Slow pulse settings: TB-74 ~50 ms pulse + ~300 ms gap; CH-926/JY-926 ~100 ms
# pulse. 600 ms comfortably covers the gaps but still feels instant.
PULSE_TRAIN_TIMEOUT_MS: int = _env_int("PULSE_TRAIN_TIMEOUT_MS", 600)

# --------------------------------------------------------------------------- #
# Pulse-count -> cents maps
# --------------------------------------------------------------------------- #
# BILLS: the TOP TB-74 with USD7 firmware sends 1 pulse per $1 by default
# (switches 1-3 off), so a $20 bill = 20 pulses. If your acceptor is set to
# "1 pulse per bill", change this map, e.g.
#   BILL_PULSE_MAP=1:100,2:500,3:1000,4:2000,5:5000,6:10000
DEFAULT_BILL_PULSE_MAP: dict[int, int] = {
    1: 100,      # $1
    5: 500,      # $5
    10: 1000,    # $10
    20: 2000,    # $20
    50: 5000,    # $50
    100: 10000,  # $100
}
BILL_PULSE_MAP: dict[int, int] = _env_pulse_map("BILL_PULSE_MAP", DEFAULT_BILL_PULSE_MAP)

# COINS: program the JY-926 / CH-926 multi-coin acceptor so that one pulse is
# worth 5 cents (matches the build plan):
#   nickel = 1 pulse, dime = 2, quarter = 5, dollar coin = 20.
DEFAULT_COIN_PULSE_MAP: dict[int, int] = {
    1: 5,     # nickel  $0.05
    2: 10,    # dime    $0.10
    5: 25,    # quarter $0.25
    20: 100,  # dollar  $1.00
}
COIN_PULSE_MAP: dict[int, int] = _env_pulse_map("COIN_PULSE_MAP", DEFAULT_COIN_PULSE_MAP)

# Coins dropped quickly one after another can merge into one pulse train
# (e.g. two quarters = 10 pulses). When enabled, an unknown count is split
# into known values if there is exactly one sensible way to do it. Anything
# ambiguous (or a bill count) is logged and NOT credited automatically;
# a parent can add it manually in Parent Mode.
COIN_SPLIT_MERGED_TRAINS: bool = _env_bool("COIN_SPLIT_MERGED_TRAINS", True)

# --------------------------------------------------------------------------- #
# Milestone ladder (matches the build plan Page). Milestones count TOTAL
# savings, so parent matches help Jaxon level up too.
# --------------------------------------------------------------------------- #
MILESTONES: list[dict] = [
    {"cents": 1000,   "name": "First Deposit",      "icon": "star"},
    {"cents": 2500,   "name": "Rising Saver",       "icon": "rocket"},
    {"cents": 5000,   "name": "Super Saver",        "icon": "shield"},
    {"cents": 10000,  "name": "Professional Saver", "icon": "briefcase"},
    {"cents": 25000,  "name": "Great Saver",        "icon": "cape"},
    {"cents": 50000,  "name": "Master Saver",       "icon": "medal"},
    {"cents": 100000, "name": "Vault Legend",       "icon": "crown"},
]

# --------------------------------------------------------------------------- #
# Parent Mode
# --------------------------------------------------------------------------- #
# Initial Parent Mode PIN (only used when a NEW database is created).
#
# Production never falls back to a built-in PIN.  The initial PIN is supplied as a
# salted PBKDF2 hash, so the plaintext PIN is not stored on disk:
#   PARENT_PIN_HASH_FILE=/etc/jaxon-atm/parent-pin.hash   (preferred; root:jaxon-atm 0640)
#   PARENT_PIN_HASH=pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>
# Create the hash with:  python3 -m pin_hash            (prompts, never echoes)
# If neither is set, a random PIN is generated on first start and printed ONCE to
# the service log, unless PARENT_PIN_REQUIRED=1, in which case startup fails.
PARENT_PIN_HASH: str = _env("PARENT_PIN_HASH", "")
PARENT_PIN_HASH_FILE: str = _env("PARENT_PIN_HASH_FILE", "")
PARENT_PIN_REQUIRED: bool = _env_bool("PARENT_PIN_REQUIRED", False)

# Test-only default PIN.  It is used ONLY when JAXON_ATM_TESTING=1 (set by the test
# suite) and no hashed PIN is configured, so the existing tests keep working.
TESTING: bool = _env_bool("JAXON_ATM_TESTING", False)
TEST_DEFAULT_PIN: str = "1234"
PARENT_TOKEN_TTL_SECONDS: int = _env_int("PARENT_TOKEN_TTL_SECONDS", 600)
PIN_MAX_FAILURES: int = _env_int("PIN_MAX_FAILURES", 5)
PIN_LOCKOUT_SECONDS: int = _env_int("PIN_LOCKOUT_SECONDS", 30)
AUTO_MATCH_OPTIONS: tuple[int, ...] = (0, 50, 100, 200)

# Largest single manual / demo amount accepted (in cents) = $1,000.
MAX_SINGLE_AMOUNT_CENTS: int = _env_int("MAX_SINGLE_AMOUNT_CENTS", 100000)
