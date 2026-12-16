# DeepThink with David v2 — the acting pass

December 16, 2026. A second pass at the DeepThink mini-show focused on the
three things v1 lacked: **pacing, wording, and tone/volume movement**.

**Listen:** [`samples/fish-realtime/deepthink-with-david-v2.m4a`](../samples/fish-realtime/deepthink-with-david-v2.m4a) (2:55)
**Compare v1:** [`samples/fish-realtime/deepthink-with-david.m4a`](../samples/fish-realtime/deepthink-with-david.m4a) (3:23)

Same real Fish takes — fast answers are still the model's zero-think outputs,
careful answers and inner monologue are still its actual `<think>` text — but
the show around them now behaves more like three people in a room.

## What changed

| | v1 | v2 |
|---|---|---|
| Duration / words | 3:23 / 652 | **2:55 / 567** (tighter, more back-and-forth) |
| Turns | 47 | **58** (more short reactions and interruptions) |
| Pacing | fixed 60/120 ms gaps, linear timeline | **overlap timeline**: 4 negative-gap overlaps, 28 of 57 inter-turn gaps ≤ 0.10 s, reactions riding the bell's decay 3×, beat pauses 0.5–0.7 s only around questions/SFX |
| Script | "Blurt mode. / Think mode." callouts every round, symmetrical recap | looser: "Two gears. Fast and careful.", false starts ("Okay. Okay. Thinking."), "I'm thinking.", "No, you won't.", "We're moving on.", "Twice.", "I hate these."; no repeated mode labels |
| Voices per line | one reference per host | **selectable references** (`amphion` / `refa` / `refb`) chosen for pace/tone |
| Acting | flat level, no tone changes | per-line **tone** (`bright/warm/deadpan/soft`), **gain** (−4.5 dB inner to +1.0 dB blurt), **dynamics expansion** (1.16 blurt, 1.12 voice, 1.0 inner) |
| Loudness movement | raw LRA 5.7 → final LRA 5.0 | **raw LRA 9.6 → final LRA 7.4** |
| Final loudness / peak | −16.1 LUFS / −1.4 dBFS TP | −16.1 LUFS / −1.4 dBFS TP |
| ASR match | per-turn mean 0.976, full mix 0.943 | **per-turn mean 0.984, full mix 0.973** |

## Pacing: overlaps, cut-ins, beats

The v2 renderer places clips at absolute times (`"timeline": "overlap"`,
`gap_before` may be negative). Concrete choices in the mix:

- **Inner monologue → reply:** David answers 0.22 s *before* the Inner clip
  ends (`turn 17`, `32`, `47`), landing in the reverb tail after the dry words
  have finished — the reply feels like it arrives as he finishes thinking,
  not after a file ends. Inner part 1 → part 2 overlaps 0.25 s the same way.
- **Ding tails:** "There it is.", "The last day gets everybody." and "Once.
  There he is." start 0.22 s before the bell finishes, while it is fading.
- **Snappy banter:** 28 of 57 inter-turn gaps are ≤ 0.10 s; e.g. "Okay. Take a
  second." → "Okay. Okay. Thinking." is 0.18 s, and the dry pile-on
  "I stand by it." → "No, you won't." is 0.03 s gaps.
- **Breaths between beats:** 0.58–0.62 s before questions, the close, and after
  the game-show buzzer (which gets its own 0.47 s + 0.16 s gap so the "wrong"
  lands before anyone talks over it).
- **Fewer words, more turns:** 58 turns vs 47, 567 words vs 652, 88 seconds
  shorter. v2 also drops the v1 opener's long explanation and the repeated
  "Blurt mode / Think mode" callouts; the premise is set in 8 quick exchanges
  ("Same brain, same ears, same voice. Two gears." / "Fast and careful." /
  "Fast and careful. Fast doesn't think.").

## Wording: less game-show script, more people

Examples of the rewrite:

- v1: "Blurt mode. Go." → "Eight sheep are left." → "Wrong. That is a very
  confident wrong answer."
  v2: "Don't think. Just answer." → "Eight sheep are left." → buzzer →
  "Eight. He said eight." → "I stand by it." → "No, you won't."
- v1: "Okay. Think mode." → v2: "Okay. Take a second." / "Okay. Okay.
  Thinking."
- v1: "No. And I love how sure you sounded at the end there." → v2: "No. Six
  days." → "It was a very clean proof." / "It was a very confident proof."
- v1: "Once. See? He can be taught. Sort of." → v2: "Once. There he is."
- v1: "Blurt: zero for three. Think: three for three." → v2: "So. Fast: zero
  for three." / "Careful: three for three."

The Fish lines themselves stay authentic: fast answers and careful answers
are the same normalized model text; Inner lines are trimmed excerpts of the
real `<think>` blocks. Verbatim Fish outputs and trace text are stored under
`source_runs` in `studio/fish/deepthink-with-david-v2.json`.

## Tone and volume: actual shifts, not just mastering

**1. Per-line reference casting.** Each host has three clean references; an
audition on one test line each (`reports/deepthink-with-david-v2/refs-audition.json`):

| host | reference | words/s | f0 span | notes |
|---|---|---:|---:|---|
| Marques | amphion | 3.45 | 4.8 st | default |
| Marques | refa | 4.35 | 4.2 st | faster, slightly higher register (96 Hz) — punchy host lines |
| Marques | refb | 2.63 | 5.9 st | slower, wry — audition only; mumbles short lines in ASR, not used |
| Andrew | amphion | 3.12 | 3.5 st | questions/closing |
| Andrew | refb | 3.44 | 4.9 st | quicker deadpan reactions |
| Andrew | refa | 2.86 | 6.1 st | wide, but causes runaway loops on some seeds — **not used** |
| David | amphion | 3.98 | 3.9 st | fast gear / banter |
| David | refa/refb | 4.45/4.38 | 6.6/6.3 st | refb for warm careful answers (bigger pitch movement, slightly slower in the show) |

In the finished v2 audio the references produce real pace differences:
Marques `refa` 3.61 w/s vs `amphion` 3.31; Andrew `refb` 4.13 vs `amphion`
3.34; David `amphion` 3.91 vs `refb` 3.56. v2 uses 34 amphion turns (including
all 4 Inner turns), 10 Marques refa, 9 Andrew refb and 5 David refb (58 turns).

**2. Five tone presets.** Subtle spectral colour per line — `bright` (+presence,
−boom, for fast answers and host pushes), `warm` (+body, −presence, for careful
answers and the close), `deadpan` (−presence, flat dry asides), `soft` (slightly
dark, low-level banter), `neutral`. Distribution: 16 neutral, 15 deadpan, 11
bright, 10 soft, 6 warm.

**3. Per-line gain + short-term dynamics.** Lines carry explicit dB offsets
(blurt +1.0, careful answers +0.4, inner −4.5, host pushes +0.4 to +0.6,
mutterings −0.5 to −0.7) and a 20 ms RMS envelope expander (1.16 on blurt
takes, 1.12 default, 1.0 on Inner) that makes stressed syllables lean without
touching timbre. Measured in the final mix: blurt lines average **−17.7 dBFS**,
questions −18.1, careful answers −17.2, dry reactions −17.3, and the Inner
mind averages **−22.9 dBFS** (≈5 dB under the spoken voices, before its
filter/reverb difference). Raw program LRA rose from 5.7 (v1) to 9.6 (v2);
final LRA 7.4 vs 5.0.

**4. Quieter SFX + rebalanced beds.** Buzzer peak 0.27 (was 0.34), ding 0.22
(was 0.32) and shorter (0.72 s vs 0.95 s), intro/outro pads 0.12–0.13 (was
0.15–0.16), bell motif 0.065 (was 0.09). The voices sit further forward.

## QA and what went wrong (and got fixed)

- Per-turn Parakeet QA (with padding so short clips transcribe reliably):
  **mean word similarity 0.984**, lowest 0.727 (all four below 0.90 are
  contractions/ASR spellings: "gonna", "Alright", "Deep think", "runaway").
- Full-mix Parakeet: **0.973** similarity, 90 sentences, transcript complete.
- **Runaway guard added.** Long references can send Qwen3 ICL into loops:
  Andrew `refa` produced 47 s and 655 s takes on some seeds in testing. The
  final script does not use Andrew `refa`; `render_take` now aborts any take
  longer than `words * 1.2 + 6` s with an actionable error.
- **TTS onset quirks caught by ASR and replaced:**
  "Seventeen sheep." came out "One seventeen sheep." with Andrew amphion, so
  the question is now "A farmer has seventeen sheep. All but nine run away.
  How many are left?"; "Snail." became "on snail" → "Okay. A snail climbs…";
  "Think about it." became "If think about it." → "Just think about it.";
  "I am." became "I'm I'm" → "I'm thinking."; "You won't." (0.35 s) → "No,
  you won't."; "Took the scenic route." moved to Marques `refa`.
- Final file: 2:54.8, 48 kHz stereo AAC 256 kb/s, 5.0 MB, −16.1 LUFS,
  LRA 7.4 LU, −1.4 dBFS true peak. Two-pass `loudnorm` (pass-1 values in
  `reports/deepthink-with-david-v2/loudnorm-pass1.json`).
- **Still not human-listened**: QA is ASR, reference audition metrics, level
  and timing checks. If a line's read or overlap feels off, tweak its `seed`,
  `gap_before`, `gain_db` or `tone` in the JSON and re-render — takes are
  cached, so only changed lines regenerate.

## Reproduce

See `studio/fish/README.md`. Render v2 with:

```sh
.venv/bin/python studio/fish/build_show.py \
  studio/fish/deepthink-with-david-v2.json \
  --work /tmp/deepthink-v2-work --out /tmp/deepthink-v2-raw.wav
```

Then two-pass `loudnorm` → 48 kHz AAC 256k using the measurements in
`reports/deepthink-with-david-v2/loudnorm-pass1.json`.

## Evidence

- `studio/fish/deepthink-with-david-v2.json` — v2 script, refs/tones/gains/gaps, verbatim Fish takes
- `studio/fish/build_show.py` — updated renderer: ref selection, tone/gain/dyn, overlap scheduler, runaway guard
- `reports/deepthink-with-david-v2/timeline.json` — absolute start/end of every turn and SFX
- `reports/deepthink-with-david-v2/asr_turns.json`, `asr_final.json`, `loudness.txt`, `loudnorm-pass1.json`, `refs-audition.json`
- Audio: `samples/fish-realtime/deepthink-with-david-v2.m4a`
