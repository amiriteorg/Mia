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

Hold **Control + Shift + Space** from any app, or click the menu-bar
sun and press **Hold to talk**. On first use, grant microphone access,
release and hold again. The permission callback cannot start capture.
Release the same control to finish. While holding with the pointer,
drag away or close the menu to cancel. A keyboard hold is independent.
The button shows the final ten seconds of the 40-second limit.

Hold again during playback to interrupt and speak. **Stop reply**
cancels without opening the microphone. **New conversation** starts
a separate conversation on the next press and leaves the existing
archive and shared memories intact. A slashed icon indicates a problem.
Open the menu to see the reason and check the connection, or open
Microphone settings if permission was denied. No login item is registered.

![Four states on dark and light backgrounds](../docs/design/orb-states.png)

Click the sun to see the full horizon. The menu bar shows a sun at
rest, a microphone while recording, three dots while thinking and a
waveform during playback. The light rises with your voice and settles
into the horizon while Mia thinks. Her reply widens the reflection in
time with playback. Reduce Motion freezes the scene and skips the
transition. The label and menu-bar symbol change immediately.

Compare the [earlier horizon](../docs/design/dusk.mp4) with the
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
- The only client preference is a conversation ID. Starting a new
  conversation clears this preference. The server's existing memory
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
macos/benchmark.sh
./.agents/bin/eng apple test --platform macos --workspace macos/Mia.xcworkspace --scheme MiaTests
build/Mia.app/Contents/MacOS/MiaOrb --check-shortcut
.venv/bin/python tests/orb_egress.py
```

The benchmark draws all four states offscreen and schedules silent audio
on the output device, with and without advance preparation. Times are
in milliseconds. It does not open a microphone or contact the server.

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

For the persistent mini configuration see [ADR 002](../docs/adr-002-mini.md).
The menu opens Her space, offers playback for an eligible voice note,
and keeps that note as context for the next hold within two minutes.
The agent starts the gateway on login. The visible menu accessory still
needs to be running in the user's graphical session.
