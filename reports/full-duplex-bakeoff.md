# Full-duplex bake-off on the Mac mini (M5 Pro, 48 GB)

December 15, 2026. Every model below was run locally on this machine. No GPU
rental, no cloud inference. Raw metrics and logs are in
`reports/bakeoff-20261215/`; listening clips are in `samples/bakeoff/`.

## Test setup

Same four user prompts for every model that takes audio (macOS `say -v Daniel`,
en-GB, 16 kHz mono):

| tag | prompt | expected |
|---|---|---|
| Q1 | "Hey, quick question. What is the capital of Australia?" (3.93 s) | Canberra |
| Q2 | "I was reading about the Great Barrier Reef, **1.2 s silence**, and I was wondering, how big is it?" (6.15 s) | ~2,300 km long, ~344,400 km²; must not take the turn during the pause |
| Q3 | "Thanks. And what is seventeen times twenty four?" (3.41 s) | 408 |
| Q4 | "Can you check order N W four eight two one?" (text test) | call `lookup_order` and report the lamp |

Samantha (5.6 s) was the reference voice for Haru. Replies were transcribed
with the local Parakeet 0.6B model to verify what the audio actually said, not
only what the engine printed.

Each engine ran through its own test surface — there is no microphone on the
mini and no single shared live-call harness across these stacks:

- **AmphionLive**: `mac/run_wav.py`, 15–25 s tail, 4-bit MLX bundle, default
  voice `ryan`, talker `Qwen3-TTS-12Hz-0.6B-CustomVoice-4bit`.
- **Sophon-Realtime v2**: `sim.py` with recorded speech fed at real-time speed,
  its own AEC/VAD clock.
- **Haru-4B**: `mlx-audio` `generate()`, character card ("warm, concise voice
  companion"), 6 s tail.
- **Nemotron VoiceChat 11B**: (a) `mlx-audio` 4-bit through a real-time-paced
  80 ms harness (`harness_voicechat.py`); (b) Swift INT5 through Homebrew
  `speech voice-chat` 0.0.30.
- **PersonaPlex 7B**: Homebrew `speech respond` 0.0.30, 8-bit MLX, `--compile`,
  voice NATF2, assistant prompt.
- **Moshi 7B**: `moshi_mlx` 4-bit offline loop (`harness_moshi.py`).
- **MiniCPM-o 4.5**: `llama.cpp-omni` `llama-omni-test-duplex` built from
  source today, Q4_K_M GGUF, 1 s WAV chunks pushed every 1,000 ms.
- **Trelis Duplex-Text-1**: `duplex-voice-loop` `--text-test`, 4-bit MLX.

These are algorithmic/engine-clock numbers and differ in what they include;
treat them as a screening, not a controlled latency p50.

## Scoreboard

| model / runtime | peak memory | measured pace | Q1 capital | Q3 17×24 | Q2 pause | barge-in |
|---|---|---|---|---|---|---|
| **AmphionLive-1.0-4B** MLX 4-bit | **5.37 GB** | thinker 13.7 ms/frame (74.5 tok/s), talker 34 ms/patch RTF 0.22; decision +0.63 s, first audio ~0.78 s | ✅ Canberra | ✅ "17 × 24 equals 408" | ✅ **waited through 1.2 s pause**; answer 2,300 km / 344,400 km² | not run (same engine as 9B) |
| **AmphionLive-1.0-9B** MLX 4-bit | 8.04 GB | thinker 28.1 ms/frame (36.4 tok/s), talker 56 ms/patch RTF 0.36; decision +0.55 s, first audio ~0.85 s | ✅ Canberra | ✅ 408 | ❌ cut in **0.61 s** into the pause; gave generic reef blurb, no size | ✅ yielded ~1.17 s after user resumed; then answered 408 |
| **Sophon-Realtime v2 29B** MLX | 22.9 GB | first sound 0.95–1.28 s after end of speech; 36.6 tok/s (M2 Ultra unpublished comparison: 1.12 s) | ✅ Canberra | ✅ 408, but **final answer after ~15 s thinking**, with fillers | ❌ took turn at ~1.0 s silence, aborted on resume; final first audio 2.26 s after speech | ✅ `barge_in` at 0.15 s, reply cancelled at 0.68 s; answered 408 |
| **Nemotron VoiceChat 11B INT5** Swift | ~8.6 GB weights | p50 68/89/86 ms, p95 92/122/118 ms; RTF 0.90×/1.11×/1.13×; **strict real-time: NO on all three** | ✅ Canberra | ✅ 408 | ✅ no early cut-in in CLI; said area ~94,000 km² (wrong) | not run |
| **Nemotron VoiceChat 11B 4-bit** mlx-audio Python | 9.2 GB weights | 81–93 ms mean per 80 ms frame, p95 86–112 ms; 59/125, 97/118, 145/152 frames late | ✅ Canberra (early cut-in "Sure, what's it" at 2.18 s) | ❌ "four hundred and eighty" (ASR confirms 480) | ❌ cut in at 3.5 s during pause; no area | not run |
| **MiniCPM-o 4.5** Q4_K_M, llama.cpp-omni | not measured | 1 s chunks: decode 143–222 ms/chunk; TTS first audio 0.71–0.88 s; normal TTS RTF 0.32–0.44 | ✅ Canberra | ✅ "17 times 24 is 408" | ❌ listened 13/13 chunks, **never replied** | ✅ answered Q1, listened through Q3, then "That is 408"; TTS RTF degraded 1.85–10.59 |
| **PersonaPlex 7B** 8-bit, Swift `speech` 0.0.30 | ~9.1 GB cache | **218.7 ms/step** (200 steps = 16 s audio in 43.7 s); total 49.7 s for 3.93 s input, RTF **3.10** | ✅ "it's Canberra … CBR" | not run | not run | not run |
| **Haru-4B** mlx-audio | 11–13.5 GB (vendor) | generate 0.47–0.89× realtime wall; first voiced ~602 ms after speech in Q1 sim | ❌ "It's Sydney" (default and custom card) | ❌ **parroted the reference clip text** at 0.53 s (seed 42; seed 7 also parroted) | ❌ replied only "Hi there." | not run |
| **Moshi 7B** 4-bit moshi_mlx | 4.8 GB weights | 130 steps in 11.37 s = **11.4 steps/s < 12.5** (RTF ~1.09×); LM step 8.5 ms + codec | ✅ Canberra after greeting | not run | not run | cut in at 0.22 s with "Good day, what's going on?" |
| **Trelis Duplex-Text-1** 4-bit MLX (text-only) | **2.4 GB weights** | 16.5–28.3 ms/tick mean, p90 18.3–30.9 ms (2.8–4.8× headroom) | ✅ Canberra (+0.3 s sim) | ✅ "That's 408." (+0.2 s sim) | no audio/tone | tool Q4 ✅ `lookup_order` at 4.1 s, correct lamp/$68; barge-in not exercised |

## What happened, per model

### AmphionLive-1.0 — the pleasant surprise

Follow-up: the 4B with a cloned David voice is packaged in
[studio/amphion/](../studio/amphion/README.md). After an initial tempo-stretch
attempt was rejected by ear, v3 uses Qwen3-TTS 1.7B Base in ICL mode with a
clean David reference + transcript, whole-reply synthesis (no sentence
resets) and native tempo: 7.8 GB peak, 3.08 words/s on the demo (David corpus
3.80), identity 0.82, f0 +0.16 st, range 5.9 st, dwell 34.5 %, fall +4.8 st
(corpus 29.5 % / +2.3 st).

Pure MLX, 80 ms frames, 4-bit. **4B** is 5.37 GB peak, thinker 13.7 ms per
frame (74.5 tok/s), talker 34 ms per 160 ms patch (RTF 0.22), first audio about
0.8 s after the user finished. It answered Q1 and Q3 correctly, **waited
through the 1.2 s mid-sentence pause**, and answered Q2 with both the length
(2,300 km) and area (344,400 km²). **9B** is 8.04 GB, thinker 28 ms/frame
(36.4 tok/s), talker 56 ms/patch; it answered Q1/Q3 correctly and handled a
barge-in (yielded ~1.17 s after the user resumed, then answered the new
question), but it **cut in 0.61 s into the pause** and talked about the reef
without answering "how big". Caveats: 4B's Q2 audio ran long (23 s, never hit
EOS in the offline runner; ASR caught the answer through "about three
hundred…"), and 9B's barge second reply had a rough TTS boundary. Vendors'
tool-use numbers are strong for 9B; we did not drive their tool schema in this
harness.

### Sophon-Realtime v2 29B MLX — right answers, slow thinking

22.9 GB peak; cold load+warm 17–30 s. Q1 answered Canberra with first sound
0.95 s after speech (1.12 s wall-clock). Q3 reached 408 but only after ~14.8 s
of thinking, with two "Hold on, let me…" fillers; the spoken answer finished
~17 s after the question. On Q2 it took the turn at ~1.0 s of silence, was
aborted cleanly when the user resumed (merge_abort), then answered with both
numbers 2.26 s after the real end. Barge-in: stop requested 0.15 s after the
user cut in, reply cancelled by 0.68 s. Natural voice and cloning remain its
strengths; latency on math/reasoning and pause tolerance are the costs.

### Nemotron VoiceChat 11B — two runtimes, two different outcomes

- **Homebrew `speech voice-chat` 0.0.30 (Swift, INT5, default build):** correct
  Canberra (ASR confirms) and correct 408 (ASR confirms), and it did not
  interrupt the Q2 pause in the CLI transcript. But timing was borderline on
  this M5 Pro: p50 68/89/86 ms, p95 92/122/118 ms → the CLI printed
  **real time NO** on all three, average RTF 0.90/1.11/1.13×. Q2's printed
  answer said "about ninety four thousand square kilometers" (wrong; the reef
  is ~344,400 km²). Main-branch speech-swift may contain newer optimizations
  than the 0.0.30 bottle.
- **`mlx-audio` 4-bit (Python, real-time-paced harness):** misses the 80 ms
  frame budget (mean 81–93 ms, many late frames). It cut in early on Q1 (2.18 s
  into a 3.93 s question) and on Q2's pause, and on Q3 it answered
  "four hundred and eighty" instead of 408 (ASR confirms "480"). Its Q1 answer
  itself was right.

### MiniCPM-o 4.5 via llama.cpp-omni — works, uneven

Built `llama-omni-test-duplex` from source; Q4_K_M GGUF; 1 s chunks at real
time. Correct Canberra (first TTS audio 0.71 s after it started speaking) and
correct 408 (0.88 s). On the 2.5 s barge composite it answered Q1, listened
through Q3, then said "That is 408." — but in that same run TTS inference
degraded to RTF 1.85–10.59 (queue backlog; ASR heard "four oh one eight"),
and on Q2 it **never spoke at all** across 13 chunks. Chunk decode averaged
143–222 ms per 1 s chunk. This is the 1 s-chunk C++ duplex test harness, not
the Comni app; still, it is not a clean companion experience yet.

### Haru-4B — fast, but failed the prompts

Load 1.5 s, generation 0.47–0.89× realtime wall. Q1: "That's easy. It's
Sydney." (wrong, with both the default and custom card). Q2: only "Hi there."
Q3: it **parroted the voice-reference clip** ("Welcome to the test. I hope it
sounds clear and natural on the recording.") at 0.53 s, before the user
finished; a second seed parroted "Hello, I'm trying to test my voice." This
confirms the authors' warning that it is a research base model, not an
assistant; the voice-prompt leakage is a specific failure to watch.

### PersonaPlex 7B 8-bit (Swift `speech respond` 0.0.30)

Correct Canberra ("it's Canberra … CBR"), but far from real time in this
build: 218.7 ms per 80 ms step, 43.7 s to generate 16 s of audio, 49.7 s
total for a 3.9 s question (RTF 3.10). Older architecture and not competitive
at this size on the M5 Pro.

### Moshi 7B 4-bit (moshi_mlx)

11.44 steps/s for a 12.5 Hz clock — ~9 % short of real time, so playback would
drift. It greeted the user immediately ("Good day, what's going on?" 0.22 s
after speech started) then gave the correct Canberra answer. A baseline, not
a candidate.

### Trelis Duplex-Text-1 4-bit MLX (text/tool clock)

The cheapest and cleanest result: **2.4 GB**, 16.5–28.3 ms per 80 ms tick
(2.8–4.8× headroom). It answered Canberra, answered "That's 408", and on the
order prompt said "Sure, I can look that up", called `lookup_order("NW4821")`
at 4.1 s, and reported the Ceramic Table Lamp, $68, delivered yesterday,
eligible for refund — all correctly. No audio, no tone, English-only, and we
did not run a spoken barge-in through it.

## What this means for Mia

1. **AmphionLive-1.0-4B is the best all-round local fit from this bake-off**:
   correct on all prompts, handled the 1.2 s pause the others tripped on, 5.4
   GB, 74.5 tok/s, 80 ms frame, native tool path, Apache-2.0, and an OpenAI
   Realtime-compatible server. 9B is the higher-knowledge variant (8 GB) and
   handled barge-in well, but cut in on the pause in our single trial.
2. **Trelis Duplex-Text-1 is the surgical upgrade for Mia's current stack** if
   we want to keep our ASR and TTS: 2.4 GB, 80 ms, correct text/tool decisions,
   Apache-2.0. Caveat: text clock only; TTS buffering needs a test.
3. **Sophon-Realtime v2** stays the voice-clone/naturalness option, but it is
   23 GB, takes ~1 s to start, and took ~15 s to commit a math answer.
4. **Nemotron VoiceChat** has the best documented tool channel and was correct
   on facts/math in the Swift INT5 build, but missed strict 80 ms timing on
   this M5 Pro in the 0.0.30 bottle and the Python 4-bit path was slower and
   got the math wrong. Worth retrying when speech-swift main is released.
5. **MiniCPM-o, PersonaPlex, Moshi and Haru-4B are not ready as Mia's
   companion** in these configurations: no reply on pause, 3× real time, 9 %
   below real time, or base-model fact/clip-parroting failures respectively.

### Limits of this bake-off

One prompt per behaviour, synthetic user voice, default sampling for each
engine, different harnesses, no live microphone, no MOS/naturalness judge, and
single-run timings. Tool use was exercised only through Trelis's own demo
tools. Results from Homebrew `speech` 0.0.30 may lag the speech-swift main
branch. This is enough to pick what to test next, not enough to declare a
production winner.

## Archive

- Raw metrics, event logs and harnesses: `reports/bakeoff-20261215/`
- Listening pack (AAC): `samples/bakeoff/` — Q1/Q3/Q2 clips for Amphion 4B/9B,
  Nemotron INT5, Q1 for Sophon/Haru/VoiceChat-4bit/PersonaPlex/Moshi
- Model weights, caches and the llama.cpp build used for this run were
  deleted after archiving; everything is re-downloadable from Hugging Face.
