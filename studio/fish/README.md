# DeepThink with David

A 3:23 produced mini-show that only this stack can make: David answers three
trick questions twice — once in **blurt** mode (no thinking), once in **think**
mode — and you hear the real `<think>` trace in between, narrated by Andrew
with an "inside David's head" treatment.

- Listen: `samples/fish-realtime/deepthink-with-david.m4a`
- Script and verbatim Fish takes: `studio/fish/deepthink-with-david.json`
- Renderer / mixer: `studio/fish/build_show.py`
- Test report: `reports/deepthink-with-david.md`
- Raw Fish logs and ASR / timeline evidence: `reports/deepthink-with-david/`

## Cast and voices

All speech is Qwen3-TTS 1.7B Base 8-bit in ICL mode with the Amphion references
in `studio/amphion/` (`david_ref.*`, `marques_ref.*`, `andrew_ref.*`), loaded
once per process. `Inner` uses Andrew's reference plus a low-passed, short-room
reverb treatment; Marques's clone also reads the intro/outro over a small
synthesized pad, and the game-show buzzer/ding are generated in code.

## How the Fish takes were made

Fish Realtime1-Mini-Thinker (`deeflect/fish-realtime-mlx@999b7a4` +
`deeflect/realtime1-mini-thinker-mlx-direct25bit@592c2e12`) listened to 16 kHz
mono `say -v Samantha` recordings of each question. Each question was run at
`--temp 0.6` twice: `--max-tokens 160` without `--think` (blurt) and
`--max-tokens 512 --think` (think). The raw logs are in
`reports/deepthink-with-david/fish-takes/`.

| question | blurt (no thinking) | think final answer |
|---|---|---|
| A farmer has 17 sheep; all but nine run away | "Eight sheep are left." ❌ | "Nine sheep are left." ✅ |
| Snail climbs 3 m/day, slips 2 m/night, 10 m wall | "It takes 6 days…" ❌ | "It takes **8 days**…" ✅ |
| How many times can you subtract 5 from 25? | "…exactly five times… the answer is five." ❌ | "Once — because after that, you're subtracting from 20, not from 25." ✅ |

The blurt/think text in the script is the model's output, normalized for
speech (digits to words, markdown removed; the snail blurt is the clean take 1
— other takes kept rambling and self-correcting mid-answer).
The inner-voice lines are trimmed excerpts of the model's actual `<think>`
blocks; verbatim output is in `source_runs` in the JSON.

## Render

```sh
.venv/bin/python studio/fish/build_show.py \
  studio/fish/deepthink-with-david.json \
  --work /tmp/deepthink-work \
  --out /tmp/deepthink-raw.wav
```

Per-turn takes are cached in `--work/raw` (keyed by speaker + seed + text) so
changing a line's `seed` rerenders only that line; `--work/timeline.json`
records clip and SFX timings. The raw mix is 24 kHz stereo float; master it to
48 kHz AAC with two-pass loudness normalization:

```sh
ffmpeg -y -i /tmp/deepthink-raw.wav \
  -af "loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=<in> ... :linear=true,aresample=48000" \
  -ar 48000 -c:a aac -b:a 256k -movflags +faststart out.m4a
```

The delivered episode was measured with ffmpeg `loudnorm` (first pass) and
then encoded with those measured values; see `reports/deepthink-with-david.md`.

## Production notes

- Questions were fed to Fish as `say` recordings, not the clone-voiced show
  questions. In an A/B check, feeding Andrew-cloned question audio changed the
  blurt answers: the model got sheep and snail right without thinking, and
  answered "four times" on subtract (`reports/deepthink-with-david/clone-voice-check/`).
  The blurt-vs-think contrast is tied to the input prosody/voice.
- A few TTS takes started with a click or low-level pre-noise. `trim_audio`
  starts at sustained speech and steps back only over contiguous low-gate
  frames, so soft consonants survive and stray sounds are dropped.
- Lines harder to recognize were rerendered with explicit `seed` values;
  turn 31's seed 507 take actually spoke a spurious syllable before "Blurt
  mode", so 509 is pinned.
- No human listening pass was done for this pass; QA was Parakeet
  transcription, loudness, peak and timing checks. Trust your ears first.
