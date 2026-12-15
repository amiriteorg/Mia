#!/bin/bash
# Run AmphionLive-1.0-4B with the cloned David voice.
#
#   studio/amphion/run_david.sh INPUT.wav OUTPUT.wav [extra run_wav.py args...]
#
# Environment:
#   AMPHION_DIR   AmphionLive checkout (default: ~/.cache/amphion-david/AmphionLive)
#   AMPHION_MODEL 4B MLX bundle (default: ~/.cache/amphion-david/models/amphion-4b)
#   Q3_TTS_MODEL  Qwen3-TTS Base clone model (default: ~/.cache/amphion-david/models/qwen3-tts-base-0.6b-8bit)
#   PY            Python with MLX + mlx-audio (default: repo .venv)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
AMPHION_DIR="${AMPHION_DIR:-$HOME/.cache/amphion-david/AmphionLive}"
AMPHION_MODEL="${AMPHION_MODEL:-$HOME/.cache/amphion-david/models/amphion-4b}"
Q3_TTS_MODEL="${Q3_TTS_MODEL:-$HOME/.cache/amphion-david/models/qwen3-tts-base-0.6b-8bit}"
PY="${PY:-$REPO/.venv/bin/python}"

if [ $# -lt 2 ]; then
  echo "usage: $0 INPUT.wav OUTPUT.wav [extra run_wav.py args...]" >&2
  exit 2
fi
IN="$1"; OUT="$2"; shift 2

export AMPHION_VOICE_AUDIO="${AMPHION_VOICE_AUDIO:-$REPO/studio/voices/waveform3/david.wav}"
export AMPHION_VOICE_MODE="${AMPHION_VOICE_MODE:-speaker}"
export PYTHONPATH="$AMPHION_DIR/mac${PYTHONPATH:+:$PYTHONPATH}"

exec "$PY" "$AMPHION_DIR/mac/run_wav.py" \
  --model-dir "$AMPHION_MODEL" \
  --input "$IN" --output "$OUT" \
  --talker-backend mlx-audio \
  --mlx-audio-model "$Q3_TTS_MODEL" \
  --voice david \
  --tail-silence-s "${TAIL_SILENCE:-20}" \
  "$@"
