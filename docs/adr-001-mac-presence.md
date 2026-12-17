# ADR 001 · Mac presence

Accepted for local development, 17 December 2026.

The presence brief supersedes the PWA-only client assumption for Mac.
An AppKit accessory owns a single Carbon hotkey and a status item.
The menu also accepts an explicit pointer hold. The control that starts
a recording owns its release. Dragging out or closing the menu during
a pointer hold cancels it. Closing it during a key hold leaves control
with the key. Permission callbacks cannot start either hold.
It never requires an event tap, keyboard logging, screen recording or
foreground window. Use the existing loopback live server, persona and
Fish runtime. A new socket per press isolates late turns after interruption.
Reuse just the local conversation ID. Do not copy history into the app.

Add an optional, sticky local_only flag to the live config. The gateway
must ignore remote providers and disable external tools for this socket
even if another surface later changes the conversation. Confirm the flag
in configured only for opted-in clients. The orb refuses older servers.
Legacy clients retain their original config and provider semantics.

The release is a local ad-hoc app bundle. No login item, wake word,
distribution or silent permission grant. Quit the app and revert the
change to roll back. Existing records require no migration. See the
presence report for tests and human gates.
