"""Pulse-counting driver for the bill and coin acceptors.

Each acceptor reports money as a burst ("train") of short pulses.  We count
the pulses, wait until the line has been quiet for PULSE_TRAIN_TIMEOUT_MS,
then convert the count to cents with the maps in ``config.py``.

``gpiozero`` is imported ONLY when hardware mode is requested, so this module
imports cleanly on any laptop.  ``PulseCounter`` has no hardware dependency at
all, so unit tests can feed it fake timestamps.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

import config

log = logging.getLogger("jaxon_atm.gpio")


class PulseCounter:
    """Thread-safe accumulator for one pulse line.

    * ``pulse(now)`` is called once per detected pulse (edge).
    * Pulses arriving sooner than ``debounce_ms`` after the previous accepted
      pulse are treated as glitches and ignored.
    * ``collect(now)`` returns the pulse count once the line has been quiet
      for ``timeout_ms``, otherwise ``None``.
    ``now`` values are seconds from any monotonic clock.
    """

    def __init__(self, timeout_ms: int = 600, debounce_ms: int = 8,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.timeout_s = max(0, timeout_ms) / 1000.0
        self.debounce_s = max(0, debounce_ms) / 1000.0
        self.clock = clock
        self._lock = threading.Lock()
        self._count = 0
        self._last_pulse: Optional[float] = None
        self.glitches_ignored = 0

    def pulse(self, now: Optional[float] = None) -> bool:
        """Register one pulse. Returns True if counted, False if a glitch."""
        now = self.clock() if now is None else now
        with self._lock:
            if self._last_pulse is not None and (now - self._last_pulse) < self.debounce_s:
                self.glitches_ignored += 1
                return False
            self._count += 1
            self._last_pulse = now
            return True

    def collect(self, now: Optional[float] = None) -> Optional[int]:
        """Return the finished train's pulse count, or None if still going."""
        now = self.clock() if now is None else now
        with self._lock:
            if self._count == 0 or self._last_pulse is None:
                return None
            if (now - self._last_pulse) >= self.timeout_s:
                count, self._count = self._count, 0
                return count
            return None

    @property
    def pending(self) -> int:
        with self._lock:
            return self._count


def pulses_to_deposits(count: int, pulse_map: dict[int, int],
                      allow_split: bool = False) -> list[int]:
    """Convert a pulse count into one or more deposit amounts (cents).

    Returns ``[]`` when the count is unknown (and cannot be split safely).
    With ``allow_split`` an unknown count may be explained as several known
    values in a row, but only if the total value is the same for every way.
    """
    if count in pulse_map:
        return [pulse_map[count]]
    if not allow_split or count <= 0:
        return []

    # Dynamic programming: for each subtotal, track one combination and whether
    # all combinations give the same total cents.
    values = sorted(pulse_map)
    best: list[Optional[list[int]]] = [None] * (count + 1)
    totals: list[Optional[set[int]]] = [None] * (count + 1)
    best[0], totals[0] = [], {0}
    for sub in range(1, count + 1):
        for v in values:
            if v <= sub and best[sub - v] is not None:
                combo = best[sub - v] + [pulse_map[v]]  # type: ignore[operator]
                sums = {t + pulse_map[v] for t in totals[sub - v]}  # type: ignore[union-attr]
                if best[sub] is None or len(combo) < len(best[sub]):  # type: ignore[arg-type]
                    best[sub] = combo
                totals[sub] = sums if totals[sub] is None else totals[sub] | sums  # type: ignore[operator]
    if best[count] is None or len(totals[count] or ()) != 1:
        return []
    return list(best[count])  # type: ignore[arg-type]


class HardwareReader:
    """Watches both GPIO pulse lines and reports deposits via a callback.

    ``on_deposit(method, amount_cents, pulses)`` is called from the reader
    thread for every recognised bill or coin.
    ``on_unknown(method, pulses)`` is called for unrecognised pulse counts.
    """

    def __init__(self,
                 on_deposit: Callable[[str, int, int], None],
                 on_unknown: Optional[Callable[[str, int], None]] = None,
                 bill_pin: int = config.BILL_PULSE_PIN,
                 coin_pin: int = config.COIN_PULSE_PIN,
                 active_low: bool = config.ACTIVE_LOW,
                 timeout_ms: int = config.PULSE_TRAIN_TIMEOUT_MS,
                 debounce_ms: int = config.DEBOUNCE_MS,
                 bill_map: Optional[dict[int, int]] = None,
                 coin_map: Optional[dict[int, int]] = None,
                 split_coins: bool = config.COIN_SPLIT_MERGED_TRAINS) -> None:
        self.on_deposit = on_deposit
        self.on_unknown = on_unknown
        self.bill_pin, self.coin_pin = bill_pin, coin_pin
        self.active_low = active_low
        self.timeout_ms = timeout_ms
        self.bill_map = dict(bill_map or config.BILL_PULSE_MAP)
        self.coin_map = dict(coin_map or config.COIN_PULSE_MAP)
        self.split_coins = split_coins
        self.counters = {
            "bill": PulseCounter(timeout_ms, debounce_ms),
            "coin": PulseCounter(timeout_ms, debounce_ms),
        }
        self._devices: list = []
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # -- lifecycle -------------------------------------------------------- #
    def start(self) -> None:
        from gpiozero import Button  # imported lazily: only on the Pi

        for method, pin in (("bill", self.bill_pin), ("coin", self.coin_pin)):
            # Active-low wiring: internal pull-up, the pulse pulls the pin LOW.
            # Active-high wiring: internal pull-down, the pulse drives the pin HIGH.
            # Either way the START of a pulse is gpiozero's "pressed" event.
            device = Button(pin, pull_up=self.active_low, bounce_time=None)
            device.when_pressed = self._make_handler(method)
            self._devices.append(device)
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="pulse-reader", daemon=True)
        self._thread.start()
        log.info("GPIO pulse reader started (bill=GPIO%s, coin=GPIO%s, active_low=%s)",
                 self.bill_pin, self.coin_pin, self.active_low)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        for device in self._devices:
            try:
                device.close()
            except Exception:  # pragma: no cover
                log.debug("Ignoring error while closing GPIO device", exc_info=True)
        self._devices.clear()

    # -- internals -------------------------------------------------------- #
    def _make_handler(self, method: str) -> Callable[[], None]:
        counter = self.counters[method]

        def handler() -> None:
            if counter.pulse():
                log.debug("%s pulse (%d pending)", method, counter.pending)
        return handler

    def _run(self) -> None:
        poll_s = min(0.05, max(0.01, self.timeout_ms / 1000.0 / 4))
        while not self._stop.wait(poll_s):
            self.poll_once()

    def poll_once(self, now: Optional[float] = None) -> None:
        """Check both counters for finished trains (also handy in tests)."""
        for method, counter in self.counters.items():
            count = counter.collect(now)
            if count is not None:
                self._handle_train(method, count)

    def _handle_train(self, method: str, count: int) -> None:
        pulse_map = self.bill_map if method == "bill" else self.coin_map
        amounts = pulses_to_deposits(count, pulse_map,
                                     allow_split=(method == "coin" and self.split_coins))
        if not amounts:
            log.warning("Unknown %s pulse count: %d pulses - not credited. "
                        "Check the acceptor settings / pulse map in config.py.", method, count)
            if self.on_unknown:
                try:
                    self.on_unknown(method, count)
                except Exception:
                    log.exception("on_unknown callback failed")
            return
        if len(amounts) > 1:
            log.info("%s train of %d pulses split into %s cents", method, count, amounts)
        for amount in amounts:
            try:
                self.on_deposit(method, amount, count)
            except Exception:
                log.exception("Failed to record %s deposit of %d cents", method, amount)
