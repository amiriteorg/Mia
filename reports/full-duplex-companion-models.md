# Full-duplex companions for Mia — the local landscape

December 15, 2026. Second pass — corrected and expanded. The follow-up local
bake-off with measured results is in [full-duplex-bakeoff.md](full-duplex-bakeoff.md).

The first version of this note said no local full-duplex model was ready on
the Mac. That was wrong. Several native speech-to-speech full-duplex models
have MLX, Swift or Metal runtimes today, and one of them has been measured on
this exact machine (M5 Pro, 48 GB). This pass lists all the ones found and
separates native speech-in/speech-out duplex from the text/tool duplex
backbones that pair with an ASR and a TTS.

## A. Native speech-in, speech-out full duplex on Apple Silicon

| model | Mac runtime | memory (running) | speed | voice | tools | license | fit for Mia |
|---|---|---|---|---|---|---|---|
| **AmphionLive-1.0** (1.7B / 4B / 9B) | pure MLX `mac/live.py`, `/v1/realtime`, AEC3 | 4.2 / 5.5 / 8.1 GB peak (M3 Pro) | 80 ms frames; M3 Pro: 1.7B 58 tok/s, 4B 33, 9B 21; talker RTF 0.34 | Qwen3-TTS preset voices (EN/ZH); custom refs documented for Dots/GPU | **yes**, native `<tool_call>` + delegation | Apache-2.0 | **best all-round fit**: fast, tiny, tools, OpenAI Realtime endpoint |
| **NemotronLabs VoiceChat 11B** | `mlx-audio` / `mlx-vlm` `/v1/realtime`; native Swift `speech-swift` INT5/INT8 | INT5 ~8.6 GB weights, 15.6 GB physical peak (M5 Pro) | **M5 Pro measured: RTF 0.92–0.94, p50 73–75 ms/frame, p95 76–79 ms, first audio 74–76 ms** | one built-in voice (Aria), no cloning | **yes**, function channel (FDB v3 Pass@1 33 %) | OpenMDW 1.1 | **best measured on the actual Mac**; English only, fixed voice |
| **Sophon-Realtime v2** (29B) | own MLX engine, AEC3 | ~23 GB peak (20.5 GB weights) | M2 Ultra: 1.12 s median first sound, 36.6 tok/s; M4 Max v1 32B: 0.9–1.1 s, stops in ~0.15 s | **zero-shot clone** 3–12 s | **no** on v2 MLX (GPU build has 49 %) | Apache-2.0 | most natural + cloning; 1 s+ latency on 27B dense |
| **Sophon-Realtime v1** 4B Flash / 32B Flash 4-bit | own MLX engine | 4B ~11 GB; 32B ~26 GB | 4B: 0.3–0.5 s first sound (M4 Max); 32B: 0.9–1.1 s | 32B has built-in voices; v1 Mac release docs differ on cloning | Live gateway documents tools; check the current release | Apache-2.0 | 4B for 16 GB Macs; lower knowledge |
| **Haru-4B** | upstream `haru_mlx` + native Swift app; `haru-swift-mlx`; `mlx-audio` | 11.2 GB (int8) / 13.5 GB (bf16) peak on M1 Max | **~65 ms end-to-end** on M1 Max native app; 31 ms/frame int8, 43 ms bf16 | **reference clip clone** 3 s–3 min + character card | no | Apache-2.0 | fastest natural chat; research base model, weak facts/instructions |
| **MiniCPM-o 4.5** (9B) | official `llama.cpp-omni` + Comni macOS app (Metal, not MLX) | full duplex: M4 Pro 36 GB+ / M4 Max verified RTF < 1; half duplex 16 GB M3–M5 | FDB v1.0 latency 2.58 s; slower turn-taking | bilingual EN/ZH, reference-clip cloning | no native tool channel | Apache-2.0 | strongest knowledge/cloning of the older set, slowest turn-taking; community MLX wrapper exists but is not the native duplex runtime |
| **PersonaPlex 7B** | multiple MLX ports + native Swift `speech-swift` INT8/INT4 | INT8 ~9 GB weights / 11 GB peak; INT4 ~5–7 GB | ~112 ms per 80 ms step on M2 Max (8-bit, near real-time); 4-bit faster but degrades | 18 voice presets + text role prompt | no | NVIDIA Open Model License | lightweight persona chat; older Moshi brain |
| **Moshi 7B** | official `moshi-mlx` (q4/q8), `mlx-audio`; Unmute via `unmute-mlx-bridge` | ~7 GB | frame-local, ~200 ms on L4 | two fixed voices | no | CC-BY-4.0 weights | historical baseline; cuts in on 85 % of turns in FDB |
| **Realtime-Venus-Omni 9B** | **experimental** MLX preview (`DaMHuggingface/...-MLX-8bit-g32`, 13.4 GB) on M4 Pro 64 GB; official path is CUDA | ~14 GB disk; live perf unvalidated | can exceed 1 s cadence; live regression unresolved | inherits MiniCPM-o cloning | async delegation on CUDA | Apache-2.0 | watch, not ready |

### What the numbers say

**AmphionLive is the one the first pass missed.** Released Dec 8–9
([repo](https://github.com/AmphionTeam/AmphionLive),
[paper](https://arxiv.org/abs/2612.13684)), it is a Thinker–Talker front end
on Qwen3 (1.7B/4B) and MiMo-V2.6-9B (9B): a pure-MLX streaming Nemotron ASR
perception stage, duplex heads that decide listen/speak/yield every 80 ms, and
Qwen3-TTS as the talker. It calls tools natively, delegates longer tasks to
Claude Code / Codex / Pi / DeepSeek Harness, has WebRTC AEC3, and exposes both
`/v1/realtime` and its own WebSocket. The 9B uses 8.1 GB on an M3 Pro and
still fits the 80 ms frame (perception 9.5 ms, thinker 48.9 ms, talker 56.7 ms
per 160 ms patch). Authors' FDB v1.0: 1.00 s latency, 4.2 % early cut-in,
97.5 % timely take; FDB v1.5: 92.9 % backchannel resume, 88.0 % interruption
response; FDB v3 tool Pass@1 52 % (9B), 38 % (4B), 24 % (1.7B); τ-Voice 23.4 %
standalone, 51.6 % with delegation. Weak spots from the same paper: it answers
88 % of side conversations and 80 % of background speech, and takes over on
39.8 % of human CANDOR pauses; the 0.99 s stop is slower than VoiceChat or
PersonaPlex. All numbers are the authors' own.

**Nemotron VoiceChat has a public M5 Pro measurement — our exact hardware.**
The native Swift MLX runtime in
[speech-swift](https://github.com/soniqo/speech-swift/blob/main/docs/models/voicechat.md)
ran the INT5 bundle on an M5 Pro 48 GB: whole-pipeline RTF 0.92–0.94 over
three runs, total per-frame p50 73–75 ms and p95 76–79 ms (under the 80 ms
deadline), first spoken text 44–47 ms, first playable audio 74–76 ms, ~8.7 GB
RSS and 15.6 GB physical footprint. That is full duplex with function calling
at the frame deadline on this machine. The catch is the voice: one built-in
voice (Aria), English only. The `mlx-audio`/`mlx-vlm` path exposes the same
model on `/v1/realtime`. Vendor H100 numbers: 448 ms smooth-turn latency,
480 ms interruption, FDB v3 tool Pass@1 33 % / AU Harness 56.1 %.

**Sophon-Realtime v2 is the naturalness-first option.** Its MLX engine runs
a 4.5-bit 27B DuplexJev thinker (14 GB), a 0.75 GB audio tower and a 4.2 GB
Qwen3-TTS talker in ~23 GB. On an M2 Ultra: median 1.12 s from end of speech
to first sound, 36.6 tok/s, talker 2.6× faster than realtime. It thinks while
speaking, stops on barge-in, applies WebRTC AEC3, and clones a voice from a
3–12 s clip. On the M5 Pro expect slower than the M2 Ultra (less memory
bandwidth for a dense 27B) — likely 1.5–2.5 s to first sound, which misses the
500 ms goal. The MLX card says no tool calling and no real-microphone test yet.
The v1 Mac builds (4B Flash MLX for 16 GB Macs, 32B Flash 4-bit MLX) are
lighter on knowledge; the Mac README documents a Live gateway with tools for
the v1 engine.

**Haru-4B is the latency king.** Every 133 ms it consumes one audio frame and
emits one audio+text frame. The native Swift app measured ~65 ms end-to-end
on an M1 Max, excluding up to 133 ms of framing; the MLX build recorded
31 ms/frame int8 and 43 ms/frame bf16 on an M1 Max, with 11.2/13.5 GB peak
memory. It clones a voice from a reference clip and takes a character card,
and speaks nine languages. It is a pretrained research base model — the
authors say it is not a reliable source of facts and does not follow
instructions like an assistant — and it has no tool channel.

**MiniCPM-o 4.5 does run full duplex on Mac, through llama.cpp-omni.** The
official path is the Comni macOS app / WebRTC demo on Metal: half-duplex
speech on M3–M5 with 16 GB, full-duplex omnimodal streaming on M4 Pro 36 GB+
or M4 Max (verified RTF < 1; M5 Pro 48 GB is in the same class but not listed
as tested). It has bilingual EN/ZH speech, reference-clip voice cloning, and
good knowledge for its size, but FDB v1.0 latency is 2.58 s and it has no
native tool channel. A community MLX wrapper (`andrevp/MiniCPM-o-4_5-MLX-4bit`,
7 GB) exists, but it is streaming chunk analysis + optional TTS, not the
official duplex loop. `Realtime-Venus-Audio/Omni` are 9B fine-tunes of it with
better interruption handling and async delegation, but the MLX port is an
experimental preview on M4 Pro 64 GB with unresolved live regressions.

## B. Full-duplex text/tool backbones on Mac (pair with ASR + TTS)

These are not end-to-end speech models, but they are real 80 ms full-duplex
loops running on Apple Silicon today. For Mia's existing cascade they are the
most surgical upgrade: keep Parakeet/streaming ASR, keep the local TTS and the
tools, replace the turn detector + turn-based LLM with a duplex brain.

| model | Mac runtime | memory | what it does | license |
|---|---|---|---|---|
| **Trelis Duplex-Text-1** (4B, Qwen3.5) | `TrelisResearch/duplex-voice-loop`, native MLX 4-bit, 80 ms tick | **~2.4 GB** | continuous endpointing, backchannels, mid-sentence barge-in yield, atomic async `<tool_call>` bursts, rolling text stream; English | Apache-2.0 |
| **Trelis Duplex-Text-2** (4B) | weights open; MLX loop currently targets text-1 | BF16/quantized | adds silent chunked reasoning, 22+ text / 13 audio languages, multi-speaker rooms; BBA 83.6 %, tool orchestration 13/18 | Apache-2.0 |
| **Trelis Duplex-text-nano-en** (0.8B) | weights open; same caveat | small | fast single-step tools for constrained hardware | check card |

Duplex-Text-1 on the live 80 ms clock reports 94.4 % voice tool decision
accuracy (vs 84.9 % turn-based Qwen3.5-4B), 15/16 live async-tool probes,
100 % yield within 1 s on 8 barge-in probes, and zero malformed tool calls in
789 attempts (H200 numbers; the Mac loop's offline `--text-test` checks
ms/tick on your machine). The limits are real: it takes streaming ASR text,
not raw audio (so no tone/paralinguistics), outputs text, and has reasoning
turned off in version 1. Trelis themselves warn that bolting a standard
streaming TTS onto a text-clock model hits buffering issues — their planned
native speech-in/speech-out `Duplex 2` is not out yet. For Mia, clause
buffering into Qwen3-TTS or Chatterbox would need a listening test.

## C. Close, but not native full duplex

- **LFM3-Audio-2B** (Liquid AI, LFM Open License 1.0): 2B, MLX 4-bit 1.73 GB,
  streaming causal encoder, interleaved text+speech, 18 languages, tool calls;
  llama.cpp serves it on `/v1/realtime`. Liquid documents "voice chat" and
  streaming, not simultaneous listen-while-speaking; `mlx-audio` notes its
  MLX path lacks LiveASR/waveform streaming. Good small streaming voice model,
  not confirmed as a duplex loop.
- **Cascades** (`huggingface/speech-to-speech` Mac example, `Speakrail`,
  `saam`, Mia's current `/ws/live`): full-duplex by engineering (VAD +
  barge-in) rather than by a duplex model. Mia already has this and it meets
  the 500 ms target.

## What this means for Mia

1. **There is no longer a Mac availability problem. There is a trade-off
   problem.** On this 48 GB mini we can run at least seven native speech-in /
   speech-out duplex models. They differ on the three things Mia needs:
   tools, cloned voice, and sub-second latency.
2. **For a companion mode with tools on the 500–1000 ms budget, try
   AmphionLive-1.0-9B first (or 4B).** Pure MLX, 8.1/5.5 GB, 80 ms, native
   tools + delegation, AEC3, `/v1/realtime`, Apache-2.0, and the strongest
   open tool-use numbers in its report. Its weaknesses (background speech,
   human pauses) are exactly what our own conversation tests should probe.
3. **If the cloned voice matters more than tools, Sophon-Realtime v2 MLX is
   the naturalness pick**, at the cost of ~1–2 s first sound and no MLX tools.
   **Haru-4B** is the pick if raw latency and memory win; accept that it is
   not an assistant brain.
4. **If we want to keep Mia's own ASR/TTS/tools, Trelis Duplex-Text** is the
   cheapest experiment: 2.4 GB, 80 ms, Apache-2.0, and it replaces the exact
   piece (turn-taking + tool timing) where our cascade is weakest. Budget a
   TTS-buffering test.
5. **Nemotron VoiceChat INT5 is the safe measured baseline on the M5 Pro.**
   RTF 0.92–0.94 and p95 under 80 ms on this exact machine, with tool calling.
   It cannot be Mia's voice (Aria only) and is English only, but it proves the
   hardware can sustain an 11B duplex model at frame deadline.
6. **Do not use vendor benchmarks as a decision.** AmphionLive, Sophon,
   Sophon v1, and Haru numbers are self-run; Nemotron's are H100 except the
   speech-swift M5 Pro measurement. Record our own first-audio, interrupt
   stop, backchannel, side-talk, and drift numbers on recorded conversations
   before changing a default.

## Sources

- AmphionLive: <https://github.com/AmphionTeam/AmphionLive>,
  <https://github.com/AmphionTeam/AmphionLive/blob/main/mac/README.md>,
  <https://arxiv.org/abs/2612.13684>
- NemotronLabs VoiceChat:
  <https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B>,
  <https://huggingface.co/mlx-community/NemotronLabs-VoiceChat-11B-4bit>,
  <https://github.com/soniqo/speech-swift/blob/main/docs/models/voicechat.md>
- Sophon-Realtime: <https://github.com/adventists-ai/sophon-realtime>,
  <https://huggingface.co/adventists-ai/Sophon-Realtime-v2-29B-MLX>,
  <https://github.com/adventists-ai/sophon-realtime/blob/main/mac/README.md>
- Haru: <https://github.com/higurashi-ai/Haru>,
  <https://huggingface.co/higurashi-ai/Haru-4B>,
  <https://github.com/VincentGourbin/haru-swift-mlx>
- MiniCPM-o 4.5: <https://huggingface.co/openbmb/MiniCPM-o-4_5>,
  <https://github.com/OpenSQZ/MiniCPM-V-CookBook/tree/main/demo/web_demo/WebRTC_Demo>
- Realtime-Venus MLX preview:
  <https://huggingface.co/DaMHuggingface/Realtime-Venus-Omni-9B-MLX-8bit-g32>
- PersonaPlex: <https://github.com/Acelogic/personaplex-mlx>,
  <https://github.com/soniqo/speech-swift/blob/main/docs/models/personaplex.md>
- Moshi: <https://github.com/kyutai-labs/moshi>,
  <https://github.com/nwalker85/unmute-mlx-bridge>
- Trelis Duplex: <https://huggingface.co/Trelis/Duplex-text-1>,
  <https://huggingface.co/Trelis/Duplex-text-2>,
  <https://github.com/TrelisResearch/duplex-voice-loop>
- LFM3-Audio: <https://huggingface.co/LiquidAI/LFM3-Audio-2B-MLX-4bit>,
  <https://docs.liquid.ai/lfm/models/lfm3-audio-2b>
