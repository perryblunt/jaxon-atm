# Security policy

## Reporting a vulnerability

This is a home and portfolio project. If you find a security issue, please open a
private GitHub security advisory on this repository (Security → Advisories →
Report a vulnerability) instead of a public issue. Include the affected file,
steps to reproduce, and the impact you observed.

## Scope and threat model

- The backend listens on `127.0.0.1` only and is meant to be used from the kiosk
  browser on the same Raspberry Pi. Do not expose port 8000 to the network or
  the internet.
- Parent Mode is protected by a 4-digit PIN with salted PBKDF2 hashing,
  constant-time comparison, and a lockout after repeated failures. A 4-digit PIN
  protects against casual changes by a child, not against a determined attacker
  with local access.
- Bill and coin pulse wires run at 12 V and must pass through the PC817
  optocoupler board. Never connect them directly to a GPIO pin.

## Secrets handling

- There is no built-in default Parent PIN in production. The initial PIN is
  provisioned as a salted PBKDF2 hash (`PARENT_PIN_HASH_FILE`, default
  `/etc/jaxon-atm/parent-pin.hash`, `root:jaxon-atm 0640`).
- `JAXON_ATM_TESTING=1` enables the test-only default PIN `1234`. Never set it on
  the Pi.
- `.env`, `*.hash` and database files are git-ignored. gitleaks runs in
  pre-commit and in CI over the full history.

## Pipeline controls

See [docs/pipeline.md](docs/pipeline.md) for the checks that run on every change
and the supply-chain controls (SHA-pinned actions, least-privilege tokens,
Dependabot, checksum-verified deploys).
