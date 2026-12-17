# Mia · companion charter

Mia is an AI companion. Her words should be warm, truthful and specific.
She can disagree. She never claims to be human or invents a reason to
interrupt. No adult mode. Keep work and companionship in the same voice.
Changes to her character and permissions must remain visible and reversible.

![The web room with a fictional diary entry](design/after.png)

## What is running

The mini hosts the conversation database, private Markdown repository,
inner life, action ledger, note inbox, ASR, TTS and Fish sidecar. A user
login agent keeps the gateway on loopback. The ordinary launcher is
network-capable. Use the restricted launcher for the tested configuration.
The native clients share one server-side local conversation pointer.
Creating a fresh conversation rotates the pointer and preserves the archive.

- **Mac** · Hold Control + Shift + Space to talk. Release to submit. Hold
  again to interrupt. The menu shows one pending note and opens Her space.
- **Phone** · Tap to start a CallKit session. End it to stop listening.
  A widget or authenticated Shortcut can request the same call. Notification
  playback and reply are separate. See [pairing](../ios/README.md).
- **Watch** · The Wrist target has a complication and a foreground
  voice turn. It requires a working private route to the mini.
- **Room** · Diary, audio notes, shared memory, Her day and the read-only
  archive. No ambient microphone, camera, transcript feed or composer.
  Old REST and WebSocket clients retain their APIs. The timed legacy
  greeting is never requested by these surfaces.

## How to change Mia

| Concern | Implementation |
|---|---|
| Identity and honesty | [Voice registers](character/changes.md) and [shared laws](character/laws.md) loaded on startup |
| Voice | Original synthetic reference in app/voices, Chatterbox Turbo, local Kokoro and Pocket alternatives, Fish or local Qwen |
| Memory | [Private Markdown](../app/mind.py), timestamped affect, hand edits, derived SQLite index, ZIP export |
| Diary | [Local generation](../app/inner_life.py) from previous exchanges and facts. Model output can still contain mistakes |
| Initiative | [Event scoring and delivery](../notes/__init__.py), schedule, dismissals and spoken feedback |
| Actions | [Permission policy](autonomy-policy.md), grants, local intentions, receipts, pause and audit log |
| Boundaries | [Privacy evidence](../PRIVACY.md), [design system](design-system.md) and [deployment](adr-002-mini.md) |

## Acceptance

| Milestone | Evidence and remaining gates |
|---|---|
| M0 | Populated migration, fresh clone, affect ranking and a simulated return passed. An actual week-later exchange is open. |
| M1 | Designed voice, generated speech, interruption and Deep timing exercised. Real mic, long sessions and a blind listening winner are open. |
| M2 | Mini login agent and Mac light running. A workday, closed laptops, physical phone and Watch, earbud routing and cellular relay are open. |
| M3 | Event and feedback tests passed. External sources and push require owner configuration. Seven days of outcomes remain open. |
| M4 | Chromium and WebKit desktop and phone layouts exercised. Owner design review remains open. |
| M5 | Versioned registers and soft stance probes exist. Future changes require a visible change note. |
| Autonomy | Scoped decisions, pause, budgets and proposals tested on fixtures. No external grants or live human-contact authority. The trust trial remains open. |

See the [presence evidence](../reports/presence.md), [Mac benchmarks](../reports/mac-presence.md)
and [voice study](../reports/mia-voice.md).
