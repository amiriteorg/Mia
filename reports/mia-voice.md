# Mia companion edition — original voice R&D + Fish Realtime1-Mini full-duplex live

December 17, 2026. Two pieces shipped together:

1. **Mia** — an original, synthetic, flirty female voice (Sky/Her-adjacent in
   *character*, not a clone of any real person) with a new default persona and
   the companion home experience.
2. **Fish Realtime1-Mini Thinker as Mia's audio-native live brain** — the
   model hears the user's actual 16 kHz voice and replies straight into Mia's
   streaming TTS, inside the full-duplex WebSocket loop (barge-in, proactive
   turns, smart end-of-turn all stay).

Evidence/audition clips: `samples/mia-voice/`; home screenshot:
`docs/mia-home.png`; architecture & charter map: `docs/mia-companion.md`.

## 1. Voice design — what "like Sky, flirty" became

Design brief (our own interpretation, no celebrity cloning):

- **Register:** low-to-mid female, ~165–185 Hz median (intimate, chesty, not girlish).
- **Texture:** soft, breathy, close-mic; low spectral centroid (~2–3 kHz), low zero-crossing rate; unhurried.
- **Delivery:** playful, lingering, small smiles; natural pace ~2.7–3.3 words/s, not announcer-bright.
- **Warmth with spine:** flirty but confident and honest, never needy or explicit (per the research laws).

Every local voice option was synthesized on four flirty test lines and measured
(f0 median, f0 span p10–p90, words/s, spectral centroid, RMS variation, ASR):

| candidate | voice / design | f0 (Hz) | span (st) | w/s | centroid (kHz) | ASR |
|---|---|---:|---:|---:|---:|---:|
| k_heart | Kokoro af_heart | 200.8 | 9.0 | 3.07 | 3.37 | .92 |
| k_soft | af_heart,af_nicole | 179.1 | 15.1 | 2.55 | 3.22 | .93 |
| k_muse | af_heart,af_nicole,af_bella | 187.1 | 10.8 | 2.63 | 3.32 | .93 |
| k_skyblend | af_heart,af_sky,af_nicole @0.93 | 173.1 | 9.8 | 2.66 | 2.97 | .93 |
| k_nicole | af_nicole | 152.7 | 13.1 | 2.07 | 3.15 | .93 |
| k_a | af_heart,af_sky,af_nicole @1.0 | 166.6 | 11.9 | 2.82 | 2.98 | .93 |
| k_b | af_heart,af_sky,af_nicole,af_bella @1.0 | 181.2 | 8.9 | 2.85 | 3.06 | .93 |
| **k_c** | **af_nicole,af_sky,af_bella @1.0** | **173.5** | **9.2** | **2.75** | **2.96** | **.96** |
| p_alba | Pocket alba | 115.8 | 11.2 | 3.31 | 1.88 | .92 |
| p_cosette | Pocket cosette | 186.8 | 8.8 | 3.67 | 1.54 | .89 |
| p_fantine | Pocket fantine | 196.9 | 13.9 | 3.25 | 1.32 | .93 |
| turbo_maya | Chatterbox-Turbo, Sesame Maya prompt | 197.3 | 12.5 | 3.19 | 1.57 | .92 |
| **turbo_mia** | **Chatterbox-Turbo cast from designed Mia reference** | **166.8** | **12.5** | **3.26** | **1.92** | **.92** |

**Chosen design: "Mia".**

- Reference (`app/voices/mia_designed.wav`, 12.3 s, synthetic): Kokoro
  `af_heart,af_sky,af_nicole` @0.97 reading an original warm/flirty monologue
  ("I like talking to you. I like the way you think… don't skip the good
  parts."). This is our own voice recipe, not a real speaker.
- Primary live voice `voice="mia"`: Chatterbox-Turbo streaming conditioned on
  that reference — lowest-mid register of the expressive options (166.8 Hz),
  wide movement (12.5 st), darker/warmer spectrum (1.92 kHz), natural breaths,
  ~135 ms first chunk. In the live Fish test it read flirty lines naturally
  ("Well, if you missed me today, I bet you'd miss me even more by tonight.").
- Instant fallback `voice="mia_kokoro"`: Kokoro `af_nicole,af_sky,af_bella`
  (173.5 Hz, 9.2 st, 2.75 w/s, .96 ASR, ~60 ms) whenever Turbo is unavailable
  or the user wants maximum speed.
- Audition clips (`samples/mia-voice/`): `mia-flirty-turbo-cast.m4a` (chosen),
  `mia-flirty-instant-kokoro.m4a` (fallback), `reference-sesame-maya.m4a`,
  `reference-kokoro-muse.m4a`; live Fish replies in `mia-fish-live-replies.m4a`.

**Persona.** New `flirty` tone is the default (UI "Flirty · original Mia"):
warm, magnetic, quick-witted, playful, low unhurried voice, remembers small
things, never needy/explicit/pushy, backs off if uncomfortable, and per the
charter **never claims to be human** — if asked directly she is honest and
easy about what she is. Other tones (Warm/Soft, Sharp, Calm, Clinical) remain.

## 2. Fish Realtime1-Mini Thinker as the live brain

- **Runtime:** deeflect/fish-realtime-mlx rebuilt on the external drive
  (`/Volumes/Anaut/mia/fish`): `direct25bit` Thinker (13.99 GB) + a new Swift
  `fish-sidecar` executable (`studio/fish/sidecar/`). Sidecar loads the model
  once, warms audio encode/prefill/decode, keeps the 30 Gated DeltaNet states
  and KV caches warm, and speaks JSON-lines over stdin/stdout.
- **Python bridge:** `app/fish_sidecar.py` (persistent subprocess, streaming
  deltas, reset on conversation switch, stderr log, one in-flight request,
  lazy/async preload). `Engines.load()` starts the sidecar in the background;
  `/api/health` exposes `fish_available` / `fish_loaded`; `/api/fish/preload`
  warms it.
- **Live loop (`app/live.py`):** live config gains `brain` = `local` | `fish`
  | `fish_deep`. In Fish modes, after Parakeet gives the on-screen transcript
  (kept for UI/DB), `run_turn` receives the raw 16 kHz Int16 utterance audio
  and `run_fish()` sends it to the sidecar with Mia's flirty system prompt +
  memory + diary context. Fish hears the actual voice (no ASR in its path),
  streams reply text → stripped of stray `</think>` tags → clause splitter →
  Mia voice TTS. `fish_deep` enables thinking with a larger token budget and
  non-streamed delivery. If Fish is absent/busy/empty, the turn logs the
  reason and falls back to the local Qwen3 brain; the UI badge/status says
  which mind is active. Tool calls and vision stay on the local path.
- **Full duplex:** barge-in stays instant (client stops audio + cancels turn);
  Fish's own sidecar request is serialized and discarded on cancel; smart
  end-of-turn and proactive turns are unchanged. Note honestly: Fish is the
  *audio-native brain* here; VAD, barge-in and TTS playback are Mia's loop —
  we are not using Fish's demonstrator `--live` CoreAudio loop or its own ATD.
- **Memory footprint:** app process ~10.7 GB + Fish sidecar peak ~13.3–13.7 GB
  ≈ 24–25 GB on the 48 GB mini.

### Measured live behaviour (WebSocket test, recorded 16 kHz voice, no mic)

| turn | path | first audio | reply |
|---|---|---:|---|
| audio 1 (after server boot) | Fish audio-native | 3.54 s (first real turn) | "I'm doing just fine, and I'm glad to hear you missed me. How's your morning going so far?" |
| typed text | Fish | 0.82 s | "Well, if you missed me today, I bet you'd miss me even more by tonight." |
| audio 2 | Fish audio-native | **0.88 s** | "The quiet this morning felt like a soft breeze that stirred my thoughts without any noise — just enough to make me smile." |

Sidecar warm reply timings without TTS: TTFT 0.16–0.58 s, 31–66 tok/s,
peak 13.3 GB; first-ever audio request pays ~15 s Metal graph compile once
(mitigated by a startup warmup pass; the first real turn still cost ~3.5 s,
subsequent turns ~0.8–1.2 s). Server startup is ~25 s; Fish preload + warmup
is ~70–90 s in the background on the external volume.

**Bugs found and fixed during live testing:** stray `</think>`/duplicate text
leaked from non-thinking Fish generations (now stripped on both sides);
sidecar readiness was reported before warmup finished (now a real ready flag);
first-audio Metal compile was paid on the user's first turn (now warmed in
sidecar startup).

## 3. Companion app (`app/` + PWA)

- **"Mia's space" home** (`app/static/index.html`, `style.css`, `app.js`):
  midnight-rose theme, breathing orb, time-aware greeting, one-tap "Talk to
  Mia live", Flirty/Soft/Sharp/Calm pills, "What I'm thinking" diary card,
  "Voice & mind" card, recent threads, mode strip.
- **Inner life service** (`app/inner_life.py`): Qwen3 4B writes a short diary
  note from recent chats + memories every 30 min (and on demand via
  `POST /api/mia/note`), stored in SQLite `inner_life`; `GET /api/mia/home`
  returns note, mood, threads, memories. The latest note (if <18 h old) is
  offered as optional context to both local and Fish prompts — continuity,
  not a hard script.
- **Defaults & API:** new conversations default to voice `mia`, tone `flirty`;
  `/api/tts` defaults to `mia`; `/api/voices` lists Mia and Mia Instant first;
  `/api/health` reports Fish; settings expose live brain + voice preview;
  live stage has a brain picker and badge.
- **Charter alignment (`docs/mia-companion.md`):** implemented M1 voice
  identity + parts of M4 (her space + inner life) and the model interface
  needed for M2; laws respected: honesty over flattery (prompt + persona),
  own inner life (diary), no silent personality rewrite (localStorage DB,
  visible code), no explicit/romantic mode.

## 4. What is verified vs. what is not

- Verified: local TTS synthesis for both Mia voices and 4 alternative
  references; ASR/voice metrics above; Fish sidecar standalone (text + audio,
  reset, multi-turn); app `/api/voices`, `/api/tts`, `/api/mia/home`,
  `/api/health`; Fish audio-to-audio WS turns + typed turn, tag cleanup and
  local-brain fallback; home rendering in headless Chrome (1440×1000 screenshot).
- Not verified: a real microphone/ear listening check (headless Mac mini, no
  physical mic) — all WS turns used recorded `say` audio; naturalness is
  unjudged by ear; first-turn Fish latency on a cold external drive; `fish_deep`
  path timing; live barge-in with Fish mid-stream; Realtime audio from a phone
  browser. Memory is still SQLite (not yet git-tracked MemFS); persona is a
  prompt + files, not yet a versioned character bible; no proactive push
  service yet.

## Reproduce

```sh
# Fish sidecar (see studio/fish/sidecar/README.md for build)
MIA_FISH_DEBUG=1 .venv/bin/python app/server.py --port 8899
# UI: http://127.0.0.1:8899 → + New chat → Talk to Mia live
# API checks
curl -s http://127.0.0.1:8899/api/voices | python3 -m json.tool | head
curl -s http://127.0.0.1:8899/api/mia/home | python3 -m json.tool | head
```

## December 17 · internal mini

The two warm Fish replay probes reached first scheduled audio in 487
and 466 ms. Deep took 888 and 786 ms. Playback was muted. No physical
barge-in, blind winner, margin, long-session drift or cellular result
can be inferred. See [conditions](presence.md) and the [isolated test
note](mia-note-fixture.m4a).
