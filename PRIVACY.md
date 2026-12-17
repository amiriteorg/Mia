# Privacy Policy

## Short version

Mia is local-first. We — the people who make Mia — collect **no data**.
There is no account, no telemetry, no analytics, no crash reporting and no
usage tracking in Mia. Nothing is ever sent to us.

## What stays on your machine

Everything, by default:

- Microphone and camera input
- Audio recordings and live PCM streams
- Transcripts and chat messages
- Conversations, memories, voice clones and settings
- All model inference (speech recognition, language model, speech synthesis)

These live in a SQLite database on your computer (`app/medvoice.db`) and in
local model files under `models/`. They are never uploaded.

## The one exception: providers you configure yourself

Mia can optionally talk to third-party, OpenAI-compatible model providers
(for example Abliteration, DeepSeek, or OpenAI). This is **off by default**.

If — and only if — you add a provider and select it for a conversation:

- your chat messages for that conversation are sent to that provider;
- that provider's own privacy policy and terms apply to that data;
- audio is **not** sent to providers; speech recognition always stays local.

Provider API keys are stored encrypted (Fernet/AES) in the local database;
the encryption key never leaves your machine. Remove a provider in Settings
to delete its stored key.

## Network access

The ordinary gateway supports outbound connections for these features.

- **Web tools** you trigger (`web_search`, `web_news`, `web_fetch`, `wiki`,
  `weather`) — these query public endpoints and send only your query.
- **Model downloads** at install time from Hugging Face.
- **Configured providers**, as described above.

The ordinary launcher does not enforce network isolation. During the
Mac presence audit we also observed an unexplained HTTPS socket at
startup, before any speech. We could not determine its purpose or
contents. Offline model environment variables alone did not prevent it.

## Mac menu bar

The microphone opens only during an explicit hold of the global
shortcut or the menu’s talk control. Drag out of the button or close
the menu to cancel a pointer hold. The live input meter uses one
amplitude value from the existing capture tap. Reply preparation
starts the output engine after capture ends.
Mia sends 16 kHz audio to the local gateway and stores the conversation
ID in app preferences. The server persists transcripts in its usual
conversation database. The native client requires confirmation that
the gateway will ignore configured remote providers and disable tools
on its socket. That routing check does not constrain other processes.

For the stronger boundary use `macos/serve-local.sh`. The macOS sandbox
denies non-loopback outbound IP connections for that gateway and its
child processes. This also disables network features for other clients
of the same gateway. The sandbox profile does not restrict local IPC,
proxies running on loopback or unrelated system services.

## Access control

Mia binds to loopback and is normally exposed only inside your private
Tailscale tailnet over HTTPS. It is not a public service; the operator of the
machine controls who can reach it.

## Data deletion

Delete a conversation in the app to remove it from the database. Delete
`app/medvoice.db` to remove everything at once. Voice clones and downloaded
models live under `models/` and can be deleted the same way.

## Questions

Open an issue in the repository.

## Evidence

17 December 2026, Apple silicon. The first audit with offline model
flags but no OS network restriction **failed**. An HTTPS socket was
visible on the gateway in all 62 samples. A repeat startup showed an
external socket before speech. These observations contain no packet
contents and cannot establish what was exchanged.

After restarting via `macos/serve-local.sh`, the policy check allowed a
TCP connection to the gateway and returned EPERM for UDP connects to
reserved documentation addresses in both IP families. Then
`tests/orb_egress.py` sampled nettop for MiaOrb, the gateway PID and
fish-sidecar during four recorded turns. **74 snapshots, 70 with the
native process, 140 connected loopback rows, zero other rows.** Rows
repeat across snapshots. The listener is excluded. No microphone,
screen, destination list or payload capture was required.

This is sampled socket evidence for one build and launcher, not proof
of zero egress across other launches, OS services or devices. Short
connections can fall between samples. See [the report](reports/mac-presence.md)
for test conditions and the unresolved ordinary-launcher finding.


### Mac voice controls · 17 December 2026

A repeat of the restricted gateway probe with the new audio path and
menu controls counted 66 snapshots, all 66 with the native process,
186 loopback rows and zero other rows. Four recorded turns used muted
output. This covers the recorded client path and the sampled processes.
It does not establish physical microphone behavior or continuous
isolation. See [measurements](reports/mac-presence.md).
