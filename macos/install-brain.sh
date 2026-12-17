#!/bin/bash
# Install an agent in this user's login session. Never bind a public interface.
set -euo pipefail
cd "$(dirname "$0")/.."
state="$HOME/Library/Application Support/Mia"
label=org.amirite.mia.brain
agent="$HOME/Library/LaunchAgents/$label.plist"
domain="gui/$(id -u)"
if [[ ${1:-} == --remove ]]; then
  launchctl bootout "$domain/$label" || true
  rm -f "$agent"
  exit
fi
if launchctl print "$domain/$label" >/dev/null 2>&1; then
  launchctl kickstart -k "$domain/$label"
  exit
fi
if lsof -nP -iTCP:8899 -sTCP:LISTEN >/dev/null; then
  echo "Port 8899 is busy. Stop the previous gateway first." >&2
  exit 1
fi
umask 077
mkdir -p "$state" "$HOME/Library/LaunchAgents"
chmod 700 "$state"
touch "$state/gateway.log"
chmod 600 "$state/gateway.log"
.venv/bin/python - "$label" "$agent" "$state" <<'PY'
import plistlib,sys
from pathlib import Path
label,path,state=sys.argv[1:]
payload=dict(Label=label, WorkingDirectory=str(Path.cwd()), RunAtLoad=True,
    ProgramArguments=[str(Path.cwd()/"macos"/"serve-local.sh")],
    KeepAlive=True,ThrottleInterval=30,Umask=0o077,
    EnvironmentVariables=dict(PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"),
    StandardOutPath=state+"/gateway.log",StandardErrorPath=state+"/gateway.log")
with open(path,"xb") as f:
    plistlib.dump(payload,f)
PY
launchctl bootstrap "$domain" "$agent"
