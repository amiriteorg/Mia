# Raw run logs — Fish Realtime1-Mini local test, 2026-12-16

Test report: `reports/fish-realtime-20261216.md`.
Audio clips: `samples/fish-realtime/`.

- Runtime: `deeflect/fish-realtime-mlx@999b7a43ca7c965eb24df6345583ba337fabbe2b`
  (Swift + MLX, MIT), built with `xcodebuild -configuration Release`.
- Thinker: `deeflect/realtime1-mini-thinker-mlx-direct25bit@592c2e12`
  (13.99 GB local-dir download).
- TTS: `mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-4bit@f35faf19`
  (2.31 GB) and, for the David clone runs,
  `~/.cache/amphion-david/models/qwen3-tts-base-1.7b-8bit` (2.9 GB) with
  `studio/amphion/david_ref.wav` + `david_ref.txt`.
- Hardware: Apple M5 Pro, 48 GB, macOS 27.2.1, Xcode 27.2.
- Inputs: 16 kHz mono WAVs made with macOS `say` (Daniel for Q1–Q5, Samantha
  for R1/R2). Q2 has a 1.2 s silence inserted between the two phrases.
- ASR verification: repo `.venv` + Parakeet TDT 0.6B v3 via `tools/repair.py`.

## Files

- `run_tests.sh` — main test suite (paths point at the deleted `/tmp/fish`
  scratch tree; kept as the exact runner).
- `suite.out` — stdout of the main suite.
- `tts-only.log`, `tts-david.log` — standalone TTS checks.
- `answer-*.log` — single greedy Thinker answers (`--temp 0`).
- `think-*.log` — single Thinker answers with `--think --temp 0.6`.
- `bench-*.log` — Thinker `--bench` runs (1 warmup + 3 timed).
- `bench-think-*.log` — same with `--think --temp 0.6`.
- `s2s-q1.log`, `s2s-r1-think.log` — first cold full S2S runs (CustomVoice).
- `s2s-q1-warm.log`, `s2s-q4-warm.log`, `s2s-r1-think-warm.log` — second
  pass full S2S runs (CustomVoice).
- `s2s-david-q2.log` — Thinker + Qwen3-TTS Base 8-bit with David's reference.
- `s2s-check.log` — SileroVAD + SmartTurn + TTS smoke check (no Thinker).
- `s2s-david-r1-think.log` — Thinker (think) + David clone on R1. **Latency
  numbers in this log are excluded**: an unrelated Unreal Engine build on the
  same machine started while this run was in progress (load average > 25, Metal
  shader compiler at 300–400% CPU), roughly tripling load/encode/TTS times. The
  audio output itself was valid; stdout buffering reordered transcript lines in
  the log.
- `duet2.log`, `duet4.log` — 2-turn and 4-turn audio-to-audio duets with
  Qwen3-TTS CustomVoice (serena / ryan).
- `live-startup.log` — `--live` with AEC on: fails at CoreAudio init `-10875`.
- `live-startup-noaec.log` — `--live --no-aec`: loads, prints `[listening...]`,
  then was killed after 18 s because there is no way to feed speech into the
  virtual input.
- `asr.json`, `asr-duet4.json`, `asr-david.json` — Parakeet transcripts of the
  generated clips (`s2s-david-r1-think.wav` was not transcribed).

## Timing hygiene

All numbers used in the report (`bench-*`, `think-*`, `s2s-q1*`, `s2s-q4-warm`,
`s2s-r1-think*`, `duet*`, `tts-*`, `s2s-check`) were collected 22:29–22:34
local time, before the unrelated Unreal build started at 22:35:06. The tail of
`s2s-david-q2` overlapped the first seconds of that build; its TTS/Thinker
figures are consistent with the other clean runs, but the 18.45 GB memory peak
is unaffected by CPU contention.

The audio WAVs from `/tmp/fish/results/wav` were converted to 48 kHz AAC
(192 kb/s) in `samples/fish-realtime/`; raw WAVs and weights were deleted.
