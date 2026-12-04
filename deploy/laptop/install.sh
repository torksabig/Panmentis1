#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ "$(uname -s)" == "Darwin" ]]; then
    exec bash "$(dirname "$0")/install-macos.sh"
fi

if [[ "$(uname -s)" != "Linux" ]] || ! command -v systemctl >/dev/null; then
    echo "This installer requires Linux with a systemd user session." >&2
    exit 1
fi
if [[ "$EUID" == 0 ]]; then
    echo "Run this as the dedicated laptop user, not root." >&2
    exit 1
fi

project_root="$(cd "$(dirname "$0")/../.." && pwd -P)"
state_root="$HOME/.local/share/aether-brain"
unit_root="$HOME/.config/systemd/user"

if [[ ! -f "$project_root/.env" ]] || [[ ! -x "$project_root/.venv/bin/gunicorn" ]]; then
    echo "Create .env and install requirements.txt into .venv first." >&2
    exit 1
fi
systemctl --user show-environment >/dev/null
mkdir -p "$state_root/data" "$state_root/backups" "$unit_root"
if [[ -e "$state_root/app" || -L "$state_root/app" ]]; then
    if [[ ! -L "$state_root/app" ]] || [[ "$(readlink "$state_root/app")" != "$project_root" ]]; then
        echo "Existing app path points elsewhere; refusing to replace it." >&2
        exit 1
    fi
else
    ln -s "$project_root" "$state_root/app"
fi
chmod 600 "$project_root/.env"
for unit in aether-brain-web.service aether-brain-worker.service aether-brain-backup.service aether-brain-backup.timer; do
    install -m 600 "$project_root/deploy/laptop/$unit" "$unit_root/$unit"
done
systemctl --user daemon-reload
systemctl --user enable --now aether-brain-web.service aether-brain-worker.service aether-brain-backup.timer
echo "Services enabled. Dashboard: http://127.0.0.1:5050"
echo "Verify health, logs and restart recovery using docs/laptop-hosting.md."
echo "To run after logout/reboot, explicitly enable user lingering as documented."
