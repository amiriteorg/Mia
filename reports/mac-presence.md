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

## Orb motion verification · 2026-12-17

The [glass version](../docs/design/orb-glass.png) used 22-point
icons on dark and light backgrounds. Its original study rendered
180 frames at 30 fps with synthetic input and output levels.
The menu bar targets 10 fps at rest and 30 fps during a turn or with
the menu open. These are timer settings, not measured display rates.

SwiftPM and Xcode passed seven tests each, including silence, input
strength and a 25 ms level bin split across incoming packets. The
shortcut registered with the app inactive. The rebuilt app launched
as an accessory and stayed out of the foreground.

The muted Fish probe sampled the real playback clock with generated
speech. Distinct levels count quantized readings during the turn.

| Turn | First audio | Distinct levels |
| --- | ---: | ---: |
| Fish, first request | 43.947 s | 13 |
| Fish, interrupted at playback start | 1.433 s | 0 |
| Fish, next completed request | 0.832 s | 33 |
| Fish Deep | 1.579 s | 36 |

All three completed replies drove changing levels without a fallback.
The first request had a long delay. The capture does not establish
its cause. Across 231 network samples, the probe counted 610 loopback
rows and zero other rows. This run covers muted output only. The
physical mic, audible synchrony and workday gates remain open.

## Contour revision · 2026-12-17

The [contour icons](../docs/design/orb-contour.png) show the template
silhouettes against two backgrounds. The original contour study
followed one turn at 30 fps for 300 frames. Each of four states lasts
2.5 seconds, including 440 ms for the contours to change shape. The
label and small mark change at the beginning of each transition.
Timings and voice levels in the video are simulated. The playback
capture above tested the same audio path on the previous design.
Owner review and physical microphone verification are still open.

## Apricot revision · 2026-12-17

The [apricot proof](../docs/design/orb-apricot.png) shows all four
22-point symbols on both dark and light backgrounds. The microphone
appears immediately during a hold. The apricot study used the Mac
renderer with simulated levels.
It cycles through four 2.5-second states over 300 frames at 30 fps.
The face takes 380 ms to settle into each pose. Reduce Motion skips
that transition and freezes the character while preserving state changes.

This pass changes only the presentation. Physical microphone testing
and the owner’s design review remain open.

## Dusk revision · 2026-12-17

The [status item proof](../docs/design/orb-dusk.png) shows the sun,
microphone, dots and waveform on two backgrounds. The [dusk study](../docs/design/dusk.mp4)
uses the Mac renderer for 300 frames at 30 fps. Voice levels and
2.5-second turns are simulated. The label and symbol switch immediately.
The light eases into place over 640 ms unless Reduce Motion is on.

A local Swift check cycled through the four states 120 times in total,
advancing each transition by 100 ms before starting the next. At each
boundary, the incoming frame matched the outgoing elevation, radius,
brightness and reflection strength. The physical microphone and
owner review remain open.

## Rose dusk and direct voice controls · 2026-12-17

The [native study](../docs/design/mia-motion.mp4) uses simulated levels
and 300 frames at 30 fps. The menu targets 60 fps during turns and
30 fps at rest. The light settles over 520 ms, with 100 ms for the
voice reflection. Reduce Motion freezes the scenery. The
[22-point symbols](../docs/design/orb-states.png) switch immediately.

### Timing

On the same Mac, the release drawing benchmark rendered 33 frames per
state into a 616 × 572 bitmap. Excluding the first three frames of each
state left 120 timings. Median CPU-side drawing time fell from 13.18 ms
at 46f183e to 3.12 ms with the cached landscape, and p95 from 13.68 ms
to 3.19 ms. These timings exclude the compositor and display.

A separate output check scheduled 11,024 bytes of silent mono PCM at
22,050 Hz seven times per condition. Median first-buffer scheduling
took 22.73 ms starting the output engine on arrival and 9.42 ms with
it prepared. Conditions ran in that order. The latter excludes setup,
which now overlaps the server reply. Reproduce both checks with
`macos/benchmark.sh`.

### Recorded Fish turns

`tests/orb_egress.py` used generated speech, an isolated conversation
and muted playback. The client initially prepared 24 kHz. All four
turns arrived at 22,050 Hz. The final build begins with 22,050 Hz,
learns the most recent rate in memory and reconnects for a different
first packet. The rate mismatch was exercised on the earlier run.

| Final run | Start to first scheduled buffer | Output preparation | Schedule first buffer |
| --- | ---: | ---: | ---: |
| Fish | 1.625 s | 105.13 ms | 2.35 ms |
| Fish, interrupted | 0.586 s | 79.90 ms | 6.28 ms |
| Fish, next completed turn | 0.464 s | 82.11 ms | 5.41 ms |
| Fish Deep | 2.614 s | 80.17 ms | 8.76 ms |

All four used Fish. The earlier baseline after idle took 32.16 s to
first audio, then 0.790 s on a later completed standard turn. Different
warmth and reply lengths prevent attributing the difference to the
client. Cold latency remains open. See the [network sample](../PRIVACY.md).

SwiftPM and Xcode passed nine tests, including competing holds,
cancellation and stale releases. Actual pointer tracking in a native
menu, physical microphone permission and audio, VoiceOver, focus during
a real turn and owner review remain unverified.
