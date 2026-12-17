# DeepThink with David v4 — the casting pass

December 17, 2026. v3 proved the pitch movement was audible, but WORLD
resynthesis cost voice quality. v4 gets the inflection **at generation time**
instead: audition several straight Qwen3-TTS takes per line, then cast the
most expressive clean one. No vocoder touches a selected voice.

**Listen:** [`samples/fish-realtime/deepthink-with-david-v4.m4a`](../samples/fish-realtime/deepthink-with-david-v4.m4a) (2:52)
**A/B:** [v2 (no pitch boost)](../samples/fish-realtime/deepthink-with-david-v2.m4a) · [v3 (WORLD stretch)](../samples/fish-realtime/deepthink-with-david-v3.m4a)

## Why this should be the cake-and-eat-it version

There is no pitch flattening to fix in the waveform: every selected take is
plain Qwen3-TTS output with the host's voice, untouched by a vocoder. The
inflection was already inside the model's sampling distribution when given the
right reference/seed; we just generate several options and pick one that is
both wide and clean. Speaker-identity measurements on the final mix are
actually **higher than v2**, while pitch movement is **as wide as v3**.

## Method: `studio/fish/cast_takes.py`

- **Candidate pool:** 232 takes for 58 turns. Spoken turns: 2 safe host
  references × 2 seeds (original seed + one fresh). Inner thoughts: Andrew
  amphion × 4 seeds. References: Marques `[amphion, refa]`, Andrew
  `[amphion, refb]` (no runaway-prone `refa`), David `[refb, amphion]`,
  Inner `[amphion]`.
- **Scoring per candidate:**
  - ASR match (Parakeet, padded, contractions/"DeepThink"/"alright" normalized);
    anything below 0.86 is rejected. No selected take needed fallback.
  - Natural f0 span (p10–p90 st, WORLD **harvest analysis only** — never
    synthesis).
  - Speaker-embedding cosine to host corpus anchors (ECAPA; weight reduced on
    clips under 0.8 s where embeddings are noisy).
  - Width target = host corpus span × style factor (`neutral` 1.0, `bright`
    1.05, `warm` 1.0, `soft` 0.92, `deadpan` 0.82); Inner target 6.0 st.
    Full credit up to 1.15× target; partial credit below; over-wide takes
    (>1.30× target) are penalized so a wild 24 st take cannot win.
- **Outcome:** 58/58 selected takes are ASR-clean (min cast ASR 0.962, mean
  0.999; 232/232 candidate evaluations logged in `casting.json`). Cast picks:
  Marques `refa` 16 / `amphion` 1; David `refb` 15 / `amphion` 8; Andrew
  `amphion` 7 / `refb` 7; Inner `amphion` 4. No selected raw take exceeded
  16.5 st; four Marques `refa` lines are 13–16 st (emphatic host beats), the
  rest stay near target.
- `build_show.py` detects `<work>/cast/selection.json`, uses the selected WAVs
  as the raw takes, and with `"world_inflect": false` skips WORLD entirely.
  Tone, dynamics expansion, gain, inner FX, overlaps and SFX are unchanged
  from v2/v3.

## Results on the final mixes

Same measurement for all three files: per-turn segments from each final m4a,
10 ms WORLD harvest, p10–p90 semitone span around each line's median.

| | real corpus | v2 | v3 (WORLD) | **v4 (cast)** |
|---|---:|---:|---:|---:|
| Marques f0 span | 9.62 st | 7.49 | 8.76 | **10.84** |
| Andrew f0 span | 7.45 st | 4.56 | 6.82 | **6.51** |
| David f0 span | 9.39 st | 6.62 | 8.55 | **9.22** |
| Inner f0 span | 6.0 target | 5.58 | 5.90 | 6.19 |
| **voices pooled** | — | 6.54 | 7.92 | **8.10** |

| identity (ECAPA cosine to corpus anchor) | v2 | v3 (WORLD) | **v4 (cast)** |
|---|---:|---:|---:|
| Marques | 0.626 | 0.591 | **0.632** |
| Andrew | 0.648 | 0.621 | **0.663** |
| David | 0.587 | 0.564 | **0.586** |
| **voices mean** | 0.615 | 0.587 | **0.620** |

Other final numbers: 2:52.2, 568 words, 3.30 words/s, 48 kHz stereo AAC 256k,
4.9 MB, **−16.2 LUFS**, LRA 7.5 LU, **−1.4 dBFS** true peak. Levels: fast
answers −17.3 dBFS, careful answers −16.9, inner voice −23.0. Pacing is the
v2/v3 overlap timeline (4 negative-gap overlaps, 3 reactions riding ding
tails, 26 of 57 gaps ≤0.10 s) with 58 turns and the v3 question-shaped lines
("Eight? He said eight." / "Six? No. Six days.").

## QA

- Per-turn Parakeet: **mean similarity 0.988** (v2 0.984, v3 0.984); three
  flags all benign ("Alright", "Deep think", and a minor ASR paraphrase on
  the inner line).
- Full-mix Parakeet: complete transcript, 86 sentences; raw token score 0.958
  vs 0.973/0.974 for v2/v3 because this mix's ASR writes numbers as digits
  ("25" vs "twenty-five") and joins a few fast exchanges
  ("I'm thinking we need answer classic snail problem…"); there are no
  missing lines. The only word-level disagreement is "narrator" heard once as
  "narrative" in the closing echo — same as earlier ASR behavior.
- Loudness/peak verified with ffmpeg `ebur128`; full outputs in
  `reports/deepthink-with-david-v4/`.

## What to listen for / caveats

- I still cannot judge naturalness by ear. The measurements say pitch range
  is back to v3 levels and the voice-preservation cost is gone, but "more
  human" vs "more theatrical" is an ear call. A/B v4 against v2 for voice
  quality and against v3 for whether the wider line reads feel natural.
- If one cast line feels off, `casting.json` lists every candidate for that
  turn with span, identity, ASR and the chosen score; bumping
  `audition.seeds`, editing the refs list, or rerunning
  `cast_takes.py --force` re-casts quickly from cached/extra candidates. No
  VOCODER knob is involved.
- Casting measures f0 width, not every kind of inflection (emphasis,
  micro-pauses, voice onset); the ASR/identity filters only protect
  intelligibility and speaker match. Ear review is the remaining gate.

## Reproduce

```sh
.venv/bin/python studio/fish/cast_takes.py \
  studio/fish/deepthink-with-david-v4.json --work /tmp/deepthink-v4-work
.venv/bin/python studio/fish/build_show.py \
  studio/fish/deepthink-with-david-v4.json --work /tmp/deepthink-v4-work \
  --out /tmp/deepthink-v4-raw.wav
# two-pass loudnorm; pass-1 values in reports/deepthink-with-david-v4/loudnorm-pass1.json
```

## Evidence

- `studio/fish/cast_takes.py` — candidate generation, ASR/span/identity scoring, casting
- `studio/fish/build_show.py` — cast-aware raw loading + `world_inflect` switch, v2/v3 acting/mix
- `studio/fish/deepthink-with-david-v4.json` — script, cast config (`audition`), `world_inflect: false`
- `reports/deepthink-with-david-v4/casting.json` — all 232 candidates and selected takes with metrics
- `reports/deepthink-with-david-v4/timeline.json`, `final-metrics.json`, `asr_turns.json`, `asr_final.json`, `loudness.txt`, `loudnorm-pass1.json`, `cast.log`, `build.log`
- Audio: `samples/fish-realtime/deepthink-with-david-v4.m4a`
