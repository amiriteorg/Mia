# The Night Ferry — a sleep story, calibrated against the real show

December 17, 2026. After the 2:25 normal dialogue still didn't pass, the goal
changed from "natural banter" to **something to fall asleep to**, and the
reference changed from our taste to the hosts' real recordings. This is a
single-narrator sleep story read by David, with casting, pacing and the bed
set from measurements of 9,767 real clean Waveform clips.

**Listen:** [`samples/fish-realtime/the-night-ferry-sleep-story.m4a`](../samples/fish-realtime/the-night-ferry-sleep-story.m4a) (8:02)

## What the real show taught us

From `data/dataset/clean.jsonl` (real host speech, 39 episodes; saved in
`reports/the-night-ferry/corpus_calm_stats.json`):

| real speech | Marques | Andrew | David |
|---|---:|---:|---:|
| all clips: words/s | 4.08 | 3.88 | 3.80 |
| all clips: f0 span | 9.62 st | 7.45 st | 9.39 st |
| **calm quartile** (slow + narrow): words/s | **3.22** | **3.00** | **3.08** |
| **calm quartile**: f0 span | **7.17 st** | **5.55 st** | **6.84 st** |
| calm quartile: internal silence | 20% | 22% | 20% |
| clips with fillers / nonverbal tags | 11.5% / 14.3% | 12.0% / 14.6% | **20.9% / 23.9%** |

All-host calm quartile: **3.09 words/s, 6.46 st f0 span, 21% internal
silence**. Compare our synthetic voices: v4 ran at 3.30 w/s overall with
10.8 st Marques / 9.2 st David; The Boring Stuff at 4.10 w/s and 9.9 st pooled.
We had been casting for the *average* host, not the *calm* host. Real sleepy
speech is slower and narrower, with a fifth of the time spent in small
silences, and David is the host who fills those silences most (fillers in 21%
of his clips, nonverbal/breath tags in 24%). The real recording space also
carries room tone; TTS arrives surgically dry.

## What changed for this piece

- **Format:** one voice, one continuous second-person story (`studio/fish/the-night-ferry.json`),
  40 short paragraphs / 1,454 words, no banter, no SFX, no punctuation that
  spikes energy. The listener takes a night ferry to a quiet island inn and
  falls asleep by the fire.
- **Calm casting:** `cast_takes.py` now accepts `span_scale`, `wps_scale` and
  `pace_weight`. This run used **0.68 / 0.78 / 0.38** against the real calm
  targets (f0 target ≈ 6.2–6.8 st, pace target ≈ 3.0 w/s) on 160 candidates
  (40 paragraphs × 2 refs × 2 seeds). 40/40 selected takes ASR-clean (min 0.974,
  mean 0.996); median raw f0 span 7.3 st, raw identity 0.826. Ref picks:
  amphion 36, refb 4.
- **Pacing:** paragraph gaps stretched to 0.6–1.15 s scaled ×2.1 (+0.3 s), then
  the voice track slowed 6% with `atempo=0.94` (pitch-preserving; no vocoder
  resynthesis). Overall **3.02 words/s** over 8:02 — matching the real calm
  quartile's 3.09 w/s.
- **Bed (`studio/fish/add_night_bed.py`):** the hosts' own 45 s real room tone
  (`data/atmos/roomtone.wav`) looped with equal-power crossfades at −44 dBFS
  RMS, plus a soft, slowly swelling low-passed night-water noise at −41 dBFS
  RMS. Bed fades in over 3 s, out over 6 s with a 5 s tail; no noise touches
  the voice itself.
- **Levels:** final **−16.0 LUFS**, LRA 8.0 (intro/outro bed contributes to
  the range), true peak **−1.4 dBFS**, 48 kHz stereo AAC 256k, 15 MB.

## Result on the final mix

| | real David calm quartile | The Night Ferry |
|---|---:|---:|
| words/s (whole piece) | 3.08 | **3.02** |
| words/s (speech only) | — | 3.71 after 0.94 atempo (3.95 before) |
| f0 span (median of 40 paragraphs) | 6.84 st | **7.70 st** (p25–p75 7.16–8.59) |
| speaker identity (ECAPA, David) | — | **0.762** |
| length | — | 8:02 |

So pacing and identity are now in the right neighbourhood, and pitch span is
down from 10–11 st in the dialogue experiments to 7.7 st — still a little
wider than the real calm quartile (6.84 st), because Qwen3 doesn't offer
genuinely slow narrow takes in this pool; the 6% slowdown and paragraph pauses
do the rest.

## QA and the honest part

- Casting: 40/40 paragraphs ASR-clean; per-paragraph mean 0.996.
- Full-mix Parakeet: 95 sentences, 0.957 raw token similarity; the apparent
  losses are contractions ("there is" → "there's", "you are" → "you're",
  "streetlamp" → "street lamp", "wet stone" → "whetstone") plus two segments
  the long-file ASR pass skipped (the starlit water paragraph and the sailor's
  "you can sleep, if you like" quote). The selected takes for those paragraphs
  passed casting ASR at 1.00; the full-file skips are the same long-file ASR
  dropout seen on earlier pieces. No script text was cut.
- **Still no human listening pass.** This is a real limitation: "can you fall
  asleep to it" is not a metric. What the data does say is that this piece is
  slower, narrower, quieter in motion and far more stable in identity than the
  2–3 minute dialogue experiments, and it runs 8 minutes.
- **What the real thing still has that we don't:** at least a fifth of David's
  real turns contain fillers or audible breath/nonverbal events, and real
  speech is full of micro-pauses, half-words and imperfect turn timing. TTS
  gives clean, fully articulated sentences. Casting + room tone + a slow bed
  masks some of that; it does not create it. Closing that last gap likely
  needs real breath/filler material (the repo already harvests host
  back-channels in `data/atmos/bc`) or a model fine-tuned on the hosts' own
  speech rather than ICL prompting. If this still reads as synthetic, that is
  the next lever — not another EQ pass.

## Reproduce

```sh
# 1. calm cast (160 candidates; 14m45s on this machine with 8-bit Qwen3-TTS)
.venv/bin/python studio/fish/cast_takes.py studio/fish/the-night-ferry.json \
  --work /tmp/night-work
# 2. voice-only timeline
.venv/bin/python studio/fish/build_show.py studio/fish/the-night-ferry.json \
  --work /tmp/night-work --out /tmp/night-raw.wav --no-music
# 3. gentle 6% slowdown, then room-tone + night-water bed
ffmpeg -y -i /tmp/night-raw.wav -af atempo=0.94 -c:a pcm_f32le /tmp/night-voice.wav
.venv/bin/python studio/fish/add_night_bed.py --voice /tmp/night-voice.wav \
  --out /tmp/night-mix.wav
# 4. two-pass loudnorm (pass-1 values in reports/the-night-ferry/loudnorm-pass1.json)
```

`--model` on `cast_takes.py` can point at the bf16 checkpoint; this run used
the cached 8-bit model (the controlled bf16 A/B in `reports/the-boring-stuff`
showed no clear precision win).

## Evidence

- `studio/fish/the-night-ferry.json` — story, calm cast config, gaps, levels
- `studio/fish/cast_takes.py` — adds `span_scale`, `wps_scale`, `pace_weight`
- `studio/fish/add_night_bed.py` — real room-tone loop + soft water bed + tail
- `reports/the-night-ferry/corpus_calm_stats.json` — real-speech study numbers
- `reports/the-night-ferry/casting.json` — all 160 candidates and selected takes
- `reports/the-night-ferry/timeline.json`, `metrics.json`, `asr_final.json`, `loudness.txt`, `loudnorm-pass1.json`, `cast.log`, `build.log`
- Audio: `samples/fish-realtime/the-night-ferry-sleep-story.m4a`
