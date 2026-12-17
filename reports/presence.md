# Mini presence · December 17, 2026

## Deployment

Verified on an M5 Pro Mac mini with the user login agent and the
restricted launcher. System sleep was disabled. The original login
attempt blocked on removable storage. Local staging verified byte
counts for 47 Cohere files and 13 Fish checkpoint files. Both original
copies remain intact. The mini now uses internal model copies, sidecar
bundles and voice references. Core startup measured 5.6 and 5.8 seconds.
Fish warms separately. The mini still depends on a logged-in session
and the checkout. The lid test and a workday remain open.

## Voice

The actual ad-hoc app registered its shortcut in accessory mode without
becoming active. Two runs of tests/orb_egress.py exercised the native
client with generated speech and muted output. Durations below run from
probe start to the first audio buffer. They do not measure key-down to
mic, first audible phoneme or real-microphone interruption.

| Turn | First run | Repeat |
|---|---:|---:|
| Initial Fish | 2,741 ms | 1,030 ms |
| Interrupted Fish | 678 ms | 571 ms |
| Warm Fish | 487 ms | 466 ms |
| Fish Deep | 888 ms | 786 ms |
| Non-loopback rows sampled | 0 of 198 | 0 of 164 |

Both runs reported three completed replies and one interruption, no
brain fallback. Initial replies exceeded one second. In the first full
suite the Pocket speech path measured 277, 396 and 428 ms. Two runs
missed the 250–310 ms reference. Sesame Turbo measured 679 and 725 ms
with 143 and 141 ms TTS. This is above the 500 ms local end-to-end
budget. Keep the warm and cold paths separate when investigating.
A human mic session, long-session drift, listening scores and winner,
Tailscale cellular RTT and physical phone time remain unmeasured.

## Room and memory

[Before](../docs/design/before.png) · [Desktop](../docs/design/after.png) ·
[Phone layout](../docs/design/phone.png). The after images use a fictional
entry. Chromium 131 and WebKit 18.2 at 1440 × 950 and 390 × 844 counted
six controls on the diary, no input fields, no horizontal overflow.
The fixture test exercised pause, editing, deletion, typed reply and
escaped archive markup. Run tests/test_room.py with Playwright 1.49.1.
In separate real loopback visits the diary was visible by 129 ms in
Chromium and 121 ms in WebKit. Each is a single unthrottled sample.
No field Web Vitals or physical iPhone result. HTML, CSS and scripts
fell from 182,297 to 25,379 uncompressed bytes excluding fonts and worker.

A private database backup preceded migration. The old fact table held
zero rows. Migration reported source 0, verified 0, missing 0. Existing
messages stayed in SQLite. An interrupted two-fact fixture verified both
imports, rebuilt the index after a fresh Git clone, picked up a hand
edit and exercised ZIP export. The private memory repository is separate
from this public source tree.

tests/probe_recall.py uses a temporary repository and a clock offset of
seven days. With a fictional cello recital and relief in memory the raw
model invented first-hand observations, even after a prompt change.
The narrow extractive path now attributes the event and relief to a note,
asks how it feels now and answers the schedule question with Studio Five.
All three scripted cases passed. This covers explicit English patterns.
It cannot guarantee grounded free-form responses or close the real
week-later gate. The six local language probes matched in a repeat run
after recognizing a colloquial denial. Pattern matches require judgment.

## Notes, permission and disclosure

The isolated [test recording](mia-note-fixture.m4a) lasted 12.56 seconds.
Local generation took 9.23 seconds. It used fictional input, a temporary
inbox and a mocked diary. No owner note or notification was generated.
Nine isolated tests covered relevance, quiet and duplicate handling,
duration, feedback, retry, pause, budgets, matched service grants,
calendar input, issue review and push payload boundaries.

Only local disk monitoring is enabled by default. No mail account,
calendar export, weather or release adapter, APNs key or service grant
was enabled. Notifications, commands and contacts were not tested
against live third parties. The iPhone app and extensions compiled and
two simulator tests passed. The Watch app and extension built for the
simulator SDK. No watchOS simulator runtime was installed.

| Observation | Result |
|---|---|
| First partial day | 0 owner notes, 0 spoken replies, 0 dismissals |
| Full silent days | No full days observed yet |
| Real Tier 1 situations resolved and reported | 0 |
| Unauthorized Tier 2 actions or banned tools executed in fixtures | 0 |
| Real spam rate, trust review and three useful exchanges | Pending |

Use tools/presence.py week and the private ledger for review. Keep raw
events, targets, transcripts, device identifiers and credentials out of
public evidence. See [network evidence](../PRIVACY.md#evidence).
