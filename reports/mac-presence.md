# N1 · Mac menu-bar presence

17 December 2026 · Apple silicon Mac mini, macOS 27.2, Swift 6.4.4.
[Build and interaction](../macos/README.md) · [privacy evidence](../PRIVACY.md#evidence).

## What was measured

The signed local executable registered Control + Shift + Space and reported
accessory mode with no activation. The [four-state image](../docs/design/orb-states.png)
was rendered by the native drawing code. The resting menu bar has one
interactive element. Opening it exposes Stop and Quit. No desktop contents
or personal chat data were captured.

The native probe used a short macOS-generated arithmetic question converted
to 16 kHz mono. Each invocation opened a fresh connection to the same test
conversation, confirmed local routing and sent the clip in one frame.
Playback used a muted output node. Timing starts at the native probe,
includes WebSocket setup and upload, and ends when the first buffer is
scheduled. It excludes hardware input, human speech, initial model loading
and the actual acoustic onset. The server had reported Fish loaded.

| Restricted run in order | First buffer | Bytes scheduled | Outcome |
| --- | ---: | ---: | --- |
| Fish, first question | 2,994 ms | 229,888 | Drained |
| Fish, interrupt on first buffer | 649 ms | 82,944 | Stop returned at 670 ms |
| Fish, next turn | 582 ms | 299,200 | Drained |
| Fish Deep | 1,527 ms | 288,960 | Drained |

All four entered thinking and speaking, then returned to resting. Three
completed replies were in the temporary conversation before cleanup.
No fallback was reported. This is a small sample. Even the warm completed
turn exceeded 500 ms. The stop check exercises client cancellation. It
does not measure audible barge-in latency.

## Issues found

- The converter initially delivered silent samples from discrete channels.
  Explicit channel-one mapping passed generated one-, two- and eight-channel
  48 kHz input tests. The only installed input devices were virtual.
- Two regression cases reproduced stale sidecar output after a cancelled
  generator. Checking request IDs on reset and reply fixed both. An earlier
  run reported a 10 s first turn and later appeared to run Deep in 291 ms.
  Discard that run for latency comparisons because replies could be misassigned.
- A socket inspection during ordinary startup found unexplained outbound
  HTTPS even with offline model flags. The restricted launch blocked direct
  external IP connections. Its audit passed. The ordinary launch remains
  unverified. Network tools and remote providers are unavailable in the
  restricted server process.

## Checks and open gates

SwiftPM and the Xcode MiaTests scheme passed five tests. Three Python
routing and cancellation tests passed. The native shortcut check, signing
verification, OS network policy check and recorded integration probe passed.
The gateway smoke suite passed 22 checks. The existing live suite passed
with a 368 ms Pocket median and 758 ms Turbo median on the first full run.
The optional OSV scan could not resolve the pinned mlx-metal package.
There are no workflow files for actionlint.

Still open for the owner and a physical mic are permission flow, actual
key down/up while working in another app, uninterrupted focus, audible
interruption, long-session recall, VoiceOver and a full workday. No
physical input or screen capture was requested by the automated tests.
The native client is a local development build. No distribution or
login item was enabled.
