#!/bin/bash
# One-time setup for AmphionLive-1.0-4B on Apple silicon with a cloned voice.
# Downloads ~10 GB into ~/.cache/amphion-david (override with AMPHION_HOME).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOME_DIR="${AMPHION_HOME:-$HOME/.cache/amphion-david}"
AMPHION_DIR="$HOME_DIR/AmphionLive"
COMMIT="18e2c7c9c6bd2784531fcddb634511152e8a02e3"
HF="${HF:-$HOME/.local/bin/hf}"

mkdir -p "$HOME_DIR/models"
if [ ! -d "$AMPHION_DIR/.git" ]; then
  git clone https://github.com/AmphionTeam/AmphionLive.git "$AMPHION_DIR"
  git -C "$AMPHION_DIR" checkout "$COMMIT"
fi
if ! grep -q "AMPHION_VOICE_AUDIO" "$AMPHION_DIR/mac/amphionlive_mlx/engine.py"; then
  git -C "$AMPHION_DIR" apply "$HERE/amphion-david.patch"
fi

"$HF" download AmphionLive/AmphionLive-1.0-4B-MLX-4bit --local-dir "$HOME_DIR/models/amphion-4b"
"$HF" download mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit --local-dir "$HOME_DIR/models/qwen3-tts-base-0.6b-8bit"

echo "Ready."
echo "  AMPHION_DIR=$AMPHION_DIR"
echo "  Run: studio/amphion/run_david.sh question.wav answer.wav"
