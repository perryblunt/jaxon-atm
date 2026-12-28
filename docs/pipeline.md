# DevSecOps pipeline

```mermaid
flowchart LR
    dev[Developer commit<br/>pre-commit: ruff, gitleaks, shellcheck, actionlint] --> pr[Push / Pull request]

    subgraph CI["CI workflow (every push to main and every PR)"]
        pr --> test[pytest]
        pr --> lint[ruff + shellcheck]
        pr --> sast[bandit SAST]
        pr --> deps[pip-audit]
        pr --> trivy[Trivy fs scan<br/>fail on HIGH/CRITICAL]
        pr --> leaks[gitleaks<br/>full git history]
        pr --> sbom[CycloneDX SBOM<br/>uploaded artifact]
    end

    subgraph CAD["CAD workflow (only when cad/** changes)"]
        pr -. cad change .-> scad[OpenSCAD rebuild STLs]
        scad --> check[stl_check.py<br/>manifold + fits 420x420x480]
        check --> stlart[STL artifact]
    end

    test --> merge[Merge to main<br/>branch protection + required checks]
    lint --> merge
    sast --> merge
    deps --> merge
    trivy --> merge
    leaks --> merge

    merge --> tag[Push tag v*]
    subgraph REL["Release workflow"]
        tag --> gate[Re-run tests, lint, bandit, pip-audit]
        gate --> pkg[Release tarball<br/>+ SHA-256 + SBOM]
        pkg --> ghrel[GitHub release]
        pkg --> runner[Self-hosted runner on the Pi<br/>label jaxon-pi, outbound only]
        runner --> helper[sudo deploy helper<br/>verify checksum, safe extract]
        helper --> install[deploy/install.sh<br/>health check + rollback]
    end

    install --> pi[jaxon-atm.service<br/>non-root user, systemd hardening]
    pi --> backup[Nightly SQLite backup timer]
```

## Gates

| Stage | Check | Fails when |
|---|---|---|
| Local | pre-commit | lint, secrets, whitespace, shell or workflow syntax problems |
| CI | pytest | any test fails |
| CI | ruff, shellcheck | lint or shell issues |
| CI | bandit | medium or high severity findings (`-ll`) |
| CI | pip-audit | known vulnerability in pinned dependencies |
| CI | Trivy | HIGH or CRITICAL vulnerability, misconfiguration or secret |
| CI | gitleaks | secret anywhere in git history |
| CAD | OpenSCAD + stl_check.py | warnings, non-manifold mesh, or part larger than the Neptune 4 Max bed |
| Release | release gate | any of tests, lint, bandit, pip-audit fail on the tagged commit |
| Deploy | checksum + health check | checksum mismatch, unsafe archive, or backend not healthy (rolls back) |

## Supply-chain controls

- Every third-party action is pinned to a full commit SHA, with the version in a comment.
- Workflow permissions default to `contents: read`; only the GitHub release job gets `contents: write`.
- `actions/checkout` uses `persist-credentials: false`.
- Dependabot watches pip dependencies and GitHub Actions weekly.
- The deploy helper runs from `/usr/local/sbin`, not from the runner workspace, and is the only command the runner user may run with sudo.
