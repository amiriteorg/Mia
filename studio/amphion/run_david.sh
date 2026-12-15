#!/bin/bash
# Run AmphionLive-1.0-4B with the cloned David voice, tuned for tempo and intonation.
#
#   studio/amphion/run_david.sh INPUT.wav OUTPUT.wav [extra run_wav.py args...]
#
# Defaults: Qwen3-TTS 1.7B Base 8-bit cloning, temperature 0.5, sentence-level
# clauses (no mid-sentence comma splits), 1.35x tempo-stretch to David's natural
# pace, loudness normalized to -16 LUFS / -1 dBTP. Set TEMPO=1.0 for raw pace.
#
# Environment:
#   AMPHION_DIR   AmphionLive checkout (default: ~/.cache/amphion-david/AmphionLive)
#   AMPHION_MODEL 4B MLX bundle (default: ~/.cache/amphion-david/models/amphion-4b)
#   Q3_TTS_MODEL  Qwen3-TTS Base clone model (default: ~/.cache/amphion-david/models/qwen3-tts-base-1.7b-8bit)
#   TEMPO         time-stretch applied after rendering (default: 1.35; 1.0 = off)
#   PY            Python with MLX + mlx-audio (default: repo .venv)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
AMPHION_DIR="${AMPHION_DIR:-$HOME/.cache/amphion-david/AmphionLive}"
AMPHION_MODEL="${AMPHION_MODEL:-$HOME/.cache/amphion-david/models/amphion-4b}"
Q3_TTS_MODEL="${Q3_TTS_MODEL:-$HOME/.cache/amphion-david/models/qwen3-tts-base-1.7b-8bit}"
PY="${PY:-$REPO/.venv/bin/python}"
TEMPO="${TEMPO:-1.35}"

if [ $# -lt 2 ]; then
  echo "usage: $0 INPUT.wav OUTPUT.wav [extra run_wav.py args...]" >&2
  exit 2
fi
IN="$1"; OUT="$2"; shift 2

export AMPHION_VOICE_AUDIO="${AMPHION_VOICE_AUDIO:-$REPO/studio/voices/waveform3/david.wav}"
export AMPHION_VOICE_MODE="${AMPHION_VOICE_MODE:-speaker}"
export AMPHION_TTS_TEMPERATURE="${AMPHION_TTS_TEMPERATURE:-0.5}"
export AMPHION_TTS_MIN_COMMA_WORDS="${AMPHION_TTS_MIN_COMMA_WORDS:-999}"
export PYTHONPATH="$AMPHION_DIR/mac${PYTHONPATH:+:$PYTHONPATH}"

RAW="${OUT}.raw.wav"
"$PY" "$AMPHION_DIR/mac/run_wav.py" \
  --model-dir "$AMPHION_MODEL" \
  --input "$IN" --output "$RAW" \
  --talker-backend mlx-audio \
  --mlx-audio-model "$Q3_TTS_MODEL" \
  --voice david \
  --tail-silence-s "${TAIL_SILENCE:-20}" \
  "$@"

if [ "$TEMPO" = "1.0" ]; then
  mv -f "$RAW" "$OUT"
else
  ffmpeg -y -v error -i "$RAW" \
    -af "atempo=${TEMPO},loudnorm=I=-16:TP=-1:LRA=11" \
    -ar 48000 -ac 1 -c:a pcm_s16le "$OUT"
  if [ "${KEEP_RAW:-0}" != "1" ]; then rm -f "$RAW"; fi
fi
echo "Wrote $OUT (tempo ${TEMPO}x, -16 LUFS)"
