# Jaxon's ATM

A father-son Raspberry Pi piggy bank shaped like an ATM, built as a small
DevSecOps project. Bills and coins go in through acceptors wired via a PC817
optocoupler, and a 1024×600 touchscreen shows Jaxon his savings, parent matches
and milestones.

![Assembled enclosure](cad/previews/assembly_front.png)

## Repository layout

```
.
├── app/                    FastAPI + SQLite + SSE backend, offline web UI, GPIO reader, tests
├── cad/                    OpenSCAD enclosure for the Elegoo Neptune 4 Max, STLs, previews
├── deploy/                 Pi installer, hardened systemd units, backup timer, deploy helper
├── docs/                   Pipeline diagram and interview write-up
├── .github/workflows/      CI, CAD and release/deploy workflows
├── .github/dependabot.yml  Weekly updates for pip and GitHub Actions
├── .pre-commit-config.yaml Local checks before each commit
├── SECURITY.md             Security policy and threat model
└── requirements-ci.txt     Pinned lint/scan tooling
```

## Quick start (laptop demo)

```bash
cd app
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
DEMO_MODE=1 python app.py
```

Open http://localhost:8000. There is **no built-in default Parent PIN**. If no
hashed PIN is configured, a random PIN is generated when the database is first
created and printed once in the log. To choose one:

```bash
python -m pin_hash --out ./data/parent-pin.hash
PARENT_PIN_HASH_FILE=./data/parent-pin.hash DEMO_MODE=1 python app.py
```

See [app/README.md](app/README.md) for features, wiring and calibration.

## Enclosure

`cad/` contains the corrected single-piece enclosure for the **Elegoo Neptune 4
Max** (420 × 420 × 480 mm). Dimensions marked `// MEASURE WITH CALIPERS` are
starting estimates; print `stl/06_test_fit_template_single.stl` first. See
[cad/README.md](cad/README.md).

**Why the STLs and previews are committed:** they are about 5.5 MB in total, and
committing them lets anyone download and print the parts without installing
OpenSCAD. The CAD workflow rebuilds every STL from source and re-runs the
manifold and bed-fit checks whenever `cad/**` changes, and uploads the rebuilt
STLs as an artifact.

## Pipeline

| Workflow | Trigger | What it does |
|---|---|---|
| [CI](.github/workflows/ci.yml) | push to `main`, pull requests | pytest, ruff, shellcheck, Bandit, pip-audit, Trivy (fails on HIGH/CRITICAL), gitleaks full-history secret scan, CycloneDX SBOM artifact |
| [CAD](.github/workflows/cad.yml) | changes under `cad/**` | installs OpenSCAD, rebuilds STLs, checks manifold meshes and Neptune 4 Max fit, uploads STLs |
| [Release](.github/workflows/release.yml) | tag `v*` | re-runs checks, builds tarball + SHA-256 + SBOM, publishes a GitHub release, deploys on the Pi's self-hosted runner (`jaxon-pi`) |

Diagram and design notes: [docs/pipeline.md](docs/pipeline.md).
Interview write-up: [docs/interview-story.md](docs/interview-story.md).

### Local checks

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r app/requirements.txt -r requirements-ci.txt
(cd app && python -m pytest -v)
ruff check app deploy
bandit -c .bandit -r app deploy -ll
pip-audit -r app/requirements.txt --strict
gitleaks git . --redact
trivy fs --scanners vuln,misconfig,secret --severity HIGH,CRITICAL --exit-code 1 .
(cd cad && bash build_and_check.sh)
pre-commit install
```

## Deploying to the Pi

See [deploy/README.md](deploy/README.md): first install, self-hosted runner
setup, the pull-based Tailscale alternative, systemd hardening, nightly backups
and unattended-upgrades.

## After pushing to GitHub

1. Protect `main`: require pull requests and the `Tests and lint`,
   `Security scans` and (for CAD changes) `Build STLs and check fit` checks.
2. If the repository belongs to an organization, add a `GITLEAKS_LICENSE` secret.
3. Optionally create the `raspberry-pi` environment with required reviewers.
