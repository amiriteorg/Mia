# DeepThink with David — "Blurt vs. Think"

December 16, 2026. A 3:23 produced mini-show made with the Fish
Realtime1-Mini-Thinker stack and the Waveform voice clones. Everything is
local.

**Listen:** [`samples/fish-realtime/deepthink-with-david.m4a`](../samples/fish-realtime/deepthink-with-david.m4a)

## What it is

Three classic trick questions, each answered twice by David:

1. **Blurt mode** — the Fish Thinker answers straight from audio with no
   thinking. It is confident and wrong all three times.
2. **Think mode** — the model reasons in an explicit `<think>` block before
   answering. Andrew narrates an edited excerpt of that actual inner monologue
   through a low-passed, roomy "inside David's head" effect, then David gives
   the answer. All three are right.

Marques hosts, Andrew challenges, David answers, and a synthesized game-show
buzzer/ding scores each round. It is the first thing we've made that uses the
new model's reasoning as the *content*, not just as a faster answer engine.

| round | question (fed as 16 kHz `say` audio) | blurt answer | think answer |
|---|---|---|---|
| 1 | A farmer has 17 sheep; all but nine run away. How many are left? | "Eight sheep are left." ❌ | "Nine sheep are left." ✅ |
| 2 | A snail climbs 3 m a day, slips back 2 m a night; 10 m wall. How many days? | "It takes six days… completing the ten-meter wall in six days." ❌ | "It takes eight days… reaches the top without slipping back that night." ✅ |
| 3 | How many times can you subtract five from twenty-five? | "…exactly five times… the answer is five." ❌ | "Once — because after that, you're subtracting from twenty, not from twenty-five." ✅ |

The model was not told the answers or that this was a trick. Its short
reasoning traces are the best part: on the sheep question it talks itself
through "all but nine" in one sentence; on the snail it works out the
final-day exception; on the subtract riddle it catches its own first
interpretation and flips ("after the first subtraction, the number is twenty,
not twenty-five… so the answer is once").

## How the takes were produced

- **Thinker:** `deeflect/fish-realtime-mlx@999b7a4` with
  `deeflect/realtime1-mini-thinker-mlx-direct25bit@592c2e12`, rebuilt locally.
- **Input:** macOS `say -v Samantha` 16 kHz mono WAVs of the exact questions.
  Each run used `--temp 0.6`; blurt runs used `--max-tokens 160` (snail take 1
  used `--max-tokens 120`) and think runs used `--think --max-tokens 512`.
- **Verbatim outputs:** stored in `source_runs` of
  `studio/fish/deepthink-with-david.json`; raw JSON-style logs in
  `reports/deepthink-with-david/fish-takes/`. Screening found the model gets
  bat/ball, widgets, lily pads, clock and train right even when blurting, so
  those were left out; portrait failed to close `<think>` inside 512 tokens
  and was left out too.
- **Speech normalization:** digits → words, markdown/`**` stripped. The snail
  blurt is take 1, a clean complete take; other snail blurt takes rambled and
  self-corrected mid-answer. Take 1 is archived in `fish-takes/`.
- **Inner-voice lines:** trimmed excerpts of the real `<think>` blocks
  (meta-instructions like "Need respond naturally concise" removed; reasoning
  kept, numbers normalized for speech). Not improvised.
- **Voices:** Qwen3-TTS 1.7B Base 8-bit ICL with the Amphion references in
  `studio/amphion/` (`david_ref.*`, `marques_ref.*`, `andrew_ref.*`). Andrew's
  reference voices `Inner` with a high/low-pass and synthetic stereo room
  reverb. All 47 turns were rendered in one process.
- **Music/SFX:** intro pad (Cmaj9 → Fmaj9) + bell motif, outro pad (Fmaj9 →
  Cmaj9) + motif, three buzzers and three dings are synthesized in
  `build_show.py`; no external samples.

## Production numbers

| | |
|---|---|
| Final file | 3:22.9, 48 kHz stereo AAC 256 kb/s, 5.8 MB |
| Script | 47 turns, 652 words, 3.21 words/s |
| Speaker split | David 18 turns / 229 words, Marques 14 / 151, Andrew 11 / 122, Inner 4 / 150 |
| Raw speech audio | 180 s of 202.8 s; rest is pauses + intro/outro music |
| Loudness | **−16.1 LUFS** integrated, LRA 5.0 LU, true peak **−1.4 dBFS** |
| Render time | ~1–2 min for all 47 takes at 24 kHz (cached rerenders are seconds) |
| Memory | Qwen3-TTS Base 8-bit only; the Fish Thinker is not resident during TTS rendering |

## Verification

- Per-turn Parakeet transcription of all 47 rendered clips: mean word
  similarity **0.976** to the script. The five turns below 0.90 are benign ASR
  differences (contractions, omitted quotes, "DeepThink" → "Deep think",
  "See?" → "C", "run away" → "runaway").
- Full-mix Parakeet run: similarity **0.943**, with the expected ASR quirks.
  The full-file pass skipped the 171.8–180.0 s window; extracting and
  transcribing that slice confirms both lines are present and intelligible
  ("Once, because after that..." and "Once. See? He can be taught. Sort of.").
- TTS take hygiene: a custom `trim_audio` drops leading clicks/pre-noise and
  keeps soft consonants; bad takes were rerendered with explicit seeds. Turn
  31 seed 507 had a spurious syllable before "Blurt mode" and was replaced
  with seed 509. Turn 13 was reworded from "And there it is" to "There it is"
  after ASR consistently heard a leading "If".
- Fast check: `./.agents/bin/eng verify --profile fast` PASS.
- **Not done:** a human listening pass. QA above is ASR + loudness/peak/timing
  metrics; if any line reads oddly, tweak its `seed` in
  `studio/fish/deepthink-with-david.json` and re-render.

## Interesting side finding

Feeding the clone-voiced show questions directly into Fish (instead of the
`say` recordings) changed the blurt answers: it got sheep and snail **right**
without thinking and answered "four times" on subtract; its thinking traces
also ran longer. Same words, different voice/prosody, different result. The
episode therefore uses `say` input for the Fish runs and the clone voices only
for the produced show. Logs: `reports/deepthink-with-david/clone-voice-check/`.

## Reproduce

See `studio/fish/README.md`. Quick version:

```sh
.venv/bin/python studio/fish/build_show.py \
  studio/fish/deepthink-with-david.json \
  --work /tmp/deepthink-work --out /tmp/deepthink-raw.wav
# then two-pass ffmpeg loudnorm → 48 kHz AAC 256k (measured raw values:
# input_i -19.62, input_tp -0.28, input_lra 5.70, input_thresh -29.94, offset 0.70)
```

## Evidence

- `studio/fish/deepthink-with-david.json` — script, source runs, per-turn seeds/pauses/SFX
- `studio/fish/build_show.py` — TTS render, inner FX, SFX/music, cache, mix, timeline
- `reports/deepthink-with-david/timeline.json` — per-turn start/end, SFX windows, seed
- `reports/deepthink-with-david/asr_turns.json`, `asr_final.json`, `loudness.txt`
- `reports/deepthink-with-david/fish-takes/` — Fish raw logs for the 6 selected runs
- `reports/deepthink-with-david/clone-voice-check/` — clone-voiced input A/B logs
- Audio: `samples/fish-realtime/deepthink-with-david.m4a`
