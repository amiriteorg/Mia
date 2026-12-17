# Mia on iPhone

Generate the project with `xcodegen generate --spec ios/project.yml`. Open the
generated Mia project, select a team for all three targets, enable the shared
app group and push entitlement, then build the Mia scheme. No signing material
belongs in the checkout. The simulator build checks compilation only.

Connect the phone to the restricted tailnet, enter the mini's HTTPS address
on port 8443, then tap the light. The microphone begins on CallKit activation.
Speech endpointing finishes the turn. Tap again to interrupt playback and
speak. End the call using either surface. The lock-screen widget uses an
authenticated App Intent. The optional thought is a private snapshot sampled
while the app was active, refreshed on the system timeline at most twice
daily. There is no background wake-word recorder.

## Optional delivery

The gateway cannot send push over its loopback sandbox. Use a separate,
owner-enabled invocation of `tools/deliver_note.py` on the mini after signing
and pairing. No feed, model or web endpoint can enable this. In the private
Mia state directory install a restricted, app-specific APNs signing key as
`apns.p8` and a mode-600 `apns.json` with `enabled` true, `environment` set
to sandbox or production, the Apple team ID in `team`, key ID in `key` and the
private local device token in `device`. The app shows it only after enabling
notifications. Rotate the pairing if the token changes. Invoke once per minute
only while authorized. Remove the configuration to revoke.

Apple receives a device token, app identity, generic alert and opaque note ID.
The attachment extension fetches the WAV from the paired mini. Default tap
plays the note. Call Mia starts a new call linked to it. A dismissal is a
negative signal. No inline voice response. A lost relay attempt is logged
as unconfirmed and never retried automatically. The recording remains in the
room. Test the real device, Focus, relay RTT, call interruptions, lock-screen
audio, signing and notification behavior before enabling everyday use.

## Watch and Shortcuts

The Wrist scheme builds a standalone watchOS app and circular light.
The watch needs its own reachable HTTPS route to the mini. The dot
reflects only a recent reachability sample. A tap requests a foreground
voice turn. Losing focus stops capture. Direct routing from Watch to the
mini has not been demonstrated. A paired iPhone relay may be needed.

The phone provides Talk to Mia and Call Mia App Shortcuts. These are
system invocations. No custom background listener is installed. Actual
earbud and car invocation, including unlock behavior, remain unverified.
