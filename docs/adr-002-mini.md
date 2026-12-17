# ADR 002 · The mini owns state

December 17, 2026. Updates the deployment and persistence assumptions
of ADR 001. Native surfaces use the local-only live protocol. The
reading room has no microphone. CallKit begins audio work on activation.
Widget thoughts are snapshots. A named background wake word is outside
this build. Shortcuts require deliberate invocation.

## Deployment and rollback

Use one owner account and a private, backed-up checkout. The default
state root is `~/Library/Application Support/Mia`. The app database and
encryption key remain under app in the checkout. Back them up together
before migration using SQLite backup and a secure key copy. No database,
voice log, secret or private memory belongs in the public repository.

For an internal-disk install, put the Cohere checkpoint under
`models/cohere-transcribe-2.0` in the private state root. Put the
Fish checkpoint in `models/direct25bit`, the sidecar and its runtime
bundles in `models/bin`, and the two licensed local Sesame reference
clips in `models/prompts`. These paths override removable model locations
for the restricted launcher. All other core models must also be local.
Start with `macos/install-brain.sh` after the previous instance has
stopped. The per-user agent starts at login, depends on this checkout
and does not run before login. Moving the checkout requires reinstalling
the agent. Keep sleep and network power behavior under owner control.

To roll back, first pause actions. Stop the agent with
`macos/install-brain.sh --remove`. Preserve the current private state
and database. Restore a matching previous checkout and database snapshot
in a separate directory if required. The former app cannot represent
affect, proposals or Git history. Do not mix writers from both versions.

## Private state

The memory repository has no configured remote. Entries are UTF-8
Markdown with one JSON metadata comment on the first line. Keep its ID
stable. Edit the body or affect in Her space or on disk. Existing facts
import exactly once and the startup log reports source and verified
counts. The manifest marks completion. Removing an entry removes it
from active recall. Prior versions remain in Git. Malformed files fail
index rebuilding instead of silently dropping data. The ZIP contains
current Markdown and the manifest. Transcripts, past diary entries and
private Git history are separate.

Only low disk space on the mini is observed out of the box. A source
adapter can pipe one JSON object into `.venv/bin/python tools/presence.py event`.
Required fields are kind, source, stamp (Unix seconds), summary and an
optional HTTPS link. Use observed events only. Accepted kinds are
health_failed, build_failed, release, calendar and weather_changed.
Treat the local inbox and adapter account as privileged. No network
source can write a grant through the API.

For example, `.venv/bin/python tools/presence.py watch builds build_failed --days 7`
stores an expiring interest in the builds source. Use `retire ID` to
end it, `quiet on` or `quiet off` to control manual silence, and `week`
for private daily totals. Quiet hours default to 23 through 07 local.
Use integer start and end hours in schedule.json. A dnd marker suppresses
delivery. System Focus synchronization is not assumed.

An intention alone grants no tool access. A local grants.json maps each
exact tool name to a version and an array of allowed sources. For example
the following permits only local link collection from the builds source.

```json
{"link.queue":{"version":1,"sources":["builds"]}}
```

A matching intention needs `--action link.queue`. Revoke by removing
the grant. For a stopped launchd service, service.status and service.start
must have identical source and label. Calendar reads require an explicit
calendar.read grant for calendar plus an owner-supplied calendar.json
array with start timestamps and summaries. No system calendar access
is implicit. Other integrations require their own adapters and credentials.
Network tools cannot bypass the restricted launcher. Read the
[policy](autonomy-policy.md) before granting anything.
