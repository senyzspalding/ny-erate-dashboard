#!/usr/bin/env bash
# Install the NY E-rate dashboard on Ubuntu: venv, first data load, systemd service + weekly refresh.
# Run from the project folder as the user who should own it:   ./install.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="$(id -un)"
cd "$DIR"

sudo apt-get install -y python3-venv >/dev/null
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

if [ ! -f erate_ny.sqlite ]; then
  echo "First data load from USAC (about 2-5 minutes)..."
  .venv/bin/python erate.py fetch
fi

for f in erate-dashboard.service erate-refresh.service erate-refresh.timer; do
  sed -e "s#__DIR__#$DIR#g" -e "s#__USER__#$USER_NAME#g" "deploy/$f" | sudo tee "/etc/systemd/system/$f" >/dev/null
done
sudo systemctl daemon-reload
sudo systemctl enable --now erate-dashboard.service erate-refresh.timer

echo
echo "Dashboard is listening on 127.0.0.1:8470 (local only)."
echo "Test:          curl -s http://127.0.0.1:8470/api/meta | head -c 200"
echo "Refresh now:   sudo systemctl start erate-refresh   (logs: journalctl -u erate-refresh)"
echo "Apache setup:  see 'Publishing behind Apache' in README.md"
