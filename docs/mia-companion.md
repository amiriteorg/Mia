# Mia companion edition — architecture & charter map

This is the working map from the *Project Mia* research and build plan
(Samantha's inner life + Joi's presence, minus Joi's sycophancy) to what is
actually in the repo as of December 17, 2026. Companion report:
`reports/mia-voice.md`.

![Mia's space](mia-home.png)

## Presence update · 17 December

The first native surface is the [Mac menu-bar orb](../macos/README.md).
Its only conversation path is a global held shortcut. The web client
described below remains the existing v1 interface pending N4.
See [state rules](design-system.md), [ADR 001](adr-001-mac-presence.md)
and [N1 evidence](../reports/mac-presence.md).

The next human gate is a workday with the shortcut and a real mic.
The memory migration and voice evaluation remain open. Subsequent
presence work is grounded audio notes, native iPhone presence and then
the web room for diary, notes and memory. The room has no composer.

## Design target

Mia is a private, local companion with **her own voice, her own inner life,
and honest continuity** — not a flattery engine, not a cloud companion that
holds your memories hostage. Voice-first on the phone, the same Mia on the Mac,
everything on your disk.

## What is built

```
┌─ SURFACES ─────────────────────────────────────────────────────────────┐
│ PWA "Mia's space" (app/static): midnight-rose home, breathing orb,     │
│ diary card, voice/mind chips, recent threads, modes, live call stage   │
├─ VOICE ────────────────────────────────────────────────────────────────┤
│ Live TTS: Mia original voice (Chatterbox-Turbo cast of the designed    │
│           synthetic reference, ~135 ms first chunk); Mia Instant      │
│           (Kokoro af_nicole/af_sky/af_bella, ~60 ms) fallback         │
│ Live brain: Fish Realtime1-Mini Thinker direct25bit via Swift sidecar  │
│             (audio-native, hears raw 16 kHz voice; barge-in and VAD   │
│             in Mia's full-duplex /ws/live loop); Local Qwen3 4B       │
│             fallback; Fish Deep option for thinking-first replies     │
│ Persona:  "flirty" default + warm/grok/calm/clinical, in server.py     │
├─ INNER LIFE ───────────────────────────────────────────────────────────┤
│ app/inner_life.py: Qwen3 4B writes short diary notes from recent       │
│ chats + memories every 30 min / on demand; SQLite inner_life table;   │
│ GET /api/mia/home returns note, mood, threads, memories; latest note  │
│ (<18 h) offered to local + Fish prompts as optional context            │
├─ MEMORY (existing) ────────────────────────────────────────────────────┤
│ SQLite memories, extracted from turns + manual add; injected into     │
│ system prompts. Next: git-tracked MemFS + affect index                │
└────────────────────────────────────────────────────────────────────────┘
```

### Key files

- `app/voices/mia_designed.wav` + `.txt` — original designed reference (synthetic; warm/flirty monologue).
- `app/engines.py` — `MIA_REF_WAV`, `voice="mia"` Turbo routing, `mia_*` Kokoro aliases, Fish bridge methods.
- `app/fish_sidecar.py` — persistent JSON-lines client for the Swift sidecar (ready flag, streaming deltas, reset, fallback errors).
- `app/live.py` — full-duplex WS loop; `brain` modes `local|fish|fish_deep`, audio-native Fish path, tag sanitising, fallback to local brain, memory + diary context.
- `app/server.py` — flirty prompt, defaults (`voice="mia"`, `tone="flirty"`), `/api/mia/home`, `/api/mia/note`, `/api/fish/preload`, voices ordering, background diary loop.
- `app/inner_life.py` — diary generation + home payload + prompt context.
- `studio/fish/sidecar/` — Swift `fish-sidecar` executable source + patched `Package.swift` + build notes.
- `app/static/*` — companion home, live brain picker, persona pills, defaults/migration, mobile styles.

## Laws → implementation

| Law | Where it shows up |
|---|---|
| Honest over flattering (Joi law) | Flirty prompt: confident, a little teasing, backs off instantly if uncomfortable; no people-pleasing; clinical facts stay honest. Diary is her own observations, not compliments. |
| Her own inner life (Samantha law) | `inner_life_loop` writes diary notes while quiet; note surfaces on the home card and is offered as optional conversational context. |
| Never claims to be human | Flirty prompt and Fish live suffix: "Never claim to be human; if asked directly, be honest and easy about what you are." |
| Memory is the user's / local | SQLite on this Mac; no cloud; Fish weights + runtime local (external volume on this machine); no account. Next step is exportable git MemFS. |
| No silent personality rewrite | Prompt + voice live in repo files; settings are local; changes visible in git. |
| No 18+/romantic modes | Flirty is tasteful, confidence-building and nonexplicit; no adult mode. |

## Milestone status

| milestone | status |
|---|---|
| M0 — She remembers | Partial: SQLite memories + diary/threads on home. Git-tracked MemFS, affect index, edit/export UI still to build. |
| M1 — She sounds like her | Done for v1: original Mia voice designed + auditioned, wired into live/API, persona default. Blind listening with the owner is still the gate. |
| M2 — Always there | Partial: companion home + PWA + Fish audio-native live brain. Wake word, push notifications, cross-surface continuity still to build. |
| M3 — She initiates | Partial: diary/inner-life service exists; scheduled proactive push/openers not yet wired to signals. |
| M4 — She has a place | First pass: opens into Mia's space (orb, what she's thinking, threads, voice/mind) instead of a blank chat. |
| M5 — She grows | Not started (visible reverting persona commits). |

## Verification on this machine

- Headless Chrome 1440×1000 home render: `docs/mia-home.png`.
- Fish live WS (recorded 16 kHz audio, no physical mic): audio 1 first audio
  3.54 s (cold first real turn), typed reply 0.82 s, audio 2 0.88 s; replies
  in Mia voice saved to `samples/mia-voice/mia-fish-live-replies.m4a`.
- Voice audits and candidate table: `reports/mia-voice.md`.
- `./.agents/bin/eng verify --profile fast` passes (syntax, JS checks, unit tests).
- Not verified by ear, by real microphone, or on a phone; `fish_deep` timing,
  long-session Fish memory and live barge-in while Fish is mid-reply need a
  session with a human at the mic.
