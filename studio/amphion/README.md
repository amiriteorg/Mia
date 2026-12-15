# AmphionLive 4B with David's voice

AmphionLive-1.0-4B on the M5 Pro with a cloned David voice. **v3 listens to
the cadence, not just the timbre:** Qwen3-TTS 1.7B Base in **ICL mode**
(reference audio + transcript), synthesizing the **whole reply in one pass**
so prosody is not reset sentence by sentence, at **native tempo** — no
time-stretch. The v2 tempo-stretch experiment was dropped after listening.

Reference: [`david_ref.wav`](david_ref.wav) (9.45 s, 24 kHz, clean David clip,
f0 99.2 Hz, 4.02 words/s) + [`david_ref.txt`](david_ref.txt) (exact
transcript).

## What changed, v1 → v2 → v3

| knob | v1 | v2 | v3 |
|---|---|---|---|
| talker | Qwen3-TTS Base 0.6B 8-bit, x-vector | Base 1.7B 8-bit, x-vector | **Base 1.7B 8-bit, ICL** (ref audio + text) |
| reference | `voices/waveform3/david.wav` | same | **`studio/amphion/david_ref.wav` + transcript** |
| clause synthesis | comma + sentence splits | sentence-level | **whole reply in one clause** |
| temperature | 0.7 | 0.5 | **0.5** |
| tempo | raw | 1.35× atempo | **native, no time-stretch** |
| ICL repetition penalty | — | 1.5 | 1.5 |

Whole-reply ICL is what moved cadence: the previous sentence-by-sentence
synthesis paused and reset pitch at every sentence and read ~2.6 words/s.
With the reference clip conditioning prosody and one synthesis pass over the
whole reply, the same demo text comes out at ~3.1 words/s with fewer pauses
and a much smaller terminal pitch drop.

## Setup and run

```bash
studio/amphion/setup.sh                      # once: AmphionLive @ 18e2c7c + patch + ~11 GB models
studio/amphion/run_david.sh question.wav answer.wav --json-out report.json
```

`run_david.sh` renders with `run_wav.py`, then only normalizes loudness
(−16 LUFS / −1 dBTP) unless `TEMPO` is set. Defaults live in
`~/.cache/amphion-david/`:

| var | default |
|---|---|
| `AMPHION_DIR` | `~/.cache/amphion-david/AmphionLive` |
| `AMPHION_MODEL` | `~/.cache/amphion-david/models/amphion-4b` |
| `Q3_TTS_MODEL` | `~/.cache/amphion-david/models/qwen3-tts-base-1.7b-8bit` |
| `AMPHION_VOICE_MODE` | `icl` (or `speaker` for x-vector cloning from any clip) |
| `AMPHION_VOICE_AUDIO` / `AMPHION_VOICE_TEXT` | `studio/amphion/david_ref.wav` / `.txt` |
| `AMPHION_TTS_WHOLE_REPLY` | `1` (whole reply; `hybrid` = first sentence then rest; `0` = sentence streaming) |
| `AMPHION_TTS_TEMPERATURE` | `0.5` |
| `AMPHION_TTS_SEED` | unset (random); set an int to reproduce a take |
| `TEMPO` | `1.0` (no stretch) |
| `PY` | this repo's `.venv/bin/python` |

The same env vars work for the live/server entry points (`live.py`,
`amphionlive_mlx.server`); the patch hooks the shared MLX engine. Whole-reply
synthesis trades first-audio latency for cadence: the talker waits for the
Thinker to finish the reply text (~0.9–1.3 s TTFA on the test clips, versus
0.2–0.4 s with sentence streaming). `AMPHION_TTS_WHOLE_REPLY=hybrid` starts
on the first sentence and synthesizes the rest as one clause (0.89 s TTFA,
3.25 words/s on the demo, slightly less David-like dwell/fall).

```bash
export AMPHION_VOICE_MODE=icl
PYTHONPATH=$AMPHION_DIR/mac .venv/bin/python $AMPHION_DIR/mac/live.py \
  --model-dir $AMPHION_MODEL --talker-backend mlx-audio \
  --mlx-audio-model $Q3_TTS_MODEL --voice david
```

Live microphone testing was not possible on the Mac mini (no mic); the offline
80 ms frame-locked runner is the evidence here.

## Measured (v3 defaults, native tempo, after loudnorm)

Corpus reference for David: **3.80 words/s** (p25 3.33 / p75 4.28), 99.0 Hz,
range 7.7 st, move 0.159 st, fall +2.3 st, dwell 29.5 %. Samples are seeded
takes chosen from 4–6 candidates and are reproducible with the listed seed.

| take | seed | dur | words/s | identity | f0 vs 99.3 | range | move | fall | dwell | TTFA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| demo "M5 MacBook Pro?" | 11 | 11.52 s | **3.08** | **0.822** | +0.16 st | 5.9 st | 0.183 | +4.8 | 34.5 % | 1.32 s |
| Q2 reef (1.2 s pause) | 12 | 9.92 s | **3.14** | **0.821** | −1.82 st | 6.7 st | 0.141 | 0.0 | 32.4 % | 1.34 s |
| Q3 17×24 | 12 | 2.96 s | 2.18 | 0.776 | +0.67 st | 7.4 st | 0.138 | +7.4 | 26.5 % | 0.50 s |
| Q1 capital | 11 | 2.24 s | 2.85 | 0.719 | −1.03 st | 11.9 st | 0.178 | +8.7 | 19.9 % | 0.52 s |

All four ASR transcripts matched the engine text. Peak memory is 7.8 GB (ICL
+ 1.7B); clean-idle talker runs were 48–53 ms per 160 ms patch (RTF
0.30–0.35). The recorded sample batch ran while Spotlight indexing, so its
per-patch times were 69–101 ms and TTFA 1.0–1.6 s in some takes.

**Honest limits:** whole-reply ICL is naturally faster than x-vector mode
(3.0–3.3 vs 2.5–2.7 words/s) but still a little under David's 3.80 median;
short answers remain slower (Q3 2.18 w/s). Pitch range on the demo (5.9 st) is
narrower than David's 7.7; other seeds can give 7.6 st range with 0.79
identity (seed 13) if you prefer that trade. Q2 takes cluster about 1–2 st
below David's median. Sampling is variable run-to-run; `AMPHION_TTS_SEED`
makes it reproducible.

## Listening pack

[samples/amphion-david/](../../samples/amphion-david/):
`david-demo.m4a`, `david-q2pause.m4a`, `david-q3.m4a`, `david-q1.m4a`.
Raw metrics and per-take JSON: [results/](results/) (`metrics.json`).

## Why not the native Dots talker voice path?

The bundled Dots talker supports native voice conditioning through
`<name>_xvec.npy` / `<name>_cond.npy` (we verified our x-vector extraction by
reproducing the shipped `ryan_xvec.npy` at cosine 1.0), and the GPU server
accepts a `NAME_ref_16k.wav` directly. On this M5 Pro the Dots talker itself
was the problem: with the built-in `ryan` voice it ran at **186 ms per 160 ms
patch (RTF 2.7, TTFA 5.3 s)** at 4 ODE steps — useful offline, not real-time.
The mlx-audio + Qwen3-TTS Base path keeps the same Thinker and 80 ms duplex
loop.

## Change surface

`amphion-david.patch` changes only `mac/amphionlive_mlx/engine.py` and
`mac/amphionlive_mlx/talker.py` of AmphionLive commit `18e2c7c`
(Apache-2.0 upstream; patch under the same licence). It adds:
reference-clip clone inputs (`speaker` / `icl`), sampling/temperature env
vars, clause-mode (`1` / `hybrid` / `0`), ICL repetition penalty, and optional
`AMPHION_TTS_SEED`.

## Rendered dialogue: "Your smart home is dumber than a light switch"

An actual human conversation for the voices: three hosts arguing about smart
homes, with interruptions, sentence fragments, same-speaker runs, callbacks
(porch light, sock, Christmas tree) and a button. Script:
[`studio/episodes/smart-home-is-dumb.json`](../episodes/smart-home-is-dumb.json)
(707 words, 69 turns, `scriptcheck.py` 10/10: CV 0.92, 30 % short turns, 18
questions, 4 runs).

```bash
.venv/bin/python studio/amphion/render_dialogue.py \
  studio/episodes/smart-home-is-dumb.json \
  --out /tmp/smart-home.wav --work /tmp/smart-home-work
```

It synthesizes each turn with Qwen3-TTS 1.7B Base ICL using
[voices.json](voices.json): David (`david_ref.wav/.txt`), Marques
(`marques_ref.wav/.txt`, corpus clip `marques_0422`), Andrew
(`andrew_ref.wav/.txt`, corpus clip `andrew_2161`), trims and lays turns on a
conversational timeline (60 ms same-speaker / 120 ms cross-speaker), then
loudness-normalizes.

Result: **181.5 s, 706 words, 3.89 words/s** (David's solo corpus median is
3.80). Per host (duration-weighted identity / register vs corpus median):

| host | lines | words/s | identity | f0 | register |
|---|---:|---:|---:|---:|---:|
| Marques | 21 | 4.24 | 0.731 | 100.6 Hz | −1.44 st |
| Andrew | 25 | 4.11 | 0.796 | 119.1 Hz | −0.30 st |
| David | 23 | 3.94 | 0.768 | 97.8 Hz | −0.26 st |

Sample: [samples/amphion-dialogue/smart-home-is-dumb.m4a](../../samples/amphion-dialogue/smart-home-is-dumb.m4a)
(3:02, 192 k AAC). Metrics: [results/smart-home-dialogue.json](results/smart-home-dialogue.json).
