# Deploying Jaxon's ATM to the Raspberry Pi

The Pi never accepts inbound connections from the internet. Deployments are
**pulled**: either a self-hosted GitHub Actions runner on the Pi picks up a
tag-triggered job (implemented), or a timer on the Pi checks GitHub releases
over Tailscale/HTTPS (documented alternative).

## Layout on the Pi

| Path | Purpose | Owner / mode |
|---|---|---|
| `/opt/jaxon-atm/releases/<id>/` | Release code | `root:root`, not writable by the service |
| `/opt/jaxon-atm/current` | Symlink to the active release | root |
| `/opt/jaxon-atm/venv` | Python venv (`--system-site-packages` for gpiozero) | root |
| `/var/lib/jaxon-atm/jaxon_atm.db` | SQLite ledger | `jaxon-atm` `0750` dir |
| `/var/lib/jaxon-atm/backups/` | Nightly backups | `jaxon-atm` |
| `/etc/jaxon-atm/jaxon-atm.env` | Runtime settings | `root:jaxon-atm` `0640` |
| `/etc/jaxon-atm/parent-pin.hash` | Salted PBKDF2 hash of the initial Parent PIN | `root:jaxon-atm` `0640` |
| `/usr/local/sbin/jaxon-atm-deploy` | Fixed deploy helper used by the runner | `root:root` `0755` |

## 1. First install (manual, once)

Copy a release tarball (or this repository) to the Pi, then:

```bash
tar -xzf jaxon-atm-v1.0.0.tar.gz
cd jaxon-atm-v1.0.0
sudo deploy/install.sh --kiosk-user <desktop-user>
```

`install.sh` installs packages, creates the `jaxon-atm` system user (no login
shell) and adds it to `gpio`, installs the release under `/opt/jaxon-atm`,
creates the venv, writes the env file, generates a random initial Parent PIN if
none exists (**printed once**), installs the hardened systemd service and the
nightly backup timer, and health-checks `http://127.0.0.1:8000/api/state`.

To choose the initial PIN yourself instead of the random one, before the first
start of the app:

```bash
sudo deploy/set-parent-pin.sh          # prompts, does not echo
```

The hash file is only read when a **new** database is created. After that, change
the PIN in Parent Mode.

## 2. Self-hosted runner deploy (implemented in `.github/workflows/release.yml`)

1. Create a dedicated runner user and install the GitHub Actions runner on the Pi
   (repository **Settings → Actions → Runners → New self-hosted runner**, Linux
   ARM64). Give it the label **`jaxon-pi`** in addition to the default labels.
   Run it as a service under the `github-runner` user.
2. Install the fixed deploy helper and the narrow sudo rule:

   ```bash
   sudo install -m 0755 -o root -g root deploy/deploy-from-runner.sh /usr/local/sbin/jaxon-atm-deploy
   sudo install -m 0440 -o root -g root deploy/sudoers-jaxon-runner /etc/sudoers.d/jaxon-runner
   sudo visudo -cf /etc/sudoers.d/jaxon-runner
   ```

3. Optional but recommended: create a GitHub **environment** named
   `raspberry-pi` with required reviewers, so each deploy waits for approval.
4. Push a tag: `git tag v1.0.0 && git push origin v1.0.0`. The workflow builds the
   release, publishes it, and the `deploy-pi` job runs on the Pi.

Security notes:

- The runner connects **outbound** to GitHub over HTTPS. Do not port-forward
  anything to the Pi.
- Use a **private** repository. Self-hosted runners should not run workflows from
  untrusted forks. The deploy job only runs on `v*` tag pushes, never on pull
  requests.
- The runner user can only run `/usr/local/sbin/jaxon-atm-deploy` as root. That
  helper lives outside the runner workspace, checks the SHA-256 file, rejects
  archives with absolute or `..` paths, and then runs the release's `install.sh`.

## 3. Alternative: pull-based updates (no runner on the Pi)

Instead of a runner, a systemd timer on the Pi can check for new releases and
install them. Nothing listens for inbound connections.

1. Optional: join the Pi to your Tailscale network (`tailscale up`) so you can
   administer it over SSH through the tailnet without exposing SSH publicly.
   Tailscale is not required for updates; release downloads use outbound HTTPS.
2. For a private repository, give the Pi a fine-grained, read-only token
   (Contents: read) stored in `/etc/jaxon-atm/update-token` (`root:root 0600`).
3. A timer (for example daily) runs a small script that:
   - queries `https://api.github.com/repos/<owner>/<repo>/releases/latest`,
   - downloads `jaxon-atm-vX.Y.Z.tar.gz` and `.sha256` only if the tag is newer
     than the installed `VERSION`,
   - calls `sudo /usr/local/sbin/jaxon-atm-deploy <tarball> <sha256>`,
   - logs the result to the journal.

This path is documented but not implemented in this repository.

## 4. systemd hardening

`systemd/jaxon-atm.service` runs as `User=jaxon-atm` with
`SupplementaryGroups=gpio` and includes `NoNewPrivileges=yes`,
`CapabilityBoundingSet=` (empty), `ProtectSystem=strict` with
`ReadWritePaths=/var/lib/jaxon-atm`, `ProtectHome=yes`, `PrivateTmp=yes`,
kernel/control-group protections, `RestrictAddressFamilies=AF_UNIX AF_INET
AF_INET6`, `RestrictNamespaces`, `RestrictSUIDSGID`, `LockPersonality` and a system-call
filter.

`PrivateDevices=` is intentionally not set because it would hide
`/dev/gpiochip*` and break gpiozero. `MemoryDenyWriteExecute=` is not set
because it has not been tested with the Pi's GPIO libraries.

Review the result on the Pi:

```bash
systemd-analyze security jaxon-atm.service
```

## 5. Nightly backups

`jaxon-atm-backup.timer` runs `deploy/backup.sh` every night at 02:30 (with up to
10 minutes random delay, and `Persistent=true` so a missed run happens at boot).
The script uses SQLite's online backup API, checks integrity, and deletes backups
older than 30 days. Copy `/var/lib/jaxon-atm/backups/` off the Pi periodically.

```bash
systemctl list-timers jaxon-atm-backup.timer
sudo systemctl start jaxon-atm-backup.service   # test a backup now
```

## 6. Automatic OS security updates

```bash
sudo apt-get install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades   # answer Yes
cat /etc/apt/apt.conf.d/20auto-upgrades
# Expect:
#   APT::Periodic::Update-Package-Lists "1";
#   APT::Periodic::Unattended-Upgrade "1";
sudo unattended-upgrade --dry-run --debug
```

Also change the default Raspberry Pi OS user password, disable unused services,
and keep SSH limited to the local network or Tailscale, with password login off.

## 7. Rollback

`install.sh` rolls back automatically if the new release fails its health check.
To roll back manually:

```bash
ls -1dt /opt/jaxon-atm/releases/*/
sudo ln -sfn /opt/jaxon-atm/releases/<older-id> /opt/jaxon-atm/current
sudo systemctl restart jaxon-atm
```
