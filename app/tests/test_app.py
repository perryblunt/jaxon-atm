"""Tests for Jaxon's ATM piggy bank.  Run:  pytest -v"""
import os
import sys
from pathlib import Path

os.environ["DEMO_MODE"] = "1"
os.environ["JAXON_ATM_TESTING"] = "1"  # enables the test-only default PIN 1234
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

import config
import db
from gpio_reader import PulseCounter, pulses_to_deposits
import app as app_module


@pytest.fixture()
def client(tmp_path):
    db.set_db_path(tmp_path / "test.db")
    db.init_db()
    app_module.sessions.clear()
    config.DEMO_MODE = True
    with TestClient(app_module.app) as c:
        yield c


def parent_headers(client, pin="1234"):
    r = client.post("/api/parent/verify", json={"pin": pin})
    assert r.status_code == 200, r.text
    return {"X-Parent-Token": r.json()["token"]}


def demo(client, cents, method="bill"):
    r = client.post("/api/demo/deposit", json={"amount_cents": cents, "method": method})
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ basics
def test_frontend_and_state(client):
    r = client.get("/")
    assert r.status_code == 200 and "JAXON'S BANK" in r.text
    for asset in ("styles.css", "app.js", "mascot.js", "sounds.js"):
        assert client.get(f"/static/{asset}").status_code == 200
    s = client.get("/api/state").json()
    assert s["demo_mode"] is True
    assert s["total_cents"] == 0
    assert s["settings"]["child_name"] == "Jaxon"
    assert s["settings"]["mascot_name"] == "Penny"
    assert "pin_hash" not in str(s) and "pin_salt" not in str(s)
    assert [m["name"] for m in s["milestones"]] == [
        "First Deposit", "Rising Saver", "Super Saver", "Professional Saver",
        "Great Saver", "Master Saver", "Vault Legend"]


def test_ledger_separates_jaxon_and_parent(client):
    demo(client, 2000)
    demo(client, 25, "coin")
    h = parent_headers(client)
    client.post("/api/parent/deposit", json={"amount_cents": 1000, "source": "parent_match"}, headers=h)
    s = client.get("/api/state").json()
    assert s["jaxon_cents"] == 2025
    assert s["parent_cents"] == 1000
    assert s["total_cents"] == 3025
    rows = client.get("/api/transactions").json()["transactions"]
    assert {r["source"] for r in rows} == {"jaxon", "parent_match"}
    assert all(isinstance(r["amount_cents"], int) for r in rows)


def test_demo_endpoint_disabled_in_hardware_mode(client):
    config.DEMO_MODE = False
    try:
        r = client.post("/api/demo/deposit", json={"amount_cents": 100, "method": "bill"})
        assert r.status_code == 403
    finally:
        config.DEMO_MODE = True


def test_demo_rejects_bad_amounts(client):
    assert client.post("/api/demo/deposit", json={"amount_cents": 0}).status_code == 400
    assert client.post("/api/demo/deposit", json={"amount_cents": -500}).status_code == 400
    assert client.post("/api/demo/deposit", json={"amount_cents": 12.5}).status_code == 422
    assert client.post("/api/demo/deposit", json={"amount_cents": 99999999}).status_code == 400


# ------------------------------------------------------------------ auto match
def test_auto_match_is_atomic_and_linked(client):
    h = parent_headers(client)
    client.post("/api/parent/settings", json={"auto_match_pct": 100}, headers=h)
    res = demo(client, 500)
    assert res["auto_match"] is not None
    assert res["auto_match"]["source"] == "parent_match"
    assert res["auto_match"]["linked_tx_id"] == res["transaction"]["id"]
    s = client.get("/api/state").json()
    assert (s["jaxon_cents"], s["parent_cents"], s["total_cents"]) == (500, 500, 1000)


def test_auto_match_rolls_back_together(client, monkeypatch):
    h = parent_headers(client)
    client.post("/api/parent/settings", json={"auto_match_pct": 50}, headers=h)
    original = db._insert
    calls = {"n": 0}

    def flaky(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:  # fail while writing the auto-match row
            raise RuntimeError("simulated disk error")
        return original(*args, **kwargs)

    monkeypatch.setattr(db, "_insert", flaky)
    with pytest.raises(RuntimeError):
        db.record_deposit(1000, method="bill", source="jaxon")
    monkeypatch.setattr(db, "_insert", original)
    s = db.get_summary()
    assert s["transaction_count"] == 0  # neither row was saved


def test_auto_match_percentages(client):
    h = parent_headers(client)
    for pct, expected in ((50, 50), (200, 200), (0, 0)):
        client.post("/api/parent/settings", json={"auto_match_pct": pct}, headers=h)
        res = demo(client, 100, "coin")
        got = res["auto_match"]["amount_cents"] if res["auto_match"] else 0
        assert got == expected
    assert client.post("/api/parent/settings", json={"auto_match_pct": 75}, headers=h).status_code == 400


def test_auto_match_not_applied_to_parent_rows(client):
    h = parent_headers(client)
    client.post("/api/parent/settings", json={"auto_match_pct": 100}, headers=h)
    r = client.post("/api/parent/deposit", json={"amount_cents": 300, "source": "parent_match"}, headers=h)
    assert r.json()["auto_match"] is None


# ------------------------------------------------------------------ match last
def test_match_last_deposit(client):
    demo(client, 1000)
    demo(client, 2000)
    h = parent_headers(client)
    r = client.post("/api/parent/match-last", json={"percent": 100}, headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["transaction"]["amount_cents"] == 2000
    assert body["matched_deposit"]["amount_cents"] == 2000
    # the $20 is now matched, so the next match goes to the $10
    r = client.post("/api/parent/match-last", json={"percent": 50}, headers=h)
    assert r.json()["transaction"]["amount_cents"] == 500
    assert r.json()["matched_deposit"]["amount_cents"] == 1000
    r = client.post("/api/parent/match-last", json={}, headers=h)
    assert r.status_code == 400
    s = client.get("/api/state").json()
    assert s["jaxon_cents"] == 3000 and s["parent_cents"] == 2500


def test_match_last_skips_auto_matched(client):
    h = parent_headers(client)
    client.post("/api/parent/settings", json={"auto_match_pct": 100}, headers=h)
    demo(client, 1000)
    r = client.post("/api/parent/match-last", json={}, headers=h)
    assert r.status_code == 400


# ------------------------------------------------------------------ undo
def test_undo_removes_deposit_and_linked_auto_match(client):
    h = parent_headers(client)
    demo(client, 100)
    client.post("/api/parent/settings", json={"auto_match_pct": 100}, headers=h)
    demo(client, 2000)
    r = client.post("/api/parent/undo", headers=h)
    assert r.status_code == 200
    assert len(r.json()["deleted"]) == 2
    s = client.get("/api/state").json()
    assert (s["jaxon_cents"], s["parent_cents"]) == (100, 0)
    client.post("/api/parent/undo", headers=h)
    assert client.get("/api/state").json()["total_cents"] == 0
    assert client.post("/api/parent/undo", headers=h).status_code == 400


def test_undo_after_auto_match_is_one_step_at_a_time(client):
    h = parent_headers(client)
    demo(client, 100)
    client.post("/api/parent/settings", json={"auto_match_pct": 100}, headers=h)
    demo(client, 2000)
    client.post("/api/parent/undo", headers=h)
    assert client.get("/api/state").json()["total_cents"] == 100


def test_undo_linked_match_only(client):
    demo(client, 1000)
    h = parent_headers(client)
    client.post("/api/parent/match-last", json={"percent": 100}, headers=h)
    r = client.post("/api/parent/undo", headers=h)
    assert len(r.json()["deleted"]) == 1
    s = client.get("/api/state").json()
    assert (s["jaxon_cents"], s["parent_cents"]) == (1000, 0)


# ------------------------------------------------------------------ PIN & auth
def test_pin_is_salted_and_hashed(client):
    with db.transaction() as conn:
        rows = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}
    assert rows["pin_hash"] != "1234"
    assert len(rows["pin_hash"]) == 64
    assert len(rows["pin_salt"]) == 32
    assert db.verify_pin("1234")
    assert not db.verify_pin("0000")
    assert client.get("/api/state").json()["settings"]["pin_is_default"] is True


def test_wrong_pin_and_missing_token_rejected(client):
    app_module.sessions.clear()
    assert client.post("/api/parent/verify", json={"pin": "9999"}).status_code == 401
    for path in ("/api/parent/match-last", "/api/parent/deposit", "/api/parent/settings", "/api/parent/undo"):
        assert client.post(path, json={}).status_code == 401
        assert client.post(path, json={}, headers={"X-Parent-Token": "forged"}).status_code == 401
    assert client.get("/api/parent/export.csv").status_code == 401
    assert client.post("/api/parent/deposit", json={"amount_cents": 100},
                       headers={"Authorization": "Bearer nope"}).status_code == 401


def test_change_pin_and_logout(client):
    h = parent_headers(client)
    assert client.post("/api/parent/settings", json={"new_pin": "12"}, headers=h).status_code == 400
    assert client.post("/api/parent/settings", json={"new_pin": "abcd"}, headers=h).status_code == 400
    r = client.post("/api/parent/settings", json={"new_pin": "8642"}, headers=h)
    assert r.status_code == 200
    assert r.json()["settings"]["pin_is_default"] is False
    assert client.post("/api/parent/verify", json={"pin": "1234"}).status_code == 401
    h2 = parent_headers(client, "8642")
    assert client.post("/api/parent/logout", headers=h2).status_code == 200
    assert client.post("/api/parent/undo", headers=h2).status_code == 401


def test_pin_lockout_after_failures(client):
    for _ in range(config.PIN_MAX_FAILURES):
        client.post("/api/parent/verify", json={"pin": "0000"})
    r = client.post("/api/parent/verify", json={"pin": "1234"})
    assert r.status_code == 429
    app_module.sessions.clear()


def test_parent_settings_names(client):
    h = parent_headers(client)
    r = client.post("/api/parent/settings", json={"child_name": "Jaxon", "sound_enabled": False}, headers=h)
    assert r.json()["settings"]["sound_enabled"] is False
    assert client.post("/api/parent/settings", json={"child_name": ""}, headers=h).status_code == 400


# ------------------------------------------------------------------ milestones
def test_milestone_ladder_matches_build_plan():
    assert [(m["cents"], m["name"]) for m in config.MILESTONES] == [
        (1000, "First Deposit"), (2500, "Rising Saver"), (5000, "Super Saver"),
        (10000, "Professional Saver"), (25000, "Great Saver"),
        (50000, "Master Saver"), (100000, "Vault Legend")]


def test_professional_saver_boundary_at_100(client):
    h = parent_headers(client)
    client.post("/api/parent/deposit", json={"amount_cents": 9999, "source": "jaxon"}, headers=h)
    s = client.get("/api/state").json()
    assert s["current_milestone"]["name"] == "Super Saver"
    assert s["next_milestone"]["name"] == "Professional Saver"
    assert s["remaining_cents"] == 1
    res = demo(client, 1, "coin")  # not a real coin, but hits the boundary exactly
    names = [m["name"] for m in res["milestones_unlocked"]]
    assert names == ["Professional Saver"]
    s = res["summary"]
    assert s["total_cents"] == 10000
    assert s["current_milestone"]["name"] == "Professional Saver"
    assert s["next_milestone"]["name"] == "Great Saver"
    assert s["progress_pct"] == 0.0


def test_great_saver_boundary_at_250_counts_parent_match(client):
    h = parent_headers(client)
    client.post("/api/parent/deposit", json={"amount_cents": 20000, "source": "jaxon"}, headers=h)
    client.post("/api/parent/deposit", json={"amount_cents": 4900, "source": "parent_match"}, headers=h)
    s = client.get("/api/state").json()
    assert s["current_milestone"]["name"] == "Professional Saver"
    r = client.post("/api/parent/deposit", json={"amount_cents": 100, "source": "parent_match"}, headers=h)
    s = r.json()["summary"]
    assert s["total_cents"] == 25000
    assert [m["name"] for m in r.json()["milestones_unlocked"]] == ["Great Saver"]
    assert s["current_milestone"]["name"] == "Great Saver"
    assert "Great Saver" in [m["name"] for m in s["unlocked_milestones"]]


def test_multiple_milestones_in_one_deposit(client):
    res = demo(client, 10000)
    assert [m["name"] for m in res["milestones_unlocked"]] == [
        "First Deposit", "Rising Saver", "Super Saver", "Professional Saver"]
    h = parent_headers(client)
    r = client.post("/api/parent/deposit", json={"amount_cents": 90000, "source": "parent_match"}, headers=h)
    s = r.json()["summary"]
    assert s["next_milestone"] is None and s["progress_pct"] == 100.0
    assert len(s["unlocked_milestones"]) == 7


def test_progress_between_milestones(client):
    demo(client, 5000)
    demo(client, 2500)
    s = client.get("/api/state").json()
    assert s["current_milestone"]["name"] == "Super Saver"
    assert s["progress_pct"] == 50.0
    assert s["remaining_cents"] == 2500


# ------------------------------------------------------------------ GPIO pulse logic
def test_pulse_counter_counts_and_commits_after_quiet():
    pc = PulseCounter(timeout_ms=600, debounce_ms=8)
    for i in range(20):  # $20 bill: 20 pulses, 350 ms apart (slow pulse setting)
        assert pc.pulse(now=i * 0.35)
    last = 19 * 0.35
    assert pc.collect(now=last + 0.3) is None      # still within the quiet window
    assert pc.collect(now=last + 0.61) == 20
    assert pc.collect(now=last + 5) is None        # nothing left


def test_pulse_counter_filters_glitches():
    pc = PulseCounter(timeout_ms=600, debounce_ms=8)
    assert pc.pulse(now=1.000)
    assert not pc.pulse(now=1.002)   # 2 ms later = noise
    assert not pc.pulse(now=1.005)
    assert pc.pulse(now=1.050)
    assert pc.glitches_ignored == 2
    assert pc.collect(now=2.0) == 2


def test_bill_pulse_mapping():
    expected = {1: 100, 5: 500, 10: 1000, 20: 2000, 50: 5000, 100: 10000}
    for pulses, cents in expected.items():
        assert pulses_to_deposits(pulses, config.BILL_PULSE_MAP) == [cents]
    assert pulses_to_deposits(3, config.BILL_PULSE_MAP) == []
    assert pulses_to_deposits(7, config.BILL_PULSE_MAP, allow_split=False) == []


def test_coin_pulse_mapping_and_merged_trains():
    expected = {1: 5, 2: 10, 5: 25, 20: 100}
    for pulses, cents in expected.items():
        assert pulses_to_deposits(pulses, config.COIN_PULSE_MAP, allow_split=True) == [cents]
    # two quarters dropped back-to-back: 10 pulses -> two quarters
    assert pulses_to_deposits(10, config.COIN_PULSE_MAP, allow_split=True) == [25, 25]
    # quarter + nickel: 6 pulses
    assert sorted(pulses_to_deposits(6, config.COIN_PULSE_MAP, allow_split=True)) == [5, 25]
    # without splitting, unknown counts are rejected
    assert pulses_to_deposits(10, config.COIN_PULSE_MAP, allow_split=False) == []


def test_ambiguous_split_is_rejected():
    weird = {2: 10, 3: 100}
    # 6 = 3x2 (30c) or 2x3 (200c): ambiguous -> reject
    assert pulses_to_deposits(6, weird, allow_split=True) == []


def test_hardware_reader_records_deposit_without_gpio():
    recorded, unknown = [], []
    reader = HardwareReaderForTest(recorded, unknown)
    for i in range(5):
        reader.counters["bill"].pulse(now=10 + i * 0.35)
    reader.counters["coin"].pulse(now=10.0)
    reader.poll_once(now=10 + 4 * 0.35 + 0.2)
    assert recorded == [("coin", 5, 1)]  # coin finished; bill train still open
    reader.poll_once(now=12.5)
    assert ("bill", 500, 5) in recorded
    assert ("coin", 5, 1) in recorded
    for i in range(3):
        reader.counters["bill"].pulse(now=20 + i * 0.35)
    reader.poll_once(now=22)
    assert unknown == [("bill", 3)]


def HardwareReaderForTest(recorded, unknown):
    from gpio_reader import HardwareReader
    return HardwareReader(lambda m, c, p: recorded.append((m, c, p)),
                          lambda m, p: unknown.append((m, p)))


def test_gpiozero_not_imported_in_demo_mode():
    assert "gpiozero" not in sys.modules


# ------------------------------------------------------------------ export
def test_csv_export(client):
    demo(client, 2000)
    demo(client, 25, "coin")
    h = parent_headers(client)
    client.post("/api/parent/match-last", json={"percent": 100}, headers=h)
    r = client.get("/api/parent/export.csv", headers=h)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("id,created_at_utc,source,method,amount_cents")
    assert len(lines) == 4
    assert ",$20 bill," in lines[1]
    assert ",jaxon,coin,25,0.25,Quarter," in lines[2]
    assert ",parent_match,manual_match,25,0.25," in lines[3]
    # query-string token also works (download links)
    token = h["X-Parent-Token"]
    assert client.get(f"/api/parent/export.csv?token={token}").status_code == 200
