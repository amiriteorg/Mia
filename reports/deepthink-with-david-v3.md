# DeepThink with David v3 — the inflection pass

December 17, 2026. v2 fixed the pacing, wording and level/space changes; the
remaining flatness was **pitch**. v3 leaves the v2 script and overlap timeline
intact and widens the actual f0 movement of the spoken lines toward each
host's real corpus range.

**Listen:** [`samples/fish-realtime/deepthink-with-david-v3.m4a`](../samples/fish-realtime/deepthink-with-david-v3.m4a) (2:55)
**A/B:** [v2](../samples/fish-realtime/deepthink-with-david-v2.m4a) · [v1](../samples/fish-realtime/deepthink-with-david.m4a)

## What changed

1. **Measured, target-driven f0 contour widening.** Each take's own pitch
   span (p10–p90 in semitones around its median) is measured with WORLD. If
   it sits more than ~13% below the target, the contour is stretched about
   the line's median up to 1.5×; spectral envelope and aperiodicity are not
   touched (formants stay put; `WORLD` sp/ap carry over). Lines already near
   or above target skip the vocoder entirely.
2. **Targets from the real hosts.** Corpus medians from
   `data/dataset/clean.jsonl`: Marques **9.62 st**, Andrew **7.45**, David
   **9.39**. Style factors scale the target: `neutral` 1.0, `bright` 1.05,
   `warm` 1.0, `soft` 0.92, `deadpan` 0.82 — dry asides stay dry. Inner
   thoughts target 6.0 st with a 1.2× cap.
3. **Question-shaped reactions for real rises.** Two host lines were
   reworded so the TTS gives them an actual pitch turn:
   "Eight? He said eight." (was "Eight. He said eight.") and
   "Six? No. Six days." (was "No. Six days.").
4. **Everything else is v2:** same 58 turns, overlaps, overlaps in reverb /
   bell tails, refs, tone, gain and dynamics. Duration 2:54.8, 568 words
   (one more than v2 after the wording tweaks), 3.25 words/s.

## Result: pitch movement

Per-turn f0 span measured on the final v2 and v3 mixes (same method, 10 ms
WORLD harvest on each turn's segment; `final-metrics.json`):

| speaker | real corpus median | v2 | v3 | v3 vs corpus |
|---|---:|---:|---:|---:|
| Marques | 9.62 st | 7.49 | **8.76** | −9% |
| Andrew | 7.45 st | 4.56 | **6.82** | −8% |
| David | 9.39 st | 6.62 | **8.55** | −9% |
| Inner (target 6.0) | — | 5.58 | 5.90 | −2% |
| **voices pooled** | — | **6.54** | **7.92** | — |

- **45 of 58 turns** got a WORLD boost (David 17, Marques 13, Andrew 12,
  Inner 3); mean boost **1.43×**, max 1.5×. 13 turns were already expressive
  enough and were left untouched.
- Paired over all 57 measurable turns: median span change **+1.38 st**, mean
  +1.29 st; 41 turns rose by >0.2 st, 5 fell by >0.2 st (short-line /
  measurement variation).
- Level/space from v2 is unchanged: blurt lines −17.7 dBFS, careful answers
  −17.4, inner monologue −22.8; final loudness −16.1 LUFS, LRA 7.1 LU
  (v2: 7.4), true peak −1.4 dBFS; 5.0 MB AAC 256k.

## The cost: identity

Speaker-embedding cosine to the host's corpus anchors, measured on v2 vs v3
final segments (same sentence/segment pipeline):

| speaker | v2 | v3 | Δ |
|---|---:|---:|---:|
| Marques | 0.626 | 0.591 | −0.035 |
| Andrew | 0.648 | 0.621 | −0.027 |
| David | 0.587 | 0.564 | −0.023 |
| **voices mean** | **0.615** | **0.587** | **−0.028** |

Most of that is the known cost of WORLD analysis/resynthesis (earlier project
notes put it around −0.03 before any pitch move); the pitch stretch itself
adds little on top. It is a real trade, not free. Knobs if it feels off by
ear: per-turn `inflect_boost: 1.0` disables, `inflect_max` lowers the cap
(e.g. 1.3), style factors are at the top of `studio/fish/build_show.py`, or
just keep v2. I would not push further than 1.5× without a human listening
check.

## QA

- Per-turn Parakeet (padded): **mean similarity 0.984**, lowest 0.727 — the
  same four benign flags as v2 ("gonna", "Alright", "Deep think", run-on
  "runaway"); no new transcription errors or garbled words after WORLD.
- Full-mix Parakeet: **0.974** similarity, 88 sentences, transcript complete.
- No runaway takes; `render_take`'s duration guard stays in place. TTS takes
  are cached per line, so the inflection pass itself is a cheap CPU follow-up.
- **No human listening pass.** The f0 and identity numbers say the pitch
  movement is real and the voice is close; only ears can say whether it now
  sounds more human rather than more theatrical. Please A/B v2 and v3.

## Reproduce

```sh
.venv/bin/python studio/fish/build_show.py \
  studio/fish/deepthink-with-david-v3.json \
  --work /tmp/deepthink-v3-work --out /tmp/deepthink-v3-raw.wav
# two-pass loudnorm measurements in reports/deepthink-with-david-v3/loudnorm-pass1.json
```

## Evidence

- `studio/fish/deepthink-with-david-v3.json` — v3 script (v2 acting + two question-shaped lines)
- `studio/fish/build_show.py` — adds `inflect_pitch` (WORLD f0 range), `inflect_scale` / `inflect_max` / `inflect_boost`
- `reports/deepthink-with-david-v3/timeline.json` — per-turn f0 boost, span before/after and timings
- `reports/deepthink-with-david-v3/final-metrics.json` — paired v2/v3 f0 spans and identity
- `reports/deepthink-with-david-v3/asr_turns.json`, `asr_final.json`, `loudness.txt`, `loudnorm-pass1.json`
- Audio: `samples/fish-realtime/deepthink-with-david-v3.m4a`
