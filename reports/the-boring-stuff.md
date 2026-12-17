# The Boring Stuff — a normal human dialogue

December 17, 2026. A plain three-host conversation: no game-show frame, no
buzzer, no inner-voice filter, no music. Just Marques, Andrew and David
talking about the boring AI features that actually stick. Rendered with the
v4 straight-TTS casting engine and a full-precision Qwen3-TTS checkpoint.

**Listen:** [`samples/fish-realtime/the-boring-stuff-normal-dialogue.m4a`](../samples/fish-realtime/the-boring-stuff-normal-dialogue.m4a) (2:25)

## What it is

57 turns, 593 words, 2:24.6, 48 kHz stereo AAC 256k, 4.3 MB. One
uninterrupted conversation:

- David's story about standing in the kitchen holding a spoon, having
  forgotten why.
- Andrew's "organize your life" assistant that booked a dentist appointment
  at 8 p.m. on a Saturday.
- Summarizing long threads, blank subject lines, saying "thank you" to the
  machine, speed, a recipe that forgot the garlic.
- Button: "Boring, fast, and polite. That's the whole review."

No SFX, no music beds, no `Inner` voice; every turn is dry dialogue in the
host's own register with subtle tone/EQ and level acting. Script:
`studio/fish/the-boring-stuff.json`.

## Quality pass

### 1. Full-precision Qwen3-TTS — tested, not assumed

Downloaded and evaluated `mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16`
(4.54 GB) against the 8-bit checkpoint on six identical lines, refs and seeds
(`reports/the-boring-stuff/bf16-compare.json`):

| line | identity Δ (bf16 − 8bit) | f0 span Δ | ASR |
|---|---:|---:|---|
| David, "Relatable." | −0.017 | −0.87 st | same 1.00 |
| Marques, "See, that's the part people miss…" | +0.005 | +1.12 st | same 1.00 |
| Andrew, "Yeah, no, I do. I use it to summarize…" | −0.142 | −3.15 st | same 1.00 |
| David, "What? It's nice to talk sometimes…" | +0.003 | −0.20 st | same 0.75* |
| David, "The best part of mine is that it just lives…" | +0.024 | +0.19 st | same 1.00 |
| Marques, "So what's the takeaway?…" | +0.043 | +0.32 st | same 1.00 |

*ASR 0.75 for both models is the quotes/normalisation in the test harness,
not a model difference.

Median identity Δ **+0.004**, mean −0.014 (one bad take drove the mean); f0
basically unchanged (median −0.04 st). **bf16 is not a magic quality jump** —
take variance is larger than the precision difference. It was used for this
dialogue because it is full precision and fits easily; the 8-bit model remains
fine for v4. The real quality lever was casting.

### 2. Casting on the normal dialogue (`cast_takes.py`, bf16)

228 straight-TTS candidates: 57 turns × 2 refs × 2 seeds (Marques
`[amphion, refa]`, Andrew `[amphion, refb]`, David `[refb, amphion]`). Casting
now also applies a **gentle pace prior** toward each host's corpus speaking
rate (Marques 4.08, Andrew 3.87, David 3.80 words/s) on longer lines, in
addition to ASR, natural f0 span and ECAPA identity. Selected 57/57 ASR-clean
(min 0.932, mean 0.997). Cast refs: Marques refa 16 / amphion 4; Andrew
amphion 15 / refb 1; David refb 13 / amphion 8. Selected raw medians: f0 span
Marques 10.40 st, Andrew 6.54, David 11.34; identity .703 / .692 / .701.

### 3. Results on the final mix vs v4 and real corpus

Same measurement as v2/v3/v4 (per-turn final-mix segments, 10 ms WORLD
harvest, p10–p90 span; ECAPA cosine to corpus anchors):

| | real corpus | v4 (game show) | **The Boring Stuff** |
|---|---:|---:|---:|
| Marques f0 span | 9.62 st | 10.84 | **10.37** |
| Andrew f0 span | 7.45 st | 6.51 | **6.31** |
| David f0 span | 9.39 st | 9.22 | **11.03** |
| voices pooled f0 span | — | 8.10 | **9.92** |
| Marques identity | — | 0.632 | **0.706** |
| Andrew identity | — | 0.663 | **0.662** |
| David identity | — | 0.586 | **0.686** |
| **identity mean** | — | 0.620 | **0.686** |

Different script, speaker mix, casting run and model — so this is not a pure
bf16-vs-8bit A/B; the controlled test above is. It does show the normal
dialogue is at least as inflected and clearly stronger on voice identity than
v4/v2/v3, with no vocoder involved.

Pacing/levels: 4.10 words/s overall (4.26–4.36 per host; corpus medians
4.08 / 3.87 / 3.80, inside each host's interquartile range); median turn gap
0.08 s, 36 of 56 gaps ≤ 0.10 s, longest 0.30 s — conversational, a little
brisker than v2/v3/v4. Speaker RMS −18.6 (Marques), −18.9 (Andrew), −18.0
(David, log scale), balanced within 0.9 dB. Final loudness **−16.0 LUFS**,
LRA 4.1 LU, true peak **−1.5 dBFS**.

## QA

- Per-turn padded Parakeet: **mean 0.982**, 4 flags all benign — omitted
  quote marks on three lines and "It put" heard as "uh put" on Andrew's
  dentist line (if it is a filler, it reads naturally). No dropped or garbled
  content.
- Full-mix Parakeet: 86 sentences, **0.980** similarity after number
  normalisation; transcript complete from "Okay, genuine question" to "where
  to put it." No skipped exchanges or overlap collisions (there are no
  negative-gap overlaps in this one; the snappiness comes from 0.04–0.12 s
  turn gaps).
- **No human listening pass.** The script and metrics are clean, but this is
  the first piece with no sound design to hide behind: if any line's read
  feels off, `casting.json` has the three alternatives for that turn with
  spans, identity, ASR and pace, and recasting takes under a minute from the
  cached candidates.

## Reproduce

```sh
# full-precision cast (7m42s generation for 57 turns on this machine)
.venv/bin/python studio/fish/cast_takes.py \
  studio/fish/the-boring-stuff.json --work /tmp/boring-work \
  --model /path/to/Qwen3-TTS-12Hz-1.7B-Base-bf16
.venv/bin/python studio/fish/build_show.py \
  studio/fish/the-boring-stuff.json --work /tmp/boring-work \
  --out /tmp/boring-raw.wav --no-music
# two-pass loudnorm; pass-1 values in reports/the-boring-stuff/loudnorm-pass1.json
```

`--no-music` keeps the opening and closing clean; the JSON has
`"world_inflect": false` and no SFX turns.

## Evidence

- `studio/fish/the-boring-stuff.json` — dialogue script, cast config, tone/gain/gaps
- `studio/fish/cast_takes.py` — pace-aware casting (ASR + f0 span + identity + words/s)
- `reports/the-boring-stuff/casting.json` — all 228 candidates and selected takes with metrics
- `reports/the-boring-stuff/bf16-compare.json` — controlled 6-line bf16 vs 8-bit check
- `reports/the-boring-stuff/timeline.json`, `final-metrics.json`, `asr_turns.json`, `asr_final.json`, `loudness.txt`, `loudnorm-pass1.json`, `cast.log`, `build.log`
- Audio: `samples/fish-realtime/the-boring-stuff-normal-dialogue.m4a`
