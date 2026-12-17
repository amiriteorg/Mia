# DeepThink with David

A "think aloud" mini-show made with Fish Realtime1-Mini-Thinker and the
Waveform voice clones. David answers three trick questions twice — fast
(instinct, no thinking) and careful (real `<think>` trace, narrated by Andrew
through an "inside David's head" effect) — then gives the answer.

- **Sleep story — "The Night Ferry":** `samples/fish-realtime/the-night-ferry-sleep-story.m4a`
  — 8:02, David solo reading a slow story; calibrated against the real hosts'
  calm-quartile speech (slow + narrow casting), 6% gentler cadence, real
  room-tone + soft night-water bed. Script: `the-night-ferry.json`; bed:
  `add_night_bed.py`. Report: `reports/the-night-ferry.md`.
- **Normal dialogue — "The Boring Stuff":** `samples/fish-realtime/the-boring-stuff-normal-dialogue.m4a`
  — 2:25, plain three-host conversation (no game show, no SFX/music, no inner
  voice), cast with the full-precision Qwen3-TTS bf16 checkpoint. Script:
  `the-boring-stuff.json`. Report: `reports/the-boring-stuff.md`.
- **v4, the casting pass — cake and eat it:** `samples/fish-realtime/deepthink-with-david-v4.m4a`
  — 2:52, v2 acting/timeline + v3 wording, but inflection comes from
  auditioning straight TTS takes across host references and seeds (ASR,
  natural f0 span, ECAPA identity) instead of processing the voice. No WORLD
  vocoder on any selected take. Script: `deepthink-with-david-v4.json`;
  casting: `cast_takes.py`. Report: `reports/deepthink-with-david-v4.md`.
- **v3, the inflection pass:** `samples/fish-realtime/deepthink-with-david-v3.m4a`
  — 2:55, v2 dialogue/timeline plus per-line pitch-contour widening toward
  each host's corpus f0 span. Script: `deepthink-with-david-v3.json`.
  Report: `reports/deepthink-with-david-v3.md`. (WORLD cost voice identity;
  kept for comparison, superseded by v4.)
- **v2, the acting pass:** `samples/fish-realtime/deepthink-with-david-v2.m4a`
  — 2:55, looser dialogue, overlaps/interruptions, alternate references,
  per-line tone/level/dynamics. Script: `deepthink-with-david-v2.json`.
  Report: `reports/deepthink-with-david-v2.md`.
- **v1, original:** `samples/fish-realtime/deepthink-with-david.m4a` — 3:23,
  same real Fish takes, flatter assembly. Script: `deepthink-with-david.json`.
  Report: `reports/deepthink-with-david.md`.

Raw evidence for all four lives in `reports/deepthink-with-david*/`.

## Cast and references

All speech is Qwen3-TTS 1.7B Base 8-bit in ICL mode, loaded once per process.
`Inner` uses Andrew's amphion reference plus a low-passed, short-room reverb.

A turn can pick its reference with `"ref"`:

| ref | files | v2 use |
|---|---|---|
| `amphion` (default) | `studio/amphion/<voice>_ref.wav` + `.txt` | default; Andrew questions/closing; David fast gear; `Inner` |
| `refa` | `data/refs/<voice>/refa.wav` + `.txt` | Marques punchy host lines (faster, brighter) |
| `refb` | `data/refs/<voice>/refb.wav` + `.txt` | Andrew quick deadpan asides (faster); David warm answers (wider pitch span) |

Reference audition on one test line per host (`reports/deepthink-with-david-v2/refs-audition.json`):
Marques refa 4.35 words/s vs amphion 3.45; Andrew refb 3.44 vs amphion 3.12;
David refb/refa had ~6.3–6.6 st f0 spans vs amphion 3.9, and ran ~4.4 words/s.
In the finished v2 mix the refs show up as real pace differences: Marques refa
3.61 w/s vs amphion 3.31; Andrew refb 4.13 vs amphion 3.34; David amphion 3.91
vs refb 3.56.

**Reference gotcha:** Andrew's `refa` (a 24 s clip with disfluencies) sent ICL
sampling into multi-minute loops on several seeds, and some takes began with
spurious words. v2 does not use it. `render_take` now aborts a take that runs
past `words * 1.2 + 6` seconds with an error telling you to change the seed or
use a shorter reference. Qwen3 also occasionally invents a small onset syllable
("One seventeen sheep", "If think about it"); v2 works around these by wording
("A farmer has seventeen sheep…", "Just think about it.") or seed choice.
Always spot-check new takes with an ASR pass.

## How the Fish takes were made

Fish Realtime1-Mini-Thinker (`deeflect/fish-realtime-mlx@999b7a4` +
`deeflect/realtime1-mini-thinker-mlx-direct25bit@592c2e12`) listened to 16 kHz
mono `say -v Samantha` recordings of each question. Each question was run at
`--temp 0.6` twice: `--max-tokens 160` without `--think` (fast) and
`--max-tokens 512 --think` (careful). Raw logs: `reports/deepthink-with-david/fish-takes/`.

| question | fast answer | careful answer |
|---|---|---|
| A farmer has 17 sheep; all but nine run away | "Eight sheep are left." ❌ | "Nine sheep are left." ✅ |
| Snail climbs 3 m/day, slips 2 m/night, 10 m wall | "It takes 6 days…" ❌ | "It takes **8 days**…" ✅ |
| How many times can you subtract 5 from 25? | "…exactly five times… the answer is five." ❌ | "Once — because after that, you're subtracting from 20, not from 25." ✅ |

Blurt/final-answer text is the model output normalized for speech (digits to
words, markdown removed; snail blurt is clean take 1). Inner-voice lines are
trimmed excerpts of the real `<think>` blocks; verbatim text is in
`source_runs` in each JSON.

## Script format

`build_show.py` reads a JSON object with `turns` (and optional top-level
`timeline: "overlap"`, `outro_gap`). Per-turn fields:

| field | meaning |
|---|---|
| `speaker` | `Marques`, `Andrew`, `David`, `Inner` |
| `text` | spoken text |
| `ref` | `amphion` (default), `refa`, `refb` |
| `seed` | sampling seed (default `--seed + index*7`) |
| `tone` | `neutral`, `bright`, `warm`, `deadpan`, `soft` — subtle EQ shelves/color |
| `gain_db` | per-line level offset (v2: blurt +1.0 dB, careful answers +0.4, inner −4.5) |
| `dyn` | short-term dynamics expander, 1.0 off (default 1.12 voices, 1.0 inner; blurt uses 1.16) |
| `sfx_after` / `sfx_delay` | `buzzer` or `ding`, starting `sfx_delay` s after line end |
| `gap_before` | overlap mode: seconds from previous event (line end, or SFX end) to this line; negative overlaps the previous tail |
| `pause_after` | legacy sequential mode only |
| `inflect_scale` | multiplies the speaker's corpus f0-span target (default 1.0) |
| `inflect_max` | cap on automatic WORLD f0-contour boost (default 1.5) |
| `inflect_boost` | force a fixed contour boost (1.0 disables) |

## Inflection pass (v3)

`build_show.py` measures each line's own f0 span (p10–p90 semitones around
its median) with WORLD. If the span is more than ~13% below the target for
that speaker/style, it stretches the f0 contour by up to `inflect_max` about
the line's median; spectral envelope and aperiodicity are left alone, so
formants stay put. The target comes from the host's real corpus spans in
`data/dataset/clean.jsonl` — Marques **9.62 st**, Andrew **7.45**, David
**9.39** — multiplied by a style factor (`neutral` 1.0, `bright` 1.05, `warm`
1.0, `soft` 0.92, `deadpan` 0.82). Inner thoughts target 6.0 st with a 1.2×
cap. Already-expressive lines skip the vocoder entirely.

v3 boosted **45 of 58 turns** (David 17, Marques 13, Andrew 12, Inner 3),
mean boost 1.43×, max 1.5×; 13 untouched. Results on the final mix:

| | corpus | v2 | v3 |
|---|---:|---:|---:|
| Marques f0 span (median) | 9.62 st | 7.49 | **8.76** |
| Andrew f0 span | 7.45 st | 4.56 | **6.82** |
| David f0 span | 9.39 st | 6.62 | **8.55** |
| Inner f0 span | (6.0 target) | 5.58 | 5.90 |
| voices pooled | — | 6.54 | **7.92** |

Cost: speaker-embedding cosine to corpus anchors fell by ~0.03 (Marques
0.626→0.591, Andrew 0.648→0.621, David 0.587→0.564; pooled 0.615→0.587),
mostly the WORLD resynthesis cost rather than the stretch itself. If that
trade feels wrong by ear, set `inflect_max` to 1.25, or `inflect_boost: 1.0`
on a turn, or re-render v2 JSON unchanged.

`build_show.py` applies, in order: raw trim → dynamics expansion → tone color →
WORLD inflection (if needed) → 5 ms/16 ms fades → gain (`Inner` instead gets
inflection → filter+stereo reverb FX) → mix.

## Casting natural inflection (v4)

WORLD bought f0 span by resynthesising the voice, which cost quality. v4 gets
inflection at **generation time** instead — no vocoder, waveforms untouched:

```sh
.venv/bin/python studio/fish/cast_takes.py \
  studio/fish/deepthink-with-david-v4.json --work /tmp/deepthink-v4-work
.venv/bin/python studio/fish/build_show.py \
  studio/fish/deepthink-with-david-v4.json --work /tmp/deepthink-v4-work \
  --out /tmp/deepthink-v4-raw.wav
```

`cast_takes.py` generates candidate takes for every turn across the host's
safe references and seeds (default 2 refs × 2 seeds; Inner 1 ref × 4 seeds —
232 candidates for v4), then evaluates each with:

- **ASR match** (Parakeet, padded; contractions/"DeepThink"/"alright" normalised;
  anything below 0.86 is rejected, with extra seeds if nothing passes);
- **natural f0 span** (p10–p90 st from a WORLD *analysis*-only harvest; no
  synthesis);
- **ECAPA speaker cosine** to corpus anchors (for clips ≥ 0.8 s; downweighted
  on short lines where embeddings are noisy);
- **duration / pace** sanity (runaway guard rejects loops; a gentle prior
  toward the host's corpus words/second on longer lines keeps casting from
  always picking the fastest take). `audition` can override `span_scale`,
  `wps_scale` and `pace_weight` — e.g. `0.68 / 0.78 / 0.38` for the calm sleep
  targets from the real corpus.

Takes are scored toward the same host/style targets as v3: width up to 1.15×
target earns full credit, flat takes get partial credit, over-wide takes
(> 1.30× target) are penalised. The best take per turn goes to
`<work>/cast/selected/` with full candidate metrics in
`<work>/cast/selection.json`. `build_show.py --work` picks that up
automatically and skips TTS; the JSON sets `"world_inflect": false` so no WORLD
is applied. It also works for any script using the same turn format.

v4 results on the final mix (same measurements as v2/v3):

| | real corpus | v2 | v3 (WORLD) | **v4 (cast)** |
|---|---:|---:|---:|---:|
| Marques f0 span | 9.62 st | 7.49 | 8.76 | **10.84** |
| Andrew f0 span | 7.45 st | 4.56 | 6.82 | **6.51** |
| David f0 span | 9.39 st | 6.62 | 8.55 | **9.22** |
| Inner f0 span | 6.0 target | 5.58 | 5.90 | 6.19 |
| voices pooled | — | 6.54 | 7.92 | **8.10** |
| identity (Marques/Andrew/David) | — | .626/.648/.587 | .591/.621/.564 | **.632/.663/.586** |
| voices identity mean | — | 0.615 | 0.587 | **0.620** |

So v4 matches v3's inflection (slightly wider overall) while identity is
**above v2** — because every selected waveform is plain Qwen3-TTS output. Cast
picks: Marques refa 16 / amphion 1, David refb 15 / amphion 8, Andrew amphion
7 / refb 7, Inner amphion 4; 58/58 selected takes were ASR-clean, and no
selected line exceeded 16.5 st. Trade-off: per-turn f0 span is linear with
4 candidates; more seeds/refs or relaxed `min_asr` changes the pool. See
`reports/deepthink-with-david-v4.md` for numbers and caveats.

## Normal dialogue — "The Boring Stuff" (2:25)

A plain 57-turn conversation about the boring AI features that actually stick:
no game-show frame, no SFX, no music, no `Inner` voice. Script:
`studio/fish/the-boring-stuff.json`.

```sh
.venv/bin/python studio/fish/cast_takes.py studio/fish/the-boring-stuff.json \
  --work /tmp/boring-work --model /path/to/Qwen3-TTS-12Hz-1.7B-Base-bf16
.venv/bin/python studio/fish/build_show.py studio/fish/the-boring-stuff.json \
  --work /tmp/boring-work --out /tmp/boring-raw.wav --no-music
```

`cast_takes.py --model` accepts any MLX Qwen3-TTS Base directory; for this
dialogue it was the full-precision bf16 checkpoint
(`mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16`, 4.54 GB). A controlled 6-line
A/B against 8-bit showed **no clear precision win** (median identity +0.004,
mean −0.014 driven by one bad take, f0 unchanged, ASR equal) — take variance
is bigger than 8-bit vs bf16. The quality gain here came from casting, a fresh
conversation and clean refs. 228 candidates, 57/57 selected ASR-clean; cast
refs Marques refa 16/amphion 4, Andrew amphion 15/refb 1, David refb 13/amphion 8.

Final-mix numbers vs v4: f0 spans Marques **10.37** / Andrew **6.31** /
David **11.03** st (pooled **9.92** vs 8.10); identity **0.706 / 0.662 / 0.686**
(mean **0.686** vs v4 0.620); 4.10 words/s overall, median turn gap 0.08 s
(36/56 ≤ 0.10 s), −16.0 LUFS, LRA 4.1, −1.5 dBFS peak, 4.3 MB AAC 256k. See
`reports/the-boring-stuff.md`.
In overlap mode, a turn after a ding can start at `gap_before: -0.22`, riding
the decaying bell; `gap_before: -0.22` after an Inner line starts the reply in
the reverb tail, after the dry words have finished.

## Sleep story — "The Night Ferry" (8:02)

A single-narrator story for falling asleep, calibrated against the real
show's calm quartile (3.09 words/s, 6.46 st f0 span, ~21% internal silence):

```sh
.venv/bin/python studio/fish/cast_takes.py studio/fish/the-night-ferry.json --work /tmp/night-work
.venv/bin/python studio/fish/build_show.py studio/fish/the-night-ferry.json \
  --work /tmp/night-work --out /tmp/night-raw.wav --no-music
ffmpeg -y -i /tmp/night-raw.wav -af atempo=0.94 -c:a pcm_f32le /tmp/night-voice.wav
.venv/bin/python studio/fish/add_night_bed.py --voice /tmp/night-voice.wav --out /tmp/night-mix.wav
```

`add_night_bed.py` loops the hosts' real 45 s room tone from
`data/atmos/roomtone.wav` (equal-power crossfades, −44 dBFS RMS) and adds a
slow low-passed night-water swell (−41 dBFS RMS), fades in 3 s / out 6 s with
a 5 s tail. No processing touches the voice beyond the global 6% tempo easing.
See `reports/the-night-ferry.md` for the real-corpus study, numbers and the
honest limits (real speech has fillers/breaths in ~20% of turns; TTS does not).

## Render

```sh
# v4: cast natural takes, then build the raw mix (no WORLD on voices)
.venv/bin/python studio/fish/cast_takes.py \
  studio/fish/deepthink-with-david-v4.json --work /tmp/deepthink-v4-work
.venv/bin/python studio/fish/build_show.py \
  studio/fish/deepthink-with-david-v4.json --work /tmp/deepthink-v4-work \
  --out /tmp/deepthink-v4-raw.wav
```

Candidates are cached in `--work/cast/candidates` keyed by turn/ref/seed/text;
TTS takes in `--work/raw` keyed by voice + ref + seed + text, so acting, mix or
single-line changes don't re-render everything. `--work/timeline.json` records
every clip/SFX start/end, ref, tone, gain, seed, cast score and f0 info.
Master to 48 kHz AAC with two-pass `loudnorm`:

```sh
ffmpeg -y -i /tmp/deepthink-v4-raw.wav \
  -af "loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=-19.26:measured_TP=0.26:measured_LRA=10.30:measured_thresh=-29.82:offset=0.97:linear=true,aresample=48000" \
  -ar 48000 -c:a aac -b:a 256k -movflags +faststart out.m4a
```

(Measured values come from the first-pass `loudnorm` run and are saved in
`reports/deepthink-with-david-v4/loudnorm-pass1.json`; raw true peak is
slightly over 0 dBFS before limiting because of float overlap sums, loudnorm
brings it to −1.4 dBFS. v3 values: `-19.89 / -0.26 / 9.30 / -30.26 / 0.67`;
v2: `-19.75 / -0.23 / 9.60 / -30.13 / 0.61`.) For v3, `build_show.py` alone
renders the WORLD-inflected version without a casting pass.

## Production notes

- Questions were fed to Fish as `say` recordings, not clone-voiced audio:
  clone-voiced input changed the fast answers (it got sheep and snail right).
  Logs: `reports/deepthink-with-david/clone-voice-check/`.
- A few v1/v2 takes started with a click or low-level pre-noise. `trim_audio`
  starts at sustained strong speech and steps back only over contiguous
  low-gate frames, so soft initial consonants survive and stray sounds drop.
- QA is Parakeet transcription, loudness/peak and timing checks; no human
  listening pass has been done. Trust your ears first.
