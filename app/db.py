"""SQLite ledger for Jaxon's ATM piggy bank (stdlib ``sqlite3`` only).

Money is ALWAYS stored as whole cents (integers), never floats.

Two tallies are kept apart by the ``source`` column:
  * ``jaxon``        - money Jaxon inserted (or a parent logged for him)
  * ``parent_match`` - money the parents matched
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import logging
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

import config

SOURCES = ("jaxon", "parent_match")
METHODS = ("bill", "coin", "manual_match", "manual_deposit")
PBKDF2_ITERATIONS = 200_000

_lock = threading.RLock()
_db_path: Path = Path(config.DB_PATH)


class LedgerError(ValueError):
    """Raised for invalid ledger operations (bad amount, nothing to match...)."""


# --------------------------------------------------------------------------- #
# Connection helpers
# --------------------------------------------------------------------------- #
def set_db_path(path: str | Path) -> None:
    """Point the module at a different database file (used by tests)."""
    global _db_path
    _db_path = Path(path)


def get_db_path() -> Path:
    return _db_path


def _connect() -> sqlite3.Connection:
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_db_path), timeout=10, isolation_level=None,
                           check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Run a block inside one SQLite transaction (all-or-nothing)."""
    with _lock:
        conn = _connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


# --------------------------------------------------------------------------- #
# PIN hashing
# --------------------------------------------------------------------------- #
def hash_pin(pin: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, PBKDF2_ITERATIONS).hex()


def _valid_pin_format(pin: Any) -> bool:
    return isinstance(pin, str) and len(pin) == 4 and pin.isdigit()


PIN_HASH_SCHEME = "pbkdf2_sha256"


class PinConfigError(RuntimeError):
    """Raised when the initial Parent PIN cannot be determined safely."""


def encode_pin_hash(pin: str, salt: Optional[bytes] = None, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Return ``pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>`` for a PIN."""
    if not _valid_pin_format(pin):
        raise LedgerError("PIN must be exactly 4 digits")
    salt = secrets.token_bytes(16) if salt is None else salt
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, iterations).hex()
    return f"{PIN_HASH_SCHEME}${iterations}${salt.hex()}${digest}"


def parse_pin_hash(encoded: str) -> tuple[str, str]:
    """Validate an encoded PIN hash and return (salt_hex, hash_hex).

    Only the iteration count used by this app is accepted, because verify_pin()
    hashes candidates with PBKDF2_ITERATIONS.
    """
    parts = encoded.strip().split("$")
    if len(parts) != 4 or parts[0] != PIN_HASH_SCHEME:
        raise PinConfigError("PIN hash must look like pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>")
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        digest = bytes.fromhex(parts[3])
    except ValueError as exc:
        raise PinConfigError("PIN hash contains invalid numbers") from exc
    if iterations != PBKDF2_ITERATIONS:
        raise PinConfigError(f"PIN hash must use {PBKDF2_ITERATIONS} iterations")
    if len(salt) < 16 or len(digest) != 32:
        raise PinConfigError("PIN hash has an invalid salt or hash length")
    return salt.hex(), digest.hex()


def _configured_pin_hash() -> Optional[str]:
    if config.PARENT_PIN_HASH:
        return config.PARENT_PIN_HASH
    if config.PARENT_PIN_HASH_FILE:
        path = Path(config.PARENT_PIN_HASH_FILE)
        try:
            return path.read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise PinConfigError(f"Cannot read PARENT_PIN_HASH_FILE {path}: {exc}") from exc
    return None


def initial_pin_material() -> tuple[str, str, Optional[str]]:
    """Choose the first-boot PIN.  Returns (salt_hex, hash_hex, generated_pin_or_None).

    Order: hashed secret (env or file) -> test-only default (JAXON_ATM_TESTING=1)
    -> random PIN shown once, unless PARENT_PIN_REQUIRED=1 (then refuse to start).
    """
    encoded = _configured_pin_hash()
    if encoded:
        salt_hex, pin_hash = parse_pin_hash(encoded)
        return salt_hex, pin_hash, None
    if config.TESTING:
        salt = secrets.token_bytes(16)
        return salt.hex(), hash_pin(config.TEST_DEFAULT_PIN, salt), None
    if config.PARENT_PIN_REQUIRED:
        raise PinConfigError(
            "No initial Parent PIN configured. Set PARENT_PIN_HASH_FILE (see deploy/README) "
            "or unset PARENT_PIN_REQUIRED to generate a random PIN on first start.")
    pin = f"{secrets.randbelow(10000):04d}"
    salt = secrets.token_bytes(16)
    return salt.hex(), hash_pin(pin, salt), pin


def _announce_generated_pin(pin: str) -> None:
    logging.getLogger("jaxon_atm").warning(
        "No PARENT_PIN_HASH_FILE configured: generated a random initial Parent Mode PIN: %s "
        "(shown only once). Change it in Parent Mode.", pin)


# --------------------------------------------------------------------------- #
# Schema + defaults
# --------------------------------------------------------------------------- #
SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    source        TEXT    NOT NULL CHECK (source IN ('jaxon', 'parent_match')),
    method        TEXT    NOT NULL CHECK (method IN ('bill', 'coin', 'manual_match', 'manual_deposit')),
    amount_cents  INTEGER NOT NULL,
    label         TEXT,
    note          TEXT,
    created_at    TEXT    NOT NULL,
    linked_tx_id  INTEGER REFERENCES transactions(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_tx_linked ON transactions(linked_tx_id);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def init_db() -> None:
    """Create tables if needed and seed default settings."""
    with _lock:
        conn = _connect()
        try:
            conn.executescript(SCHEMA)
        finally:
            conn.close()
    with transaction() as conn:
        existing = {r["key"] for r in conn.execute("SELECT key FROM settings")}
        defaults = {
            "auto_match_pct": "0",
            "sound_enabled": "1",
            "child_name": "Jaxon",
            "mascot_name": "Penny",
        }
        for key, value in defaults.items():
            if key not in existing:
                conn.execute("INSERT INTO settings(key, value) VALUES (?, ?)", (key, value))
        if "pin_hash" not in existing or "pin_salt" not in existing:
            salt_hex, pin_hash, initial_pin = initial_pin_material()
            conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('pin_salt', ?)", (salt_hex,))
            conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('pin_hash', ?)", (pin_hash,))
            # Remembers the first-boot PIN hash so pin_is_default can tell whether
            # the parent has changed it yet (works for provisioned and random PINs).
            conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('pin_initial_hash', ?)",
                         (pin_hash,))
            if initial_pin is not None:
                _announce_generated_pin(initial_pin)


def _get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def _set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)", (key, str(value)))


def get_settings() -> dict[str, Any]:
    """Public settings (never includes the PIN hash or salt)."""
    with transaction() as conn:
        current_hash = _get_setting(conn, "pin_hash")
        initial_hash = _get_setting(conn, "pin_initial_hash")
        if initial_hash:
            pin_is_default = hmac.compare_digest(current_hash, initial_hash)
        else:
            # Databases created before pin_initial_hash existed: fall back to the
            # test-only default so upgraded demo databases still show the warning.
            pin_is_default = hmac.compare_digest(
                current_hash,
                hash_pin(config.TEST_DEFAULT_PIN, bytes.fromhex(_get_setting(conn, "pin_salt", "00"))),
            )
        return {
            "auto_match_pct": int(_get_setting(conn, "auto_match_pct", "0")),
            "sound_enabled": _get_setting(conn, "sound_enabled", "1") == "1",
            "child_name": _get_setting(conn, "child_name", "Jaxon"),
            "mascot_name": _get_setting(conn, "mascot_name", "Penny"),
            "pin_is_default": pin_is_default,
        }


def update_settings(*, auto_match_pct: Optional[int] = None,
                    sound_enabled: Optional[bool] = None,
                    child_name: Optional[str] = None,
                    mascot_name: Optional[str] = None) -> dict[str, Any]:
    with transaction() as conn:
        if auto_match_pct is not None:
            if int(auto_match_pct) not in config.AUTO_MATCH_OPTIONS:
                raise LedgerError("auto_match_pct must be one of 0, 50, 100, 200")
            _set_setting(conn, "auto_match_pct", str(int(auto_match_pct)))
        if sound_enabled is not None:
            _set_setting(conn, "sound_enabled", "1" if sound_enabled else "0")
        if child_name is not None:
            name = str(child_name).strip()
            if not 1 <= len(name) <= 20:
                raise LedgerError("child_name must be 1-20 characters")
            _set_setting(conn, "child_name", name)
        if mascot_name is not None:
            name = str(mascot_name).strip()
            if not 1 <= len(name) <= 20:
                raise LedgerError("mascot_name must be 1-20 characters")
            _set_setting(conn, "mascot_name", name)
    return get_settings()


def verify_pin(pin: str) -> bool:
    """Constant-time check of a 4-digit PIN against the salted hash."""
    if not isinstance(pin, str):
        return False
    with transaction() as conn:
        salt_hex = _get_setting(conn, "pin_salt")
        stored = _get_setting(conn, "pin_hash")
    if not salt_hex or not stored:
        return False
    candidate = hash_pin(pin, bytes.fromhex(salt_hex))
    return hmac.compare_digest(candidate, stored)


def update_pin(new_pin: str, current_pin: Optional[str] = None) -> None:
    """Change the parent PIN (new random salt). Optionally re-check current PIN."""
    if not _valid_pin_format(new_pin):
        raise LedgerError("PIN must be exactly 4 digits")
    if current_pin is not None and not verify_pin(current_pin):
        raise LedgerError("Current PIN is incorrect")
    salt = secrets.token_bytes(16)
    with transaction() as conn:
        _set_setting(conn, "pin_salt", salt.hex())
        _set_setting(conn, "pin_hash", hash_pin(new_pin, salt))


# --------------------------------------------------------------------------- #
# Ledger writes
# --------------------------------------------------------------------------- #
def _check_amount(amount_cents: Any) -> int:
    if isinstance(amount_cents, bool) or not isinstance(amount_cents, int):
        raise LedgerError("amount_cents must be a whole number of cents")
    if amount_cents == 0:
        raise LedgerError("amount_cents cannot be zero")
    if abs(amount_cents) > config.MAX_SINGLE_AMOUNT_CENTS:
        raise LedgerError("amount is too large")
    return amount_cents


def default_label(method: str, amount_cents: int) -> str:
    money = format_money(abs(amount_cents))
    if money.endswith(".00"):
        money = money[:-3]
    if method == "bill":
        return f"{money} bill"
    if method == "coin":
        names = {5: "Nickel", 10: "Dime", 25: "Quarter", 100: "Dollar coin"}
        return names.get(amount_cents, f"{money} in coins")
    if method == "manual_match":
        return "Parent match"
    return "Manual deposit" if amount_cents > 0 else "Adjustment"


def _insert(conn: sqlite3.Connection, source: str, method: str, amount_cents: int,
            label: Optional[str], note: Optional[str], linked_tx_id: Optional[int]) -> int:
    cur = conn.execute(
        "INSERT INTO transactions(source, method, amount_cents, label, note, created_at, linked_tx_id)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (source, method, amount_cents, label, note, utc_now_iso(), linked_tx_id),
    )
    return int(cur.lastrowid)


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {k: row[k] for k in row.keys()}


def _get_tx(conn: sqlite3.Connection, tx_id: int) -> Optional[dict[str, Any]]:
    row = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
    return _row_to_dict(row) if row else None


def record_deposit(amount_cents: int, method: str = "manual_deposit", source: str = "jaxon",
                   label: Optional[str] = None, note: Optional[str] = None,
                   apply_auto_match: bool = True) -> dict[str, Any]:
    """Record a deposit and return what happened.

    If ``source == 'jaxon'``, ``auto_match_pct > 0`` and the amount is positive,
    the linked ``parent_match`` row is inserted in the SAME SQLite transaction,
    so the two rows are always saved together or not at all.

    Returns ``{"transaction": {...}, "auto_match": {...} | None,
    "milestones_unlocked": [...], "summary": {...}}``.
    """
    if source not in SOURCES:
        raise LedgerError(f"source must be one of {SOURCES}")
    if method not in METHODS:
        raise LedgerError(f"method must be one of {METHODS}")
    amount_cents = _check_amount(amount_cents)

    with transaction() as conn:
        before_total = _totals(conn)["total_cents"]
        tx_id = _insert(conn, source, method, amount_cents,
                        label or default_label(method, amount_cents), note, None)
        auto_match = None
        pct = int(_get_setting(conn, "auto_match_pct", "0"))
        if apply_auto_match and source == "jaxon" and amount_cents > 0 and pct > 0:
            match_cents = amount_cents * pct // 100
            if match_cents > 0:
                match_id = _insert(conn, "parent_match", "manual_match", match_cents,
                                   f"Auto-match {pct}%", f"Automatic {pct}% match", tx_id)
                auto_match = _get_tx(conn, match_id)
        tx = _get_tx(conn, tx_id)
        after_total = _totals(conn)["total_cents"]

    return {
        "transaction": tx,
        "auto_match": auto_match,
        "milestones_unlocked": milestones_crossed(before_total, after_total),
        "summary": get_summary(),
    }


def _last_unmatched_jaxon(conn: sqlite3.Connection) -> Optional[sqlite3.Row]:
    return conn.execute(
        """
        SELECT t.* FROM transactions t
        WHERE t.source = 'jaxon' AND t.amount_cents > 0
          AND NOT EXISTS (SELECT 1 FROM transactions m
                          WHERE m.source = 'parent_match' AND m.linked_tx_id = t.id)
        ORDER BY t.id DESC LIMIT 1
        """
    ).fetchone()


def match_last_deposit(percent: Optional[int] = None, note: Optional[str] = None) -> dict[str, Any]:
    """Parent matches Jaxon's most recent deposit that has not been matched yet.

    ``percent`` defaults to the auto-match setting if it is not 0, else 100.
    """
    with transaction() as conn:
        target = _last_unmatched_jaxon(conn)
        if target is None:
            raise LedgerError("There is no unmatched deposit from Jaxon to match.")
        if percent is None:
            setting = int(_get_setting(conn, "auto_match_pct", "0"))
            percent = setting if setting > 0 else 100
        percent = int(percent)
        if not 1 <= percent <= 500:
            raise LedgerError("percent must be between 1 and 500")
        match_cents = int(target["amount_cents"]) * percent // 100
        if match_cents <= 0:
            raise LedgerError("Match amount rounds to zero")
        before_total = _totals(conn)["total_cents"]
        match_id = _insert(conn, "parent_match", "manual_match", match_cents,
                           f"Matched {percent}%", note, int(target["id"]))
        match = _get_tx(conn, match_id)
        matched = _row_to_dict(target)
        after_total = _totals(conn)["total_cents"]
    return {
        "transaction": match,
        "matched_deposit": matched,
        "auto_match": None,
        "milestones_unlocked": milestones_crossed(before_total, after_total),
        "summary": get_summary(),
    }


def undo_last_transaction() -> dict[str, Any]:
    """Delete the newest ledger row.

    * If it is a Jaxon deposit, any parent matches linked to it (e.g. an
      automatic match) are deleted too.
    * If it is an automatic parent match, the Jaxon deposit it was matched to
      is deleted too (they were one action).
    * If it is a manual linked parent match, only the match is deleted.
    """
    with transaction() as conn:
        row = conn.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT 1").fetchone()
        if row is None:
            raise LedgerError("There is nothing to undo.")
        deleted = [_row_to_dict(row)]
        if (row["source"] == "parent_match" and row["linked_tx_id"] is not None
                and str(row["label"] or "").startswith("Auto-match")):
            # The newest row is an automatic match: undo the Jaxon deposit it belongs to as well.
            parent = _get_tx(conn, int(row["linked_tx_id"]))
            if parent is not None:
                conn.execute("DELETE FROM transactions WHERE linked_tx_id = ? AND source = 'parent_match'",
                             (parent["id"],))
                conn.execute("DELETE FROM transactions WHERE id = ?", (parent["id"],))
                others = conn.execute("SELECT * FROM transactions WHERE linked_tx_id = ?",
                                      (parent["id"],)).fetchall()
                deleted = [parent] + deleted + [_row_to_dict(o) for o in others]
                return_early = True
            else:
                return_early = False
        else:
            return_early = False
        if not return_early and row["source"] == "jaxon":
            linked = conn.execute(
                "SELECT * FROM transactions WHERE linked_tx_id = ? AND source = 'parent_match'",
                (row["id"],)).fetchall()
            deleted.extend(_row_to_dict(r) for r in linked)
            conn.execute("DELETE FROM transactions WHERE linked_tx_id = ? AND source = 'parent_match'",
                         (row["id"],))
        if not return_early:
            conn.execute("DELETE FROM transactions WHERE id = ?", (row["id"],))
    return {"deleted": deleted, "summary": get_summary()}


# --------------------------------------------------------------------------- #
# Ledger reads
# --------------------------------------------------------------------------- #
def _totals(conn: sqlite3.Connection) -> dict[str, int]:
    row = conn.execute(
        """
        SELECT
          COALESCE(SUM(CASE WHEN source = 'jaxon' THEN amount_cents ELSE 0 END), 0) AS jaxon_cents,
          COALESCE(SUM(CASE WHEN source = 'parent_match' THEN amount_cents ELSE 0 END), 0) AS parent_cents,
          COALESCE(SUM(amount_cents), 0) AS total_cents,
          COUNT(*) AS count
        FROM transactions
        """
    ).fetchone()
    return {k: int(row[k]) for k in row.keys()}


def milestone_status(total_cents: int) -> dict[str, Any]:
    ladder = config.MILESTONES
    unlocked = [dict(m) for m in ladder if total_cents >= m["cents"]]
    current = unlocked[-1] if unlocked else None
    nxt = next((dict(m) for m in ladder if total_cents < m["cents"]), None)
    if nxt is None:
        progress = 100.0
        remaining = 0
    else:
        floor = current["cents"] if current else 0
        span = nxt["cents"] - floor
        progress = round(max(0.0, min(100.0, (total_cents - floor) * 100.0 / span)), 1)
        remaining = nxt["cents"] - total_cents
    return {
        "current_milestone": current,
        "next_milestone": nxt,
        "unlocked_milestones": unlocked,
        "progress_pct": progress,
        "remaining_cents": remaining,
    }


def milestones_crossed(before_total: int, after_total: int) -> list[dict]:
    """Milestones newly reached when the total moved from before to after."""
    if after_total <= before_total:
        return []
    return [dict(m) for m in config.MILESTONES if before_total < m["cents"] <= after_total]


def get_transactions(limit: int = 50) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 1000))
    with transaction() as conn:
        rows = conn.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [_row_to_dict(r) for r in rows]


def get_summary(recent_limit: int = 20) -> dict[str, Any]:
    with transaction() as conn:
        totals = _totals(conn)
        unmatched = _last_unmatched_jaxon(conn)
        recent = [_row_to_dict(r) for r in conn.execute(
            "SELECT * FROM transactions ORDER BY id DESC LIMIT ?", (recent_limit,)).fetchall()]
        auto_pct = int(_get_setting(conn, "auto_match_pct", "0"))
    summary = {
        "jaxon_cents": totals["jaxon_cents"],
        "parent_cents": totals["parent_cents"],
        "total_cents": totals["total_cents"],
        "transaction_count": totals["count"],
        "auto_match_pct": auto_pct,
        "last_unmatched_jaxon": _row_to_dict(unmatched) if unmatched else None,
        "recent_transactions": recent,
    }
    summary.update(milestone_status(totals["total_cents"]))
    return summary


def format_money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def export_csv() -> str:
    """Full ledger as CSV text, oldest first."""
    with transaction() as conn:
        rows = conn.execute("SELECT * FROM transactions ORDER BY id ASC").fetchall()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at_utc", "source", "method", "amount_cents",
                     "amount_dollars", "label", "note", "linked_tx_id"])
    for r in rows:
        writer.writerow([
            r["id"], r["created_at"], r["source"], r["method"], r["amount_cents"],
            f"{r['amount_cents'] / 100:.2f}", _csv_safe(r["label"]), _csv_safe(r["note"]),
            "" if r["linked_tx_id"] is None else r["linked_tx_id"],
        ])
    return buf.getvalue()


def _csv_safe(value: Optional[str]) -> str:
    """Prevent spreadsheet formula injection in exported text."""
    if value is None:
        return ""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text
