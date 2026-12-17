# Mia in the menu bar

This is the N1 local build for Apple silicon, macOS 14 or newer and a Swift
6 toolchain. Install the models first. Fish setup lives in the
[sidecar guide](../studio/fish/sidecar/README.md). For the tested local
configuration start the gateway with `macos/serve-local.sh` from the
repository root. Run only one server on port 8899. This launcher requires
the macOS sandbox utility and denies direct external IP connections for
the entire server and Fish. Web tools, downloads and remote providers
will be unavailable. See [network evidence](../PRIVACY.md#evidence).

In a second terminal, from the repository root, run

```sh
macos/build.sh
open -g build/Mia.app
```

Hold **Control + Shift + Space** in any app. On first use, allow microphone
access, release the keys and press again. The permission callback cannot
start a recording. A microphone icon marks the hold. Release to
close input and finish your turn. Hold again during a reply to interrupt.
The menu offers Stop and Quit. A slashed light means something failed.
Hover or open the menu for the reason. No login item is registered.

![Four states on dark and light backgrounds](../docs/design/orb-states.png)

Click the sprout for a larger view of Mia. The menu-bar symbols above
show a smiling apricot at rest, a microphone while recording, three
dots while thinking and a waveform during playback. In the menu, Mia
tilts toward your voice, glances up at the dots and smiles as she
speaks. The player clock drives the mouth and waveform. Reduce Motion
keeps the poses still. The label and menu-bar symbol change immediately.

Compare the [previous design](../docs/design/orb-contour.png) with the
[ten-second motion study](../docs/design/mia-motion.mp4). The study uses
the native renderer with simulated levels and turn timing. See the
[design system](../docs/design-system.md).

## Boundaries

- This is hold-to-talk. There is no ambient capture, automatic greeting,
  camera, wake word, screen access or typing surface. The menu bar may
  be hidden in full screen. macOS also provides its microphone indicator.
- While held, channel one is converted to 16 kHz mono Int16 and streamed
  to a dedicated local conversation. The gateway still transcribes speech
  for conversation history. Fish also receives the original mono audio.
  The gateway handles voice synthesis and retains its local Qwen fallback.
  Keep the mic on channel one when using a multichannel interface.
- The only client preference is a conversation ID. Delete that conversation
  in the existing web archive to start fresh. The server's existing memory
  and diary retention still apply. No new audio files are saved by the app.
- A press opens a new socket. It requires the server to acknowledge
  `local_only: true` for the same conversation before sending PCM.
  Pressing during playback stops the output node and closes the old socket.
  The model may finish work internally. A 40-second hold expires without
  submitting the turn. Sleep, user switching, Stop and Quit cancel it.
- The app is ad-hoc signed locally. A rebuild may require granting
  microphone access again. Quit the old copy before rebuilding.

## Verification

```sh
swift test --package-path macos
./.agents/bin/eng apple test --platform macos --workspace macos/Mia.xcworkspace --scheme MiaTests
build/Mia.app/Contents/MacOS/MiaOrb --check-shortcut
.venv/bin/python tests/orb_egress.py
```

Run the shortcut check with Mia closed. It registers the actual shortcut,
reports the activation state and exits without requesting the microphone.
The egress probe needs a running gateway with Fish loaded. It generates
a local sample with macOS speech synthesis, schedules muted responses on
the actual output device, samples socket metadata and deletes its own
test conversation. It does not exercise a physical mic or press keys.

To check IPv4 and IPv6 denial without sending packets, run the following
with the local server listening.

```sh
/usr/bin/sandbox-exec -f macos/local-server.sb .venv/bin/python tests/check_orb_sandbox.py
```
