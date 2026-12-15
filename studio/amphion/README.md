# AmphionLive 4B with David's voice

AmphionLive-1.0-4B (the fastest, cleanest model in the bake-off) running with
a cloned David voice on the M5 Pro. 5.7 GB peak, 80 ms full-duplex frames,
~15 ms Thinker per frame (55–71 tok/s), talker RTF 0.27–0.38, and long-answer
identity **0.845** at **+0.01 st** against David's corpus median (99.3 Hz).

## What was added

`amphion-david.patch` adds a reference-clip mode to AmphionLive's fast
`mlx-audio` talker:

- `AMPHION_VOICE_AUDIO`: reference WAV (any sample rate; loaded at 24 kHz).
- `AMPHION_VOICE_MODE`: `speaker` (default here) or `icl`.
  - `speaker` uses Qwen3-TTS **Base** `0.6B` with the reference clip's
    x-vector (`_prepare_generation_inputs(ref_audio=...)`). It is the fast,
    clean path we ship: short prefill, talker TTFA 0.17–0.40 s, 5.7 GB peak.
  - `icl` additionally needs `AMPHION_VOICE_TEXT` (exact transcript) and uses
    Qwen3-TTS's in-context cloning with the reference codes. Slightly higher
    identity on some clips, but a longer prompt (TTFA 0.4–0.65 s, 6.8 GB peak)
    and lower register on our tests (−1.5 st on the demo); optional.
- The model stays Qwen3-TTS **Base** (`mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit`),
  not CustomVoice, so all sessions speak with the reference voice.

The reference clip is the studio's existing
[`studio/voices/waveform3/david.wav`](../voices/waveform3/david.wav) (22.9 s,
24 kHz Waveform ref). No new reference audio was added.

## Setup and run

```bash
# once: clones AmphionLive at 18e2c7c, applies the patch, downloads ~10 GB
studio/amphion/setup.sh

# question.wav: 16 kHz mono WAV of the user
studio/amphion/run_david.sh question.wav answer.wav --json-out report.json
```

Environment overrides:

| variable | default |
|---|---|
| `AMPHION_DIR` / `AMPHION_HOME` | `~/.cache/amphion-david/AmphionLive` (`setup.sh` uses `AMPHION_HOME`) |
| `AMPHION_MODEL` | `~/.cache/amphion-david/models/amphion-4b` |
| `Q3_TTS_MODEL` | `~/.cache/amphion-david/models/qwen3-tts-base-0.6b-8bit` |
| `PY` | this repo's `.venv/bin/python` |

`run_david.sh` calls AmphionLive's `mac/run_wav.py` with
`--talker-backend mlx-audio --voice david`. The same two env vars work for the
live and server entry points (the patch hooks the shared MLX engine):

```bash
export AMPHION_VOICE_AUDIO=studio/voices/waveform3/david.wav
export AMPHION_VOICE_MODE=speaker
PYTHONPATH=$AMPHION_DIR/mac .venv/bin/python $AMPHION_DIR/mac/live.py \
  --model-dir $AMPHION_MODEL --talker-backend mlx-audio \
  --mlx-audio-model $Q3_TTS_MODEL --voice david
# or: python -m amphionlive_mlx.server --model-dir $AMPHION_MODEL \
#       --talker-backend mlx-audio --mlx-audio-model $Q3_TTS_MODEL --voice david
```

Live microphone testing was not possible on the Mac mini (no mic and the
server was shut down after the bake-off); the offline 80 ms frame-locked runner
is the evidence here.

## Measured

Reference: `studio/voices/waveform3/david.wav`; speaker mode; Qwen3-TTS Base
0.6B 8-bit; 4B AmphionLive MLX bundle.

| take | audio | identity vs David anchor | f0 (Δ vs 99.3 Hz) | talker RTF / TTFA | peak mem |
|---|---|---|---|---|---|
| demo "What do you think of the new M5 MacBook Pro?" | 13.84 s | **0.835** | 102.5 Hz (+0.55 st) | 0.38 / 0.27 s | 5.69 GB |
| Q2 Great Barrier Reef (with 1.2 s pause) | 11.92 s | **0.845** | 99.4 Hz (+0.01 st) | 0.29 / 0.22 s | 5.69 GB |
| Q3 "17 times 24" | 3.60 s | 0.751 | 94.6 Hz (−0.84 st) | 0.30 / 0.40 s | 5.65 GB |
| Q1 "capital of Australia" | 1.92 s | 0.633* | 99.8 Hz (+0.08 st) | 0.27 / 0.17 s | 5.65 GB |

\*Identity is noisy on <2 s clips (short turns starve the speaker embedder);
the long takes are the meaningful ones. ASR of the final audio matched the
engine text on all four.

The demo's **text** ("a strong upgrade over the M3 models") is the 4B
Thinker's own answer, not a fact check. The voice is the part that is David.

## Listening pack

[samples/amphion-david/](../../samples/amphion-david/):
`david-demo.m4a`, `david-q2pause.m4a`, `david-q3.m4a`, `david-q1.m4a`.
Raw metrics are in [results/](results/).

## Why not the native Dots talker voice path?

The bundled Dots talker supports native voice conditioning through
`<name>_xvec.npy` / `<name>_cond.npy` (we verified our x-vector extraction by
reproducing the shipped `ryan_xvec.npy` at cosine 1.0), and the GPU server
accepts a `NAME_ref_16k.wav` directly. On this M5 Pro the Dots talker itself
was the problem: with the built-in `ryan` voice it ran at **186 ms per 160 ms
patch (RTF 2.7, TTFA 5.3 s)** at 4 ODE steps — useful offline, not real-time.
The mlx-audio + Qwen3-TTS Base path above keeps the same Thinker and 80 ms
duplex loop while adding David's voice at RTF 0.27–0.38.

## Change surface

- `amphion-david.patch` (119 lines) changes only
  `mac/amphionlive_mlx/engine.py` and `mac/amphionlive_mlx/talker.py` of
  AmphionLive commit `18e2c7c` (adds env-var reading, Base/ref_audio inputs,
  and optional ICL priming). Apache-2.0 upstream; patch is the same licence.
