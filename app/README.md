# Jaxon's ATM Piggy Bank — Software

A home ATM-style savings machine for Jaxon. Bills and coins go in, a 1024×600
touchscreen shows **Total Savings**, **Jaxon's Deposits** and **Parent Match**
separately, and an animated piggy-bank buddy named **Penny** celebrates every
deposit and milestone.

| Total savings | Level |
|---|---|
| $10 | First Deposit |
| $25 | Rising Saver |
| $50 | Super Saver |
| $100 | **Professional Saver** |
| $250 | **Great Saver** |
| $500 | Master Saver |
| $1,000 | Vault Legend |

Milestones count **Total Savings**, so parent matches help Jaxon level up too
(same ladder as the build plan).

---

## 1. Run in Demo Mode on your laptop (3 commands)

You need Python 3.10 or newer. No hardware needed.

```bash
cd jaxon-atm-software
python3 -m venv venv
venv/bin/pip install -r requirements.txt        # Windows: venv\Scripts\pip
DEMO_MODE=1 venv/bin/python app.py              # Windows: set DEMO_MODE=1 && venv\Scripts\python app.py
```

(On Windows PowerShell use `$env:DEMO_MODE=1; venv\Scripts\python app.py`.)
If you skip `DEMO_MODE=1` on a laptop it still starts in Demo Mode automatically.

Open **http://localhost:8000** in Chrome. Tap the **DEMO** pill (or press `D`)
to open the demo deposit bar, then tap bills ($1–$100) and coins (5¢–$1).
Tap the small **lock** icon for Parent Mode. **There is no built-in default PIN.** On a laptop, if no hashed PIN is configured, a random PIN is generated the first time the database is created and printed once in the terminal log. To choose your own, run `python3 -m pin_hash --out ./data/parent-pin.hash` and set `PARENT_PIN_HASH_FILE=./data/parent-pin.hash` in `.env`. Change it in Parent Mode whenever you like.

Run the tests any time with: `venv/bin/python -m pytest -v`

## 2. Customize

Copy `.env.example` to `.env` to change settings:

| Setting | What it does |
|---|---|
| `DEMO_MODE` | `1` demo, `0` hardware. Empty = auto-detect |
| `BANK_NAME` | Title in the top bar (default `JAXON'S BANK`) |
| `BILL_PULSE_MAP` / `COIN_PULSE_MAP` | `pulses:cents` pairs, see section 4 |
| `PULSE_TRAIN_TIMEOUT_MS` | Quiet time that ends one bill/coin (default 600) |
| `BILL_PULSE_PIN`, `COIN_PULSE_PIN` | BCM GPIO pins (default 17 and 27) |
| `ACTIVE_LOW` | `true` if the optocoupler pulls the pin LOW (normal) |
| `PARENT_PIN_HASH_FILE` / `PARENT_PIN_HASH` | Salted PBKDF2 hash of the PIN used the **first** time the database is created (from `python3 -m pin_hash`) |
| `PARENT_PIN_REQUIRED` | `1` = refuse to create a new database without a hashed PIN (set on the Pi) |

In **Parent Mode** (lock icon → PIN) you can:

* **Match Last Deposit** at 50%, 100% or 200%.
* **Add money manually** as a Parent Match or as a Jaxon deposit (e.g. birthday money).
* Set **Auto-Match**: Off, 50%, 100%, 200%. When on, every Jaxon deposit instantly
  adds a linked Parent Match. The match is recorded in the app as a promise to add
  that money to the vault, so drop the matching cash in when convenient.
* **Undo Last** (tap twice to confirm). Undoing a deposit also removes its automatic match.
* **Export CSV** of the whole ledger.
* **Change PIN**.

Milestone names and amounts live in `MILESTONES` in `config.py`.

## 3. Deploy to the Raspberry Pi and boot into the kiosk

1. Copy the `jaxon-atm-software` folder to the Pi, e.g. into `/home/pi/` (USB stick or `scp`).
2. On the Pi:
   ```bash
   cd ~/jaxon-atm-software
   bash install.sh
   ```
   The script installs Python, Chromium and gpiozero, creates `venv`, copies
   `.env` (and sets `DEMO_MODE=0` on a Pi), installs the `jaxon-atm` systemd
   service, adds a kiosk autostart entry, and turns on desktop auto-login.
3. Reboot: `sudo reboot`. The backend starts, then Chromium opens Jaxon's Bank full screen.

Useful commands:

```bash
sudo systemctl status jaxon-atm      # is the backend running?
sudo journalctl -u jaxon-atm -f      # live log (shows pulse counts)
sudo systemctl restart jaxon-atm
```

Manual kiosk test: `bash start-kiosk.sh` (press Alt+F4 to exit).

## 4. Wiring (safely) and calibrating pulses

> **Safety:** the bill and coin acceptors run on **12 V**. A Raspberry Pi GPIO pin
> is destroyed by more than 3.3 V. Every pulse wire goes **through a PC817
> optocoupler board**. Never connect an acceptor pulse wire straight to the Pi.
> Jerome does all wiring with the power unplugged.

Typical optocoupler-board wiring (active-low, the default):

```
Bill acceptor pulse (TB-74 yellow) ──► IN1 on opto board      Coin acceptor signal (white) ──► IN2
Acceptor GND / 12V supply GND       ──► GND on opto INPUT side (common ground for inputs)
Opto OUTPUT side:  VCC ─► Pi 3.3V (pin 1)     GND ─► Pi GND (pin 6)
                   OUT1 ─► Pi GPIO17 (pin 11)  OUT2 ─► Pi GPIO27 (pin 13)
```

When a pulse arrives, the optocoupler pulls the GPIO LOW; the Pi's internal
pull-up holds it HIGH otherwise. If your board works the opposite way, set
`ACTIVE_LOW=false`.

Power: acceptors use the 12 V supply; the Pi uses its own USB-C supply. Only the
grounds of the **input** side are shared as the acceptor maker specifies.

**Calibrate:**

1. Set the bill acceptor to its slow pulse speed and the default 1 pulse per $1
   (TB-74 USD7: switches 1–3 off).
2. Program the coin acceptor: nickel = 1, dime = 2, quarter = 5, dollar coin = 20 pulses; slow pulse width.
3. Run `sudo journalctl -u jaxon-atm -f`, insert each bill and coin once, and
   check the credited amounts on screen.
4. If counts differ, change `BILL_PULSE_MAP` / `COIN_PULSE_MAP` in `.env`
   (format `pulses:cents`, e.g. for 1 pulse per bill: `1:100,2:500,3:1000,4:2000,5:5000,6:10000`)
   and restart the service.

Unknown pulse counts are logged and **not** credited; add the money in Parent Mode.
Coins dropped very quickly can merge into one train: if the count can only mean
one total (e.g. 10 pulses = two quarters), it is split and credited
(`COIN_SPLIT_MERGED_TRAINS=true`). Hardware deposits are always recorded as
Jaxon's deposits; parents match afterwards in Parent Mode.

## 5. Troubleshooting

| Problem | Fix |
|---|---|
| `python3: command not found` / old Python | Install Python 3.10+ |
| Port 8000 busy | Set `PORT=8001` in `.env` and open that port |
| Screen shows “Reconnecting…” | Backend stopped: `sudo systemctl restart jaxon-atm` |
| No sound until a tap | Browsers block autoplay; `start-kiosk.sh` passes `--autoplay-policy=no-user-gesture-required`. Tap once if needed |
| Deposits not counted on the Pi | Check `DEMO_MODE=0`, optocoupler wiring, `journalctl` for “Unknown … pulse count”, try `ACTIVE_LOW` |
| Double counts | Raise `DEBOUNCE_MS` (e.g. 15) |
| One bill counted as two | Lower `PULSE_TRAIN_TIMEOUT_MS` a little, but keep it above the gap between pulses (~300 ms) |
| Forgot the PIN | Stop the service, delete `data/jaxon_atm.db` to reset everything (loses the ledger), or restore a backup |
| Screen goes blank | `start-kiosk.sh` disables blanking; check it ran from autostart |

Back up `data/jaxon_atm.db` to a USB stick now and then.

## Files

```
config.py            settings from .env, pulse maps, milestone ladder
db.py                SQLite ledger, PIN hashing, milestones
gpio_reader.py       pulse counter + gpiozero hardware reader
app.py               FastAPI server, API, live events (SSE)
static/              offline touchscreen UI (HTML/CSS/JS, inline SVG, Web Audio sounds)
tests/test_app.py    pytest suite
install.sh           Raspberry Pi setup
jaxon-atm.service    systemd unit template
start-kiosk.sh       Chromium kiosk launcher
```
