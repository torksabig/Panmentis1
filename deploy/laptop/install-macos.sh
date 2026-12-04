#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ "$(uname -s)" != "Darwin" ]] || [[ "$EUID" == 0 ]]; then
    echo "Run this on macOS as the dedicated host user, not root." >&2
    exit 1
fi

project_root="$(cd "$(dirname "$0")/../.." && pwd -P)"
state_root="$HOME/.local/share/aether-brain"
domain="gui/$(id -u)"

if [[ ! -f "$project_root/.env" ]] || [[ ! -x "$project_root/.venv/bin/gunicorn" ]] || [[ ! -x "$project_root/.venv/bin/python" ]]; then
    echo "Create .env and install requirements.txt into .venv first." >&2
    exit 1
fi
if ! launchctl print "$domain" >/dev/null 2>&1; then
    echo "Log in to the macOS desktop as the host user before installing." >&2
    exit 1
fi

mkdir -p "$state_root/data" "$state_root/backups" "$state_root/logs"
chmod 700 "$state_root" "$state_root/data" "$state_root/backups" "$state_root/logs"
chmod 600 "$project_root/.env"
"$project_root/.venv/bin/python" "$project_root/deploy/laptop/render_launchd.py" --project "$project_root"
for name in web worker backup; do
    label="com.aetherapplied.brain.$name"
    plist="$HOME/Library/LaunchAgents/$label.plist"
    plutil -lint "$plist"
    if launchctl print "$domain/$label" >/dev/null 2>&1; then
        launchctl bootout "$domain/$label"
    fi
    launchctl bootstrap "$domain" "$plist"
done

echo "Launch agents loaded. Dashboard: http://127.0.0.1:5050"
echo "Keep this host user logged in and the Mac awake; jobs stop at logout."
echo "Check health and create the first backup using docs/laptop-hosting.md."
