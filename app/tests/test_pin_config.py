"""Initial Parent PIN provisioning (hashed secret, test-only default, random fallback)."""
import os
import sys
from pathlib import Path

os.environ["DEMO_MODE"] = "1"
os.environ["JAXON_ATM_TESTING"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import config
import db


@pytest.fixture()
def fresh_db(tmp_path, monkeypatch):
    db.set_db_path(tmp_path / "pin.db")
    monkeypatch.setattr(config, "PARENT_PIN_HASH", "")
    monkeypatch.setattr(config, "PARENT_PIN_HASH_FILE", "")
    monkeypatch.setattr(config, "PARENT_PIN_REQUIRED", False)
    return tmp_path


def test_hashed_secret_from_file_sets_initial_pin(fresh_db, monkeypatch):
    secret = fresh_db / "parent-pin.hash"
    secret.write_text(db.encode_pin_hash("8642") + "\n")
    monkeypatch.setattr(config, "PARENT_PIN_HASH_FILE", str(secret))
    monkeypatch.setattr(config, "TESTING", False)
    db.init_db()
    assert db.verify_pin("8642")
    assert not db.verify_pin("1234")
    assert db.get_settings()["pin_is_default"] is True
    db.update_pin("9753")
    assert db.get_settings()["pin_is_default"] is False


def test_hashed_secret_from_env(fresh_db, monkeypatch):
    monkeypatch.setattr(config, "PARENT_PIN_HASH", db.encode_pin_hash("2468"))
    monkeypatch.setattr(config, "TESTING", False)
    db.init_db()
    assert db.verify_pin("2468")
    assert not db.verify_pin("1234")


def test_production_without_secret_never_uses_1234(fresh_db, monkeypatch):
    monkeypatch.setattr(config, "TESTING", False)
    db.init_db()
    assert not db.verify_pin("1234")


def test_production_required_secret_fails_closed(fresh_db, monkeypatch):
    monkeypatch.setattr(config, "TESTING", False)
    monkeypatch.setattr(config, "PARENT_PIN_REQUIRED", True)
    with pytest.raises(db.PinConfigError):
        db.init_db()


def test_invalid_hash_is_rejected(fresh_db, monkeypatch):
    monkeypatch.setattr(config, "PARENT_PIN_HASH", "plaintext-not-a-hash")
    with pytest.raises(db.PinConfigError):
        db.init_db()
    with pytest.raises(db.PinConfigError):
        db.parse_pin_hash(db.encode_pin_hash("1111", iterations=1000))


def test_test_mode_keeps_default_pin(fresh_db, monkeypatch):
    monkeypatch.setattr(config, "TESTING", True)
    db.init_db()
    assert db.verify_pin("1234")
