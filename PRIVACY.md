# Privacy Policy

## Short version

Mia is local-first. We — the people who make Mia — collect **no data**.
There is no account, no telemetry, no analytics, no crash reporting and no
usage tracking in Mia. Nothing is ever sent to us.

## What stays on your machine

The mini handles inference, recognition, synthesis and conversation
storage. Native clients stream speech over the selected connection.
The room cannot open the camera or microphone. The private state root
under Library/Application Support/Mia holds notes, ledger, intentions,
grants and a separate Git history of Markdown memories. Transcripts and
the existing diary remain in app/medvoice.db. Avoid sharing the checkout
or state directory with another user.

## Optional providers

Mia can optionally talk to third-party, OpenAI-compatible model providers
(for example Abliteration, DeepSeek, or OpenAI). This is **off by default**.

If — and only if — you add a provider and select it for a conversation:

- your chat messages for that conversation are sent to that provider;
- that provider's own privacy policy and terms apply to that data;
- audio is **not** sent to providers; speech recognition always stays local.

Provider API keys are stored encrypted (Fernet/AES) in the local database;
the encryption key never leaves your machine. The legacy provider API can remove a stored provider.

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

The tested agent binds loopback. Restrict any Tailscale Serve route
to the owner's devices. There is no independent account login.
Network access confers access to the private API, including pause and
resume. Browser origin checks and the control header do not authenticate
the owner. Do not expose this service publicly. No browser endpoint may
grant tool permissions.

## Phone and Watch

CallKit activation follows an explicit call request. The watch stops
capture when its scene becomes inactive. Pairing and timeline snapshots
use local preferences. Lock-screen thoughts are opt-in. The optional
push helper contacts Apple with an app ID, device token, generic alert
and note identifier. The notification extension downloads audio directly
from the mini. The system can retain notification attachments. No push
credential or remote feed is needed for local Mac use.

## Data removal

Removing an active memory leaves older versions in private Git history.
The room export contains current records. Removing a conversation through
the legacy API does not erase its diary summaries, derived memories,
personal backups, trace history or audio notes. The reading archive is
read-only. See the [state layout](docs/adr-002-mini.md) before retiring
the installation.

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


### Internal mini deployment · December 17

Two runs of the restricted recorded-turn probe produced 65 and 54
snapshots, 198 and 164 loopback rows, and zero other rows each. The
second run saw a native process in 51 snapshots. In a separate live
room visit, Chromium and WebKit each recorded zero non-loopback page
requests. The API returned private, no-store and rejected an unrelated
browser origin. No physical input was captured. These measurements do
not cover device calls, Tailscale relay, APNs, every process, transient
connections or external tool egress. Those checks remain open.
