#!/bin/bash
# Optional network boundary for the whole gateway and its Fish child.
set -euo pipefail
cd "$(dirname "$0")/.."
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
exec /usr/bin/sandbox-exec -f macos/local-server.sb .venv/bin/python app/server.py --host 127.0.0.1 --port 8899
