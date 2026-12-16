# Fish Realtime1-Mini Thinker on the Mac mini (M5 Pro, 48 GB)

December 16, 2026. First local end-to-end test of the Fish Realtime1-Mini
"Thinker" full-duplex model on this machine. No GPU rental, no cloud inference.
Raw logs, ASR output and the test runner are in
`reports/fish-realtime-20261216/`; listening clips are in
`samples/fish-realtime/`.

## Stack tested

| piece | revision / size | source |
|---|---|---|
| Runtime | `deeflect/fish-realtime-mlx` @ `999b7a4` (Swift + Apple MLX, MIT) | GitHub |
| Thinker | `deeflect/realtime1-mini-thinker-mlx-direct25bit` @ `592c2e1` — **13.99 GB** download (12.67 GB LM + 1.30 GB audio encoder) | Hugging Face, quantized directly from `fishaudio/realtime1-mini-thinker` BF16 |
| TTS (generic) | `mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-4bit` @ `f35faf1` — **2.31 GB** | Hugging Face |
| TTS (David clone) | `~/.cache/amphion-david/models/qwen3-tts-base-1.7b-8bit` — **2.9 GB** | already on disk from Amphion David v3 |
| Turn detector / VAD | `mlx-community/silero-vad`, `mlx-community/smart-turn-v3` | auto-downloaded by the runtime (`--s2s-check`) |

Machine: Apple M5 Pro, 48 GB unified memory, macOS 27.2.1, Xcode 27.2.
Audio inputs: macOS `say` 16 kHz mono recordings (Daniel/Samantha); there is no
usable microphone input on this headless setup.

The Thinker-only benchmarks ran with the BF16 audio encoder (no
`--quant-audio`). Every speech-to-speech run used `--quant-audio 4` (encoder
1.30 GB → 0.36 GB), matching the runtime's recommended live setting.

## Headline

- **It runs, and it is fast.** Warm Thinker TTFT is **101–183 ms** at
  **53–69 tok/s** on 2–7 s clips, peaking at **14.3 GB** MLX memory.
- **So is the whole loop.** Thinker + Qwen3-TTS CustomVoice peaks at
  **17.2–17.5 GB** and runs a 4-turn audio-to-audio duet at **1.71× real time**
  (83.3 s of audio generated in 48.7 s wall including model load).
- **The `deepthink` / `<think>` mode works.** With `--think` the model emits an
  explicit reasoning trace, then `</think>`, then the spoken answer. It solved
  both two-step reasoning clips and the 17×24 clip correctly. On voice-sized
  prompts it thinks for only ~33–173 tokens (≈0.5–2.5 s), not minutes.
- **David's cloned voice works end-to-end** using the existing Qwen3-TTS 1.7B
  Base 8-bit checkpoint and `studio/amphion/david_ref.wav`, peaking at
  **18.45 GB**. ASR confirms the words.
- **It is not yet a Mia replacement.** Single-turn first-audio latency is
  **1.9–2.7 s** without thinking and **4.0 s** with thinking (and 4.3 s with the
  David clone); the CLI has no separate thinking-token budget; no Fish ATD was
  tested; live AEC/microphone/barge-in could not be exercised here. Reasoning
  also varies with sampling: the same Great Barrier Reef question got the
  correct 344,400 km² at greedy decoding and a non-standard 162,000 km² at
  temperature 0.6.

## 1. Thinker-only benchmark (`--bench`, 1 warmup + 3 timed, median)

| clip | input | TTFT | decode | tokens | MLX peak | answer (greedy, `--temp 0`) |
|---|---:|---:|---:|---:|---:|---|
| Q1 "What is the capital of Australia?" | 2.05 s | **100.8 ms** | 53.2 tok/s | 7 | 14.19 GB | "The capital of Australia is Canberra." ✅ |
| Q2 reef + 1.2 s pause + "how big is it?" | 6.22 s | **173.8 ms** | 69.1 tok/s | 67 | 14.30 GB | ~2,300 km long, ~344,400 km² ✅ (heard both halves and answered the size question) |
| Q3 "…what is seventeen times twenty-four?" | 3.41 s | **122.0 ms** | 58.9 tok/s | 12 | 14.22 GB | "17 times 24 is 408." ✅ |
| Q4 "…best thing about running a big AI model on a Mac mini?" | 4.22 s | **137.7 ms** | 68.7 tok/s | 66 | 14.24 GB | unified memory / shared CPU-GPU pool ✅ |

Load time for the Thinker is 1.6–2.7 s from disk. `time -l` maximum RSS was
11.2–11.7 GB; MLX's own peak counter (which includes transient GPU buffers) is
the 14.2–14.3 GB above. Per-run numbers are in `bench-*.log`.

This matches or beats the vendor's M4 Pro figures (380 ms TTFT, 58.9 tok/s,
13.45 GB peak) on this machine.

## 2. Thinking mode (`--think --temp 0.6`)

`--think` opens `<think>` in the prompt instead of feeding an empty
`<think></think>` block. The model then generates its reasoning before the
spoken text. Thinker-only bench:

| clip | TTFT to first think token | decode | tokens per run | MLX peak |
|---|---:|---:|---|---:|
| Q3 17×24 | 123.1 ms | 63.0 tok/s | 72 / 33 / 79 | 14.21 GB |
| R1 train 3:15 + 2 h 40 | 174.0 ms | 67.4 tok/s | 44 / 70 / 131 | 14.30 GB |
| R2 apples, 3 more, 11 total | 182.9 ms | 68.3 tok/s | 93 / 89 / 84 | 14.32 GB |

Single greedy-ish samples (`think-*.log`):

- **Q3** — 37 tokens total, 60.2 tok/s, TTFT 1.40 s → "We need answer. Need compute 17*24=408. Natural concise." → "You're welcome! Seventeen times twenty-four is four hundred eight." Correct, but the unsolicited "You're welcome!" is a typical small-model quirk.
- **R1** — 173 tokens, 68.2 tok/s, TTFT 1.05 s → thinks "3:15 + 2h = 5:15, +40min = 5:55", answers "It arrives at 5:55 — adding two hours to 3:15 gives 5:15, plus 40 minutes makes 5:55." ✅
- **R2** — 131 tokens, 68.0 tok/s, TTFT 0.91 s → lets x / x+3, 2x+3=11, answers "You have 4 apples, and your sister has 7." ✅

Thinking is real but short on conversational prompts: roughly 0.5–2.5 s of
extra generation, with length varying run to run even at the same temperature.
There is **no separate think-token budget in the CLI** (`maxThinkingTokens = 0`
means unlimited): `--max-tokens` caps thinking + answer together, and hitting
the cap before `</think>` would leave nothing to speak. Any Mia integration
should set an explicit budget.

## 3. Full speech-to-speech pipeline, single turn

`--wav-out`: Thinker → text → Qwen3-TTS. "TTFA" is measured by the runtime from
the start of audio encoding to the first TTS chunk. "tok/s" in these log lines
is not Thinker speed (TTS synthesis is interleaved with decoding).

### Qwen3-TTS CustomVoice 4-bit (`serena` / `ryan`)

| run | TTFT | TTFA | TTS time → audio (×RT) | clauses | MLX peak |
|---|---:|---:|---|---:|---:|
| capital, serena | 1.26 s | **1.93 s** | 1.04 s → 2.80 s (2.7×) | 1 | 17.21 GB |
| Mac mini answer, serena | 1.61 s | **2.68 s** | 8.05 s → 23.28 s (2.9×) | 3 | 17.32 GB |
| train + think, ryan | 1.47 s | **4.00 s** | 5.41 s → 15.44 s (2.9×) | 2 | 17.32 GB |
| reef question, David clone (Base 8-bit) | 1.90 s | **4.26 s** | 9.69 s → 16.72 s (1.7×) | 2 | **18.45 GB** |

Notes:

- These are cold single-turn CLI runs: after loading the TTS model the first
  Thinker prefill is 1.2–1.7 s, far above the 101–183 ms seen in the Thinker-only
  bench. A persistent session avoids the reload, but the first turn still pays
  model warm-up.
- TTS alone warms up well: first chunk **144 ms**, 5.60 s of speech in 1.88 s
  (**2.97× RT**), peak 2.94 GB.
- David clone (`tts-david.log`): ASR hears the test sentence word-for-word.
  In the reef run, Parakeet transcribes the answer including a filler "uh";
  the answer gives the length correctly but says **162,000 km² / 62,500 mi²**
  instead of ~344,400 km² / 133,000 mi². Treat factual accuracy as variable at
  temperature 0.6.
- ASR also heard "Canberra" in the CustomVoice clip as "Compari" and "Qwen3 TTS"
  as "Kul Three T T S". Parakeet is not perfect, but listen before assuming
  every CustomVoice pronunciation is clean.

## 4. Multi-turn audio-to-audio duet (`--duet`)

Two agents (Maya on `serena`, Alex on `ryan`) exchange **synthesized audio**, not
text. The duet mode forces thinking on, with at least a 260-token total cap
per turn (260 in our runs; there is no separate think-token cap).

| run | turns | audio | wall time (incl. ~4.2 s load) | peak | TTS time per turn |
|---|---:|---:|---:|---:|---|
| `duet-2turn.m4a` | 2 | 23.82 s | 20.61 s | 17.40 GB | 4.11 s, 4.11 s |
| `duet-4turn.m4a` | 4 | 83.30 s | **48.70 s (1.71× real time)** | 17.45 GB | 7.09, 8.40, 9.24, 4.30 s |

TTS alone accounts for 29.0 s of the 48.7 s. The remaining ~15 s is Thinker
prefill + thinking + decode across four turns (~3.8 s/turn average, including
warm-up).

Quality: all 4 turns stay on topic and keep the two personas. But errors
cascade because each agent only hears the other's TTS audio: "lava lamp" is
heard as "love letter" on turn 2, and "4090" is heard as "forty lines" on turn
3, then repeated. That is the real acoustic loop working — and its main risk.

## 5. What "full duplex" was and was not tested

- **Tested:** Thinker on recorded audio; Thinker with thinking; single-turn
  Thinker + TTS with two voice modes; 2- and 4-turn audio-to-audio loop; VAD +
  SmartTurn + TTS smoke check (`s2s-check.log`: SileroVAD found 3 speech
  segments in the reef clip in 584 ms, SmartTurn p=0.005 at clip end, warm TTS
  first chunks 113–143 ms, ~3.0× RT).
- **Live loop starts:** `--live --no-aec` loads everything, prints
  `[listening...]` and waits for speech. Default `--live` (AEC on) fails in this
  environment with CoreAudio `-10875` (`PerformCommand(*outputNode,
  kAUInitialize)`), which looks like the Jump Desktop virtual audio device not
  supporting the VoiceProcessingIO path.
- **Not tested:** real microphone capture, AEC, barge-in and end-of-turn
  behaviour inside `--live`. The machine has no physical mic and no loopback
  device to feed speech in. So barge-in claims from the README remain vendor
  claims for now.
- **Architecture note:** this runtime uses **Silero VAD + SmartTurn v3**, not
  Fish's own ATD turn detector. Fish ATD, `mlx-audio` STS, S2-Pro TTS, llama.cpp
  and the GGUF ports were not run in this test.

## 6. Verdict for Mia

Viable on hardware, not yet a turnkey replacement.

- **Fits easily:** 14.3 GB alone, 17.5 GB with CustomVoice TTS, 18.5 GB with
  David's Base 8-bit clone. That leaves ~30 GB on the 48 GB mini, so the memory
  objection is gone.
- **Speed is good where it counts:** warm Thinker decode is 53–69 tok/s and the
  multi-turn voice loop runs faster than real time. The latency that matters
  for a companion is first-audio time: 1.9–2.7 s without thinking, 4.0 s with
  thinking, 4.3 s with the David clone, measured cold per CLI run. Concurrent
  work on the machine adds contention; these numbers should be re-measured in
  the eventual long-lived process.
- **Voice path is proven:** existing Qwen3-TTS 1.7B Base 8-bit + `david_ref.wav`
  works under the Fish runtime. This is the same cloning checkpoint used for
  Amphion David v3, so the voice does not depend on Fish's TTS at all.
- **Main risks:** (1) factual drift at live temperature; (2) thinking latency
  and no think budget in the CLI; (3) audio-to-audio error cascades; (4) live
  barge-in/AEC unverified; (5) the Fish weights are under the Fish Audio
  Community License 1.1 (free research/non-commercial and commercial under
  $500k revenue; hosted service needs a separate license), on top of Qwen3-TTS's
  own terms.

Cheapest next step if we want to pursue it: compare a Fish-rendered David line
against the current Amphion David v3 / dialogue take by ear, then wire a proper
long-lived session (share one Thinker + one TTS, explicit think-token budget,
streaming TTS). If quality needs more headroom, `direct3bit` (16.2 GB peak,
+3 GB) is the drop-in upgrade.

## Evidence

- Raw logs and test runner: `reports/fish-realtime-20261216/` (`suite.out`,
  `bench-*.log`, `think-*.log`, `s2s-*.log`, `duet*.log`, `asr*.json`,
  `live-startup*.log`, `run_tests.sh`).
- Audio: `samples/fish-realtime/` (`tts-serena-customvoice.m4a`,
  `tts-david-clone.m4a`, `s2s-capital-serena.m4a`,
  `s2s-mac-mini-serena.m4a`, `s2s-train-think-ryan.m4a`,
  `s2s-reef-david-clone.m4a`, `duet-2turn.m4a`, `duet-4turn.m4a`).
- Revisions: runtime `deeflect/fish-realtime-mlx@999b7a4`, Thinker
  `deeflect/realtime1-mini-thinker-mlx-direct25bit@592c2e12`, Qwen3-TTS
  `mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-4bit@f35faf19`.
- Weights and build artifacts under `/tmp/fish` were deleted after archiving;
  only the small Silero/SmartTurn downloads remain in the HF cache.
