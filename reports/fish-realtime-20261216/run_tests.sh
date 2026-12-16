#!/bin/zsh
# Local Fish Realtime1-Mini (deeflect Swift+MLX direct25bit) test suite
set -u
BIN=/tmp/fish/fish-realtime-mlx/.build/xcode/Build/Products/Release/fish-realtime
MODEL=/tmp/fish/models/direct25bit
TTS=/tmp/fish/models/qwen3-tts-customvoice-1.7b-4bit
A=/tmp/fish/audio
R=/tmp/fish/results
mkdir -p "$R" "$R/wav"

run() {
  local name="$1"; shift
  echo "=== $name $(date +%H:%M:%S)"
  /usr/bin/time -l "$BIN" --model "$MODEL" "$@" > "$R/$name.log" 2>&1
  local rc=$?
  echo "exit=$rc"
  grep -E "^\[|^max|maximum resident|real|user|sys" "$R/$name.log" | tail -8
}

# 0. TTS smoke
run tts-only --tts "$TTS" --voice "serena, warm and witty" --tts-only "Hello! This is Qwen three T T S speaking locally on the Mac mini." --wav-out "$R/wav/tts-only.wav"

# 1. Thinker text answers (normal mode), with transcripts
run answer-q1 --audio "$A/q1.wav" --max-tokens 96 --temp 0
run answer-q2 --audio "$A/q2_pause.wav" --max-tokens 160 --temp 0
run answer-q3 --audio "$A/q3.wav" --max-tokens 128 --temp 0
run answer-q4 --audio "$A/q4.wav" --max-tokens 160 --temp 0
run answer-q5 --audio "$A/q5.wav" --max-tokens 128 --temp 0

# 2. Thinker text answers (think mode), with transcripts
run think-q3 --audio "$A/q3.wav" --think --max-tokens 512 --temp 0.6
run think-r1 --audio "$A/r1.wav" --think --max-tokens 512 --temp 0.6
run think-r2 --audio "$A/r2.wav" --think --max-tokens 512 --temp 0.6

# 3. Bench (1 warmup + 3 timed): normal mode on 4 clips
for c in q1 q2_pause q3 q4; do
  run bench-$c --audio "$A/$c.wav" --max-tokens 128 --bench
done

# 4. Bench think mode on reasoning clips (+ q3)
for c in q3 r1 r2; do
  run bench-think-$c --audio "$A/$c.wav" --think --max-tokens 512 --temp 0.6 --bench
done

# 5. Full S2S (Thinker + Qwen3 TTS) offline single turns
run s2s-q1 --audio "$A/q1.wav" --quant-audio 4 --temp 0.6 --max-tokens 96 --tts "$TTS" --voice "serena, warm and witty" --wav-out "$R/wav/s2s-q1.wav"
run s2s-r1-think --audio "$A/r1.wav" --think --quant-audio 4 --temp 0.6 --max-tokens 512 --tts "$TTS" --voice "ryan, clear and thoughtful" --wav-out "$R/wav/s2s-r1-think.wav"

# 6. Two-agent audio-to-audio duet, 2 turns, default think mode
run duet2 --quant-audio 4 --duet --duet-turns 2 --max-tokens 260 --tts "$TTS" --wav-out "$R/wav/duet2.wav"

echo "=== all done $(date +%H:%M:%S)"
