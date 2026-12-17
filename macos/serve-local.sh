#!/bin/bash
# Optional network boundary for the whole gateway and its Fish child.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
state="${MIA_HOME:-$HOME/Library/Application Support/Mia}"
mkdir -p "$state"
export MIA_FISH_LOG="$state/fish.log"
if [[ -d "$state/models" ]]; then
  export MIA_FISH_SIDECAR="${MIA_FISH_SIDECAR:-$state/models/bin/fish-sidecar}"
  export MIA_FISH_MODEL="${MIA_FISH_MODEL:-$state/models/direct25bit}"
  export MIA_SESAME_PROMPTS="${MIA_SESAME_PROMPTS:-$state/models/prompts}"
  export MIA_COHERE_MODEL="${MIA_COHERE_MODEL:-$state/models/cohere-transcribe-2.0}"
fi
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
exec /usr/bin/sandbox-exec -f macos/local-server.sb .venv/bin/python app/server.py --host 127.0.0.1 --port 8899
