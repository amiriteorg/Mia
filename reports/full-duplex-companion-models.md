# Full-duplex companions for Mia — the local landscape

December 14, 2026.

Mia's original goal is a private, lowest-latency voice companion on the Mac
mini (M5 Pro, 48 GB): full-duplex call, barge-in, natural voice, tools and
memory, and a first-audio budget of 500 ms. Podcasts moved the work to
one-pass TTS. This note is the state of the models that could take the live
path back in that direction.

The short version: there are now real local options, but none of them wins on
every axis. The 2026 full-duplex models are much more natural than Moshi was;
the ones that fit a Mac are either weaker on reasoning/tools, or start talking
after a second or more rather than 500 ms.

## What fits the Mac mini today

| model | size / memory | Mac runtime | full duplex + voice | tools | license | measured speed | fit for Mia |
|---|---|---|---|---|---|---|---|
| **Sophon-Realtime v2** (29B) | 4.5-bit MLX, 20.5 GB, ~23 GB peak | own MLX engine + `live.py`, AEC3 built in | yes; zero-shot clone from 3–12 s; `[laughter]` tags; think-while-speaking | GPU build: 49 % FDB v3 Pass@1. **MLX build: no tool calling** | Apache-2.0 | M2 Ultra: first sound median 1.12 s (P90 1.57 s), 36.6 tok/s, talker 2.6× realtime | **best local naturalness today**; latency and tools are the catch |
| **NemotronLabs VoiceChat 11B** | 11B; MLX 4/8-bit via `mlx-vlm` | `mlx-vlm` `/v1/realtime`, 80 ms frames; no AEC in the example | yes; **built-in Aria voice only**, no cloning; English | yes — function channel, FDB v3 Pass@1 33 %, AU Harness 56.1 % | OpenMDW 1.1 | H100: 448 ms turn latency, 480 ms interrupt; Mac unmeasured | **best local option with tool calling**; fixed voice, English only |
| **Haru-4B** | 4B; 6.6–8 GB | `haru_mlx` + native macOS app, and `mlx-audio` | yes, 7.5 Hz (133 ms frames); voice clone 3 s–3 min; character card; 9 languages | no | Apache-2.0 | no published end-to-end number; 133 ms frame step | fastest/lowest-memory natural chat; **research base model**, not an instruction-following assistant |
| **PersonaPlex 7B** | 7B; 4-bit ~7–8 GB | community MLX ports, ~1.2× realtime on M1–M3 | yes; 18 voice prompts + text role prompt, not zero-shot cloning | no | NVIDIA Open Model License | frame-local; FDB turn-taking 68.7 vs Sophon 96+ | lightweight fallback; older Moshi brain |
| **Moshi** | 7B | MLX in `mlx-audio` (already installed) | yes; two fixed voices | no | CC-BY-4.0 weights, MIT code | ~200 ms on L4 (theoretical 160 ms) | historical baseline only |

### The three worth testing

**Sophon-Realtime v2** ([repo](https://github.com/adventists-ai/sophon-realtime),
[MLX card](https://huggingface.co/adventists-ai/Sophon-Realtime-v2-29B-MLX))
is the strongest local full-duplex companion release so far. It reasons in a
parallel stream while speaking, hears tone, clones a voice from a short clip,
stops for 100 % of interruptions in the authors' tests, and runs offline on
Apple silicon with echo cancellation. Apache-2.0, no cloud. The MLX build is
a 27B Qwen3.5-class model at 4.5 bits plus a Qwen3-TTS talker; on an M2 Ultra
it starts speaking 1.1 s after a short question and uses 23 GB.

Caveats: the MLX card (Dec 8) says **no tool calling** and **not tested with a
real microphone**; the 97.1 Big Bench Audio and 49 % tool-call numbers are the
authors' GPU numbers (self-run), with no independent evaluation yet. On an
M5 Pro the 27B dense model will be slower than on an M2 Ultra — expect more
than 1.2 s to first sound, so the 500 ms budget will not hold. That is the
price of the most natural local voice.

**NemotronLabs VoiceChat 11B**
([card](https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B),
[MLX 4-bit](https://huggingface.co/mlx-community/NemotronLabs-VoiceChat-11B-4bit))
is the opposite trade: an 11B English model with a documented tool channel
and a real MLX implementation in `mlx-vlm` serving `/v1/realtime`. The
published 448 ms turn latency and 480 ms interruption latency are on an H100;
nobody has published Mac numbers. It has one built-in voice (Aria), so it
cannot be Mia's cloned voice, and tool-call Pass@1 is 33 % on FDB v3 — useful
for experiments, not yet for trusting with real actions.

**Haru-4B** ([repo](https://github.com/higurashi-ai/Haru),
[card](https://huggingface.co/higurashi-ai/Haru-4B)) is the speed/memory
play: 4B, MLX and a native Mac app, 133 ms frames, Apache-2.0, voice cloning
from a few seconds, nine languages. Its authors describe it as a pretrained
research base model, "not a reliable source of facts and does not follow
instructions the way an assistant does". Treat it as a fast natural voice for
companion chit-chat, not as Mia's brain. The 122B-A10B preview (Dec 3) is a
different size class.

## The Fish Realtime1-Mini question

Released today
([card](https://huggingface.co/fishaudio/realtime1-mini-thinker),
[repo](https://github.com/fishaudio/fish-realtime)): 35B-A3B speech-in,
text-out Thinker (BF16, 36B params ≈ 72 GB) plus a 5B ATD turn detector
(9.75 GB), under the Fish Audio Community License v1.1.

- **No port or quant exists yet.** Hugging Face search returns only the two
  official repos. There is no `auto_map`; the custom `fish_omni` architecture
  needs its own runtime. Today only CUDA serving exists: SGLang, plus an open
  vLLM-Omni PR ([#12270](https://github.com/vllm-project/vllm-omni/pull/12270))
  adding Thinker + ATD + S2-Pro/Drama 3/Qwen3-TTS.
- **A port is plausible.** 3B active of 35B means a 4-bit MLX or GGUF build
  would be roughly 18–20 GB, plus ~3–5 GB for a 4-bit ATD, plus a local TTS.
  That fits 48 GB and could be fast. The work is the hybrid Gated DeltaNet
  backbone (`qwen3_5` in mlx-lm) plus the causal audio encoder and the
  full-duplex loop. Fish's GPUs only need 1-second audio blocks, but on
  Mac it is a real port, not a conversion one-liner.
- **Licence is not OSI open source.** Free research/non-commercial and free
  commercial use under $500k annual revenue with a "Built with Fish Audio"
  notice; hosted service needs a separate licence. Hosted API is $1.20 per
  conversation hour and sends audio to Fish, so it is opt-in only.
- **The scored 84.9 S2S Index is Fish's production endpoint**, which also
  uses their hosted Live 3 speech layer. The open Thinker alone is untested
  by anyone independent.

A watch runs every 12 hours (until 2027-01-13) over Hugging Face for new
`realtime1` / `fish_omni` repos and over the vLLM-Omni PR state.

## Also in the field, but not local drop-ins

| model | why not |
|---|---|
| **MiniCPM-o 4.5** (9B, Apache-2.0) | full-duplex omni (audio+video) with voice cloning, but the full-duplex demo wants an NVIDIA GPU with ≥ 28 GB; half-duplex runs on 16 GB Apple silicon; GGUF/Ollama builds exist, full-duplex Mac support is not established |
| **Qwen3.5-Omni / Qwen3-Omni** (30B-A3B, Apache-2.0) | strong omni model, but full-duplex is served through vLLM-Omni on CUDA; not a Mac full-duplex path |
| **StepAudio 3 Realtime** (196B total / 11B active) | tops the Artificial Analysis full-duplex table but API-only (StepFun) |
| **Gemini 4 Live, GPT-Live-1, Grok Voice 3** | proprietary cloud reference points, not local |

## What this means for Mia

1. **The 500 ms budget and a smart, tool-using brain do not yet coexist in one
   local full-duplex model.** Sophon v2 is close on naturalness but starts at
   ~1 s+ (and has no tools on MLX); Nemotron has tools but a fixed voice and
   unknown Mac speed; Haru is fast but a research base; Fish is the one
   architecture that could have both once ported.
2. **The current cascade remains the right default** for tool-heavy turns and
   the 500 ms target: streaming Parakeet (~52 ms), the preloaded local LLM,
   and local TTS already work on this machine and keep memory/tools/providers
   in one place.
3. **The realistic next step is a companion mode, not a rewrite.** Put one of
   the local full-duplex models behind a mode flag / separate WebSocket path
   in `app/live.py`, feed it the existing browser audio, and compare on the
   same recorded conversations: time from end of speech to first sound,
   interrupt stop time, whether it talks over a back-channel, how often it
   drifts, and how it sounds with Mia's voice. Sophon v2 first (voice and
   naturalness), Nemotron second if tools matter more than the cloned voice,
   Haru if latency wins.
4. **Do not decide from vendor benchmarks.** Sophon, Fish, and Haru's numbers
   are self-run or base-model claims; Nemotron's are H100 numbers. Record
   our own measurements in `voice_metrics` before switching a default.
5. **Watch Fish Realtime1-Mini.** If a 4-bit MLX/GGUF port lands and fits 48
   GB, it is the first candidate with 35B-class knowledge, 3B active cost,
   and an open full-duplex loop. It would still need ATD and TTS, and its
   licence needs a decision if Mia is ever sold.

## Sources

- Sophon-Realtime: <https://github.com/adventists-ai/sophon-realtime>,
  <https://huggingface.co/adventists-ai/Sophon-Realtime-v2-29B-MLX>,
  arXiv:2612.12517
- NemotronLabs VoiceChat:
  <https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B>,
  <https://huggingface.co/mlx-community/NemotronLabs-VoiceChat-11B-4bit>
- Haru: <https://github.com/higurashi-ai/Haru>,
  <https://huggingface.co/higurashi-ai/Haru-4B>
- PersonaPlex: <https://huggingface.co/nvidia/personaplex-7b-v1>,
  <https://github.com/Acelogic/personaplex-mlx>
- Moshi: <https://github.com/kyutai-labs/moshi>
- MiniCPM-o 4.5: <https://huggingface.co/openbmb/MiniCPM-o-4_5>
- Fish Realtime1-Mini: <https://huggingface.co/fishaudio/realtime1-mini-thinker>,
  <https://github.com/fishaudio/fish-realtime>
- Comparison of the earlier open models:
  <https://blogllm.com/p/open-real-time-speech-models-compared>
