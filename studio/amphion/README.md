# AmphionLive 4B with David's voice

AmphionLive-1.0-4B on the M5 Pro, speaking with a cloned David voice. The v2
tuning targets tempo, cadence and intonation against David's own corpus
(3.80 words/s median, 99.0 Hz, pitch range 7.7 st, move 0.159 st, |fall|
3.5 st, dwell 29.5 %).

## What v2 changed

| knob | v1 | v2 |
|---|---|---|
| talker model | Qwen3-TTS Base 0.6B 8-bit | **Qwen3-TTS Base 1.7B 8-bit** (better range/identity; same RTF) |
| sampling temperature | 0.7 | **0.5** (smaller terminal fall, more natural dwell) |
| clause splitting | comma after 6 words + sentence | **sentence-level only** (`AMPHION_TTS_MIN_COMMA_WORDS=999`), no mid-sentence prosody resets |
| tempo | raw (~2.6 words/s) | **1.35×** ffmpeg `atempo` + loudnorm −16 LUFS / −1 dBTP |
| ICL reliability | 1.05 rep penalty | 1.5 rep penalty when `AMPHION_VOICE_MODE=icl` (no codec glitches) |

`amphion-david.patch` adds a reference-clip mode to the fast `mlx-audio`
talker and these tuning env vars:

- `AMPHION_VOICE_AUDIO` — reference WAV (loaded at 24 kHz; we use
  [`studio/voices/waveform3/david.wav`](../voices/waveform3/david.wav)).
- `AMPHION_VOICE_MODE` — `speaker` (x-vector cloning, fast, default) or `icl`
  (reference audio + `AMPHION_VOICE_TEXT` transcript; optional, slower).
- `AMPHION_TTS_TEMPERATURE` (0.5), `AMPHION_TTS_TOP_K` (50),
  `AMPHION_TTS_TOP_P` (0.9), `AMPHION_TTS_REPETITION` (1.05),
  `AMPHION_TTS_MIN_COMMA_WORDS` (999 for David).

## Setup and run

```bash
studio/amphion/setup.sh                      # once: AmphionLive @ 18e2c7c + patch + ~11 GB models
studio/amphion/run_david.sh question.wav answer.wav --json-out report.json
```

`run_david.sh` renders with `run_wav.py`, then applies the 1.35× tempo stretch
and loudness normalization. `TEMPO=1.0` skips the stretch; `KEEP_RAW=1` keeps
`answer.wav.raw.wav`. Defaults live in `~/.cache/amphion-david/`:

| var | default |
|---|---|
| `AMPHION_DIR` | `~/.cache/amphion-david/AmphionLive` |
| `AMPHION_MODEL` | `~/.cache/amphion-david/models/amphion-4b` |
| `Q3_TTS_MODEL` | `~/.cache/amphion-david/models/qwen3-tts-base-1.7b-8bit` |
| `PY` | this repo's `.venv/bin/python` |

For the live/server entry points the two `AMPHION_VOICE_*` env vars work the
same way (the patch hooks the shared MLX engine). For live playback at the
same pace, set the browser's `preservesPitch` playback rate to 1.35 (or apply
a streaming time-stretch); the offline wrapper uses ffmpeg `atempo`.

```bash
export AMPHION_VOICE_AUDIO=studio/voices/waveform3/david.wav
export AMPHION_VOICE_MODE=speaker
export AMPHION_TTS_TEMPERATURE=0.5 AMPHION_TTS_MIN_COMMA_WORDS=999
PYTHONPATH=$AMPHION_DIR/mac .venv/bin/python $AMPHION_DIR/mac/live.py \
  --model-dir $AMPHION_MODEL --talker-backend mlx-audio \
  --mlx-audio-model $Q3_TTS_MODEL --voice david
# or: python -m amphionlive_mlx.server --model-dir $AMPHION_MODEL \
#       --talker-backend mlx-audio --mlx-audio-model $Q3_TTS_MODEL --voice david
```

Live microphone testing was not possible on the Mac mini (no mic); the offline
80 ms frame-locked runner is the evidence here.

## Measured (v2 defaults, after 1.35× stretch + loudnorm)

| take | dur | words/s | identity | f0 vs 99.3 | range | move | fall | dwell | talker RTF / TTFA | peak mem |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| demo "M5 MacBook Pro?" | 10.14 s | 3.46 | 0.766 | −0.72 st | 8.0 st | 0.207 | +6.9 | 23.9 % | 0.32 / 0.24 s | 6.72 GB |
| Q2 reef (1.2 s pause) | 9.60 s | 3.23 | 0.783 | −0.67 st | 8.6 st | 0.235 | 0.0 | 29.5 % | 0.32 / 0.46 s | 6.74 GB |
| Q3 17×24 | 2.62 s | 2.34 | 0.700 | −0.83 st | 8.1 st | 0.214 | 0.0 | 19.3 % | 0.35 / 0.33 s | 6.69 GB |
| Q1 capital | 1.58 s | 4.88 | 0.688 | −1.31 st | 7.4 st | 0.360 | +6.5 | 35.2 % | 0.33 / 0.19 s | 6.69 GB |

Raw 1.7B output before the 1.35× stretch: demo 12.96–13.44 s, 2.70–2.71
words/s, identity 0.852–0.863, f0 95–98 Hz, range 7.9–8.3 st, dwell 23–25 %.
Time-stretching costs ~0.08–0.09 on the embedding-identity metric (0.86 →
~0.77) even though pitch and range hold; `TEMPO=1.0` keeps the higher raw
score if the listener prefers the slower pace. The demo's text ("a strong
upgrade over the M3 models") is the 4B Thinker's own answer, not a fact check.

## Listening pack

[samples/amphion-david/](../../samples/amphion-david/):
`david-demo.m4a`, `david-q2pause.m4a`, `david-q3.m4a`, `david-q1.m4a`.
Raw metrics: [results/](results/) (`metrics.json` and per-take JSON).

## Why not the native Dots talker voice path?

The bundled Dots talker supports native voice conditioning through
`<name>_xvec.npy` / `<name>_cond.npy` (we verified our x-vector extraction by
reproducing the shipped `ryan_xvec.npy` at cosine 1.0), and the GPU server
accepts a `NAME_ref_16k.wav` directly. On this M5 Pro the Dots talker itself
was the problem: with the built-in `ryan` voice it ran at **186 ms per 160 ms
patch (RTF 2.7, TTFA 5.3 s)** at 4 ODE steps — useful offline, not real-time.
The mlx-audio + Qwen3-TTS Base path keeps the same Thinker and 80 ms duplex
loop while adding David's voice at talker RTF 0.3–0.4.

## Change surface

`amphion-david.patch` changes only `mac/amphionlive_mlx/engine.py` and
`mac/amphionlive_mlx/talker.py` of AmphionLive commit `18e2c7c`
(Apache-2.0 upstream; patch under the same licence).
