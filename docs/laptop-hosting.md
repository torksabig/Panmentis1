# Old-laptop hosting: single-user pilot

This setup runs the existing dashboard and worker on a dedicated Linux laptop
with systemd or a Mac with launchd. It does not deploy to AWS, connect Neon, replace SQLite, enable
external writes, or change the existing model budgets and human approval gates.
Native Python services avoid needing Docker on this small host. Windows service
installation is not covered by this installer.

## What continues when your main device closes

The laptop worker runs independently of browser requests. Tasks, checkpoints,
deliverables, reviews, decisions, CRM snapshots and usage reservations stay in
one SQLite database. The service manager restarts crashed services; the existing worker
reclaims expired leases. Internet-dependent work cannot continue while offline.
Deadlines still include downtime, and recovery can repeat an uncertain model call
without refunding its reservation. This is a pilot, not high-availability hosting.

## Prepare the host

Use a supported Linux distribution with systemd or a supported macOS release, Python 3.11 or newer, an SSH
server if you need remote access, a dedicated non-root user, security updates,
disk encryption and sufficient free disk space. Disable sleep/suspend and lid-close
sleep while plugged in using the laptop's power settings. Keep it ventilated;
do not rely on a damaged battery for backup power. Monitor storage and power.

On macOS, enable Remote Login only for the dedicated user if SSH is needed.
Keep that user logged in to the desktop (locking the screen is fine). LaunchAgents
stop at logout and start after login, not before login at boot. FileVault can also
require a person to unlock the disk after reboot. This setup does not enable
automatic login or install privileged system-wide LaunchDaemons. Use Linux with
lingering if unattended recovery after logout/reboot is required.

Transfer the platform source to this laptop, but not `.env`, `.venv`, raw database
files with active WAL writers, or unrelated private research files. Recreate the
environment and configure credentials directly on the laptop:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
chmod 600 .env
```

Demo is the default and incurs no inference. For Bedrock, configure the exact
model and prices as in the root README and use restricted, renewable credentials
through boto3's credential chain. Interactive login sessions may expire on an
unattended host. A background service must have a working credential-renewal
mechanism before live inference can be considered reliable. Never copy broad AWS
credentials into the app source or chat. Notion remains read-only; no token is
needed for demo operation. Supabase values are only for its separate health check.

## Import existing task history, optionally

Create a consistent snapshot on the original computer before transferring it:

```sh
.venv/bin/python -m company_brain.backup --output /absolute/private/path/brain-transfer.sqlite3
```

Transfer this private file over SSH or another encrypted channel. Before starting
either service on the new host, place a verified copy at
`~/.local/share/aether-brain/data/company-brain.sqlite3`. The installer uses this
location regardless of `.env`'s `BRAIN_DATABASE`; an absent database starts empty.
Use the same model configuration as the saved tasks. Do not run two hosts against
copied task queues: pending work could execute independently on both hosts.
Stop the original worker before starting the imported queue on the laptop.

## Start services (only on the intended laptop)

Make sure port 5050 is free. The installer detects Linux or macOS; do not run it
on your main computer unless you intend to make that computer the host.

### Linux

Read the four units in `deploy/laptop/` first:

```sh
bash deploy/laptop/install.sh
sudo loginctl enable-linger "$USER"
systemctl --user status aether-brain-web aether-brain-worker
curl --fail http://127.0.0.1:5050/health/local
journalctl --user -u aether-brain-worker -n 50
```

Enabling lingering keeps the user's service manager running after logout and
starts it at boot. It requires explicit administrator action; the installer does
not perform it. Units restart on failure, with a bounded restart rate. Persistent
configuration failures need fixing and `systemctl --user reset-failed` before
restarting. A successful web health check proves only the web process and local
database are reachable, not worker progress, Notion or Bedrock connectivity.

### macOS

Read `deploy/laptop/install-macos.sh` and `deploy/laptop/render_launchd.py` first.
Run from the host user's desktop session:

```sh
bash deploy/laptop/install.sh
launchctl print "gui/$(id -u)/com.aetherapplied.brain.worker"
curl --fail http://127.0.0.1:5050/health/local
tail -n 50 "$HOME/.local/share/aether-brain/logs/worker.error.log"
```

The installer renders three owner-only plists in `~/Library/LaunchAgents`, loads
them, and starts web/worker jobs immediately. Paths with spaces are supported;
credentials stay in `.env` or the SDK credential chain, not in the plists. Failed
web/worker processes restart with a ten-second throttle. Persistent configuration
errors still require fixing; inspect both `.log` and `.error.log` files. Logs are
not automatically rotated: archive or truncate them safely and monitor disk use.
After a configuration change, run the installer again to reload all three jobs.
Existing plists pointing at another installation are not replaced.

To stop jobs before restoring data, unload all three (including scheduled backups):

```sh
for name in web worker backup; do
    launchctl bootout "gui/$(id -u)/com.aetherapplied.brain.$name"
done
```

Run the installer again to start them after restoration. Do not use a forced
`kickstart -k` on an active backup. A web health check does not prove worker or
external-service connectivity.

## Private access from the main computer

The dashboard still rejects non-loopback requests. Do not expose port 5050 on the
LAN/internet or put the app behind a public tunnel. Use an SSH local forward:

```sh
ssh -N -L 127.0.0.1:5051:127.0.0.1:5050 laptop-user@laptop-address
```

Open `http://127.0.0.1:5051` on your main computer. Configure SSH key authentication
and restrict who can log in. The forward closes with the SSH client, but workers
keep running on the laptop. This is private access to a single-user app, not
employee authentication or multi-user authorization.

## Backups and recovery

Both setups create daily snapshots in `~/.local/share/aether-brain/backups`.
Linux's persistent timer catches up after downtime. Trigger and inspect a Linux backup:

```sh
systemctl --user start aether-brain-backup.service
journalctl --user -u aether-brain-backup.service -n 20
systemctl --user list-timers aether-brain-backup.timer
```

On macOS, the backup runs at 03:00 local time while the agent is loaded. launchd
can catch a calendar event missed during sleep after wake; do not assume catch-up
after power-off or logout. After the web health check succeeds, create the first
backup manually and inspect the result:

```sh
launchctl kickstart "gui/$(id -u)/com.aetherapplied.brain.backup"
tail -n 20 "$HOME/.local/share/aether-brain/logs/backup.log"
tail -n 20 "$HOME/.local/share/aether-brain/logs/backup.error.log"
```

`kickstart` requests asynchronous execution; confirm a new snapshot and a zero
last exit code using `launchctl print`, rather than treating the request as success.

Snapshots use SQLite's backup API, check integrity/foreign keys, and publish a new
owner-only file without overwriting anything. They include sensitive customer and
task data. There is no automatic deletion or off-device upload: monitor disk use,
keep an appropriate retention policy and copy verified snapshots to encrypted
off-device storage. Daily local snapshots alone cannot survive laptop/disk loss.

To restore, stop both services and disable/unload scheduled backups first. On Linux,
stop `aether-brain-backup.timer` and any active `aether-brain-backup.service` too;
restart the timer after restoration. Use the backup CLI with the chosen snapshot
as `--database` and a fresh staging path as `--output` to verify it again. Move the
entire current database and any `-wal`/`-shm` sidecars to a private recovery folder
while no processes have the database open. Put the verified staging file at the
service database path with permissions 600, then restart both services. Never
restore over a running database. Restoring rolls back decisions and accounting to
the snapshot; do not replay previously executed external work blindly. Bedrock
charges incurred since the snapshot are not undone by restoration.

## Acceptance check before using real tasks

1. Submit a demo task, close the browser, reopen it and verify completion.
2. Restart the worker; verify its service returns and subsequent tasks complete.
3. Run a backup and restore it to a separate test database, not the live database.
4. Reboot the laptop; on macOS log in/unlock first, then check the services, backup schedule and SSH-forwarded dashboard.
5. Verify expired credentials/offline errors and budget limits before enabling AI.

## Next platform step

Add a PostgreSQL adapter for Neon with equivalent transactions, fencing,
idempotency and budget reservations, then migrate and validate task history.
Neon is not yet used by these services. Its free tier needs quota monitoring;
constant queue polling can keep database compute awake. Durable task scheduling,
authenticated reviewers and approval-gated external actions remain separate work.
