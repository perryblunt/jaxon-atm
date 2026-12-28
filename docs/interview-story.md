# Interview story: Jaxon's ATM as a DevSecOps project

## The one-minute version

Jaxon's ATM is a father-son build: a Raspberry Pi piggy bank in a 3D-printed ATM
cabinet that reads bills and coins and shows Jaxon his savings. I turned it into a
small but complete DevSecOps pipeline. Every change is tested and scanned before it
can merge, the enclosure CAD is verified automatically, and a version tag ships a
checked release to the Pi without opening any inbound port.

## Situation

The app started as a hobby project: FastAPI, SQLite, a touchscreen UI and GPIO
pulse reading through an optocoupler. It worked, but it was deployed by copying a
folder to the Pi, it ran with a well-known default Parent PIN (`1234`), and nothing
checked code, dependencies or CAD before it reached the device.

## What I built

1. **Shift-left checks.** A pre-commit config runs ruff, gitleaks, shellcheck and
   actionlint before code is committed.
2. **CI on every push and pull request.** pytest, ruff and shellcheck, Bandit for
   Python SAST, pip-audit for known vulnerable dependencies, Trivy filesystem
   scanning that fails on HIGH or CRITICAL findings, and gitleaks over the full git
   history. A CycloneDX SBOM is generated and uploaded as an artifact.
3. **Infrastructure-as-code for hardware.** The enclosure is parametric OpenSCAD.
   When `cad/**` changes, CI rebuilds the STLs and checks that every part is a
   closed (manifold) mesh and fits the Elegoo Neptune 4 Max build volume.
4. **Supply-chain hygiene.** All third-party actions are pinned to full commit
   SHAs, workflow tokens are read-only by default, checkout credentials are not
   persisted, and Dependabot proposes updates for pip and Actions.
5. **Secure delivery.** A `v*` tag re-runs the checks, builds a tarball with a
   SHA-256 checksum and SBOM, and publishes a GitHub release. A self-hosted runner
   on the Pi pulls the job over an outbound connection. It can only run one fixed
   root-owned helper through sudo, which verifies the checksum and extracts the
   archive safely. The installer switches releases atomically, health-checks the
   service and rolls back if it does not come up.
6. **Hardened runtime.** The service runs as a dedicated `jaxon-atm` user in the
   `gpio` group, listens on `127.0.0.1` only, and uses systemd sandboxing
   (`NoNewPrivileges`, `ProtectSystem=strict`, empty capability set, restricted
   syscalls and address families). A nightly timer makes consistent SQLite backups,
   and unattended-upgrades keeps the OS patched.
7. **Secrets.** The hardcoded default PIN is gone from production. The initial PIN
   is provisioned as a salted PBKDF2 hash in a root-owned file, or generated
   randomly and shown once. The old `1234` default exists only in test mode.

## Decisions and trade-offs

- **Self-hosted runner vs pull-based updates.** The runner gives visible deploy
  logs in GitHub, but a self-hosted runner executes workflow code on the device.
  I limited it to tag-triggered deploys, kept the privileged helper outside the
  workspace, and recommend a private repository. The pull-based Tailscale
  alternative in `deploy/README.md` removes the runner from the Pi entirely.
- **Committed STLs.** The printable STLs and preview images are committed so
  anyone can print without installing OpenSCAD, and the CAD workflow rebuilds and
  re-checks them whenever the sources change.
- **Random PIN fallback.** For laptop demo use, a missing PIN secret generates a
  random PIN instead of failing. On the Pi, `PARENT_PIN_REQUIRED=1` makes startup
  fail closed instead.

## Results

- 37 automated tests (the original 31 plus 6 for PIN provisioning).
- Lint, SAST, dependency, filesystem and secret scans pass locally.
- All 9 enclosure STLs rebuild as manifold meshes that fit the printer.

## What I would add next

- Sign releases and SBOMs with Sigstore cosign and verify the signature on the Pi.
- Upload Trivy results as SARIF to GitHub code scanning.
- Add a scheduled weekly scan so new CVEs in unchanged dependencies are caught.
- Run the deploy on the real Pi and record `systemd-analyze security` output.
