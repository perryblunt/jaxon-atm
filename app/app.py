"""FastAPI backend for Jaxon's ATM piggy bank.

Serves the offline touchscreen UI from ./static and a small JSON API.
Run it with:  python -m uvicorn app:app --host 127.0.0.1 --port 8000
(or simply:   python app.py)
"""
from __future__ import annotations

import asyncio
import hmac
import json
import logging
import secrets
import threading
import time
from contextlib import asynccontextmanager
from typing import Any, Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import config
import db
from gpio_reader import HardwareReader

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("jaxon_atm")


# --------------------------------------------------------------------------- #
# Live events (Server-Sent Events)
# --------------------------------------------------------------------------- #
class EventBus:
    """Fan-out of JSON events to every connected browser."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    def _deliver(self, event: dict[str, Any]) -> None:
        for q in list(self._subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def publish(self, event: dict[str, Any]) -> None:
        """Thread-safe: may be called from the GPIO reader thread."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            self._deliver(event)
        else:
            loop.call_soon_threadsafe(self._deliver, event)


bus = EventBus()


# --------------------------------------------------------------------------- #
# Parent sessions (short-lived, in memory)
# --------------------------------------------------------------------------- #
class ParentSessions:
    def __init__(self) -> None:
        self._tokens: dict[str, float] = {}
        self._failures = 0
        self._locked_until = 0.0
        self._lock = threading.Lock()

    def locked_for(self) -> int:
        with self._lock:
            remaining = self._locked_until - time.monotonic()
            return int(remaining) + 1 if remaining > 0 else 0

    def record_failure(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= config.PIN_MAX_FAILURES:
                self._locked_until = time.monotonic() + config.PIN_LOCKOUT_SECONDS
                self._failures = 0

    def issue(self) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._failures = 0
            now = time.monotonic()
            self._tokens = {t: exp for t, exp in self._tokens.items() if exp > now}
            self._tokens[token] = now + config.PARENT_TOKEN_TTL_SECONDS
        return token

    def valid(self, token: Optional[str]) -> bool:
        if not token:
            return False
        now = time.monotonic()
        with self._lock:
            for known, expires in list(self._tokens.items()):
                if expires <= now:
                    del self._tokens[known]
                    continue
                if hmac.compare_digest(known.encode(), token.encode()):
                    return True
        return False

    def revoke(self, token: Optional[str]) -> None:
        if not token:
            return
        with self._lock:
            for known in list(self._tokens):
                if hmac.compare_digest(known.encode(), token.encode()):
                    del self._tokens[known]

    def clear(self) -> None:
        with self._lock:
            self._tokens.clear()
            self._failures = 0
            self._locked_until = 0.0


sessions = ParentSessions()


def _extract_token(x_parent_token: Optional[str], authorization: Optional[str],
                   token: Optional[str]) -> Optional[str]:
    if x_parent_token:
        return x_parent_token
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return token


def require_parent(
    x_parent_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None, description="Only used for CSV download links"),
) -> str:
    candidate = _extract_token(x_parent_token, authorization, token)
    if not sessions.valid(candidate):
        raise HTTPException(status_code=401, detail="Parent Mode login required.")
    return candidate or ""


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def public_state() -> dict[str, Any]:
    state = db.get_summary()
    state["settings"] = db.get_settings()
    state["demo_mode"] = bool(config.DEMO_MODE)
    state["bank_name"] = config.BANK_NAME
    state["milestones"] = [dict(m) for m in config.MILESTONES]
    state["demo_bills_cents"] = sorted(set(config.BILL_PULSE_MAP.values()))
    state["demo_coins_cents"] = sorted(set(config.COIN_PULSE_MAP.values()))
    return state


def publish_deposit(result: dict[str, Any], origin: str) -> None:
    bus.publish({
        "type": "deposit",
        "origin": origin,
        "transaction": result["transaction"],
        "auto_match": result.get("auto_match"),
        "matched_deposit": result.get("matched_deposit"),
        "milestones_unlocked": result.get("milestones_unlocked", []),
        "state": public_state(),
    })
    for milestone in result.get("milestones_unlocked", []):
        bus.publish({"type": "milestone", "milestone": milestone})


def on_hardware_deposit(method: str, amount_cents: int, pulses: int) -> None:
    """Called by the GPIO reader thread for each recognised bill/coin."""
    log.info("Hardware %s deposit: %d pulses -> %s", method, pulses, db.format_money(amount_cents))
    result = db.record_deposit(amount_cents, method=method, source="jaxon",
                               note=f"{pulses} pulse(s)")
    publish_deposit(result, origin="hardware")


def on_hardware_unknown(method: str, pulses: int) -> None:
    bus.publish({"type": "unknown_pulses", "method": method, "pulses": pulses})


reader: Optional[HardwareReader] = None
hardware_error: Optional[str] = None


# --------------------------------------------------------------------------- #
# App lifecycle
# --------------------------------------------------------------------------- #
@asynccontextmanager
async def lifespan(_: FastAPI):
    global reader, hardware_error
    db.init_db()
    bus.bind_loop(asyncio.get_running_loop())
    if config.DEMO_MODE:
        log.info("Starting in DEMO MODE (no GPIO). Database: %s", db.get_db_path())
    else:
        try:
            reader = HardwareReader(on_hardware_deposit, on_hardware_unknown)
            reader.start()
        except Exception as exc:  # missing gpiozero, no permission, etc.
            hardware_error = f"{type(exc).__name__}: {exc}"
            reader = None
            log.error("Could not start GPIO reader (%s). The screen still works; "
                      "see README troubleshooting.", hardware_error)
    yield
    if reader is not None:
        reader.stop()


app = FastAPI(title="Jaxon's ATM Piggy Bank", version="1.0.0", lifespan=lifespan,
              docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def no_cache_static(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# --------------------------------------------------------------------------- #
# Request models
# --------------------------------------------------------------------------- #
class DemoDeposit(BaseModel):
    amount_cents: int = Field(..., description="Whole cents, e.g. 25 for a quarter")
    method: Literal["bill", "coin"] = "bill"
    label: Optional[str] = Field(default=None, max_length=40)


class PinIn(BaseModel):
    pin: str = Field(..., max_length=12)


class MatchLast(BaseModel):
    percent: Optional[int] = Field(default=None, ge=1, le=500)


class ParentDeposit(BaseModel):
    amount_cents: int
    source: Literal["jaxon", "parent_match"] = "parent_match"
    note: Optional[str] = Field(default=None, max_length=120)


class SettingsIn(BaseModel):
    auto_match_pct: Optional[int] = None
    sound_enabled: Optional[bool] = None
    child_name: Optional[str] = Field(default=None, max_length=20)
    mascot_name: Optional[str] = Field(default=None, max_length=20)
    new_pin: Optional[str] = Field(default=None, max_length=12)


def _ledger_error(exc: db.LedgerError) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
@app.get("/")
def index() -> FileResponse:
    return FileResponse(config.STATIC_DIR / "index.html")


@app.get("/api/state")
def api_state() -> dict[str, Any]:
    state = public_state()
    state["hardware_error"] = hardware_error
    return state


@app.get("/api/transactions")
def api_transactions(limit: int = Query(default=50, ge=1, le=1000)) -> dict[str, Any]:
    return {"transactions": db.get_transactions(limit)}


@app.get("/api/events")
async def api_events(request: Request) -> StreamingResponse:
    queue = bus.subscribe()

    async def stream():
        try:
            yield "retry: 2000\n\n"
            yield "event: hello\ndata: " + json.dumps({"type": "hello"}) + "\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f"event: {event.get('type', 'message')}\ndata: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            bus.unsubscribe(queue)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })


@app.post("/api/demo/deposit")
def api_demo_deposit(body: DemoDeposit) -> dict[str, Any]:
    if not config.DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demo deposits are disabled (DEMO_MODE=0).")
    if body.amount_cents <= 0:
        raise HTTPException(status_code=400, detail="amount_cents must be positive")
    try:
        result = db.record_deposit(body.amount_cents, method=body.method, source="jaxon",
                                   label=body.label, note="demo")
    except db.LedgerError as exc:
        raise _ledger_error(exc)
    publish_deposit(result, origin="demo")
    return result


# --------------------------------------------------------------------------- #
# Parent API
# --------------------------------------------------------------------------- #
@app.post("/api/parent/verify")
def api_parent_verify(body: PinIn) -> dict[str, Any]:
    wait = sessions.locked_for()
    if wait:
        raise HTTPException(status_code=429, detail=f"Too many tries. Wait {wait} seconds.")
    if not db.verify_pin(body.pin):
        sessions.record_failure()
        raise HTTPException(status_code=401, detail="Wrong PIN.")
    return {
        "token": sessions.issue(),
        "expires_in": config.PARENT_TOKEN_TTL_SECONDS,
        "pin_is_default": db.get_settings()["pin_is_default"],
    }


@app.post("/api/parent/logout")
def api_parent_logout(token: str = Depends(require_parent)) -> dict[str, Any]:
    sessions.revoke(token)
    return {"ok": True}


@app.post("/api/parent/match-last")
def api_match_last(body: Optional[MatchLast] = None, _: str = Depends(require_parent)) -> dict[str, Any]:
    try:
        result = db.match_last_deposit(percent=body.percent if body else None)
    except db.LedgerError as exc:
        raise _ledger_error(exc)
    publish_deposit(result, origin="parent_match")
    return result


@app.post("/api/parent/deposit")
def api_parent_deposit(body: ParentDeposit, _: str = Depends(require_parent)) -> dict[str, Any]:
    method = "manual_match" if body.source == "parent_match" else "manual_deposit"
    try:
        result = db.record_deposit(body.amount_cents, method=method, source=body.source,
                                   note=body.note or "Added in Parent Mode")
    except db.LedgerError as exc:
        raise _ledger_error(exc)
    publish_deposit(result, origin="parent_manual")
    return result


@app.post("/api/parent/settings")
def api_parent_settings(body: SettingsIn, _: str = Depends(require_parent)) -> dict[str, Any]:
    try:
        if body.new_pin is not None:
            db.update_pin(body.new_pin)
        settings = db.update_settings(
            auto_match_pct=body.auto_match_pct,
            sound_enabled=body.sound_enabled,
            child_name=body.child_name,
            mascot_name=body.mascot_name,
        )
    except db.LedgerError as exc:
        raise _ledger_error(exc)
    state = public_state()
    bus.publish({"type": "settings", "state": state})
    return {"settings": settings, "state": state}


@app.post("/api/parent/undo")
def api_parent_undo(_: str = Depends(require_parent)) -> dict[str, Any]:
    try:
        result = db.undo_last_transaction()
    except db.LedgerError as exc:
        raise _ledger_error(exc)
    state = public_state()
    bus.publish({"type": "undo", "deleted": result["deleted"], "state": state})
    return {"deleted": result["deleted"], "state": state}


@app.get("/api/parent/export.csv")
def api_parent_export(_: str = Depends(require_parent)) -> Response:
    csv_text = db.export_csv()
    filename = time.strftime("jaxon-atm-ledger-%Y%m%d.csv")
    return Response(content=csv_text, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
    })


@app.exception_handler(404)
async def not_found(request: Request, exc):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "Not found"}, status_code=404)
    return JSONResponse({"detail": "Not found"}, status_code=404)


# Static files last so /api routes win.
app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host=config.HOST, port=config.PORT, log_level="info")
