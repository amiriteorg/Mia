"""Private mini trust boundary. No model or HTTP interface to dispatch arbitrary tools."""

import hashlib
import json
import os
import re
import subprocess
import uuid
from pathlib import Path
from email.message import EmailMessage

from mind import atomic
from notes import parse, safe_link

# Unknown operations fail closed. No parameter is a shell expression.
TOOLS = {
    "system.uptime": (1, 0),
    "system.disk": (1, 0),
    "service.status": (1, 0),
    "service.start": (1, 1),
    "link.queue": (1, 1),
    "memory.read": (1, 0),
    "mail.list": (1, 0),
    "mail.draft": (1, 1),
    "calendar.read": (1, 0),
    "reminder.add": (1, 1),
    "github.releases": (1, 0),
    "github.runs": (1, 0),
    "github.repo": (1, 0),
    "web.search": (1, 0),
    "web.fetch": (1, 0),
    "github.issue": (1, 2),
    "mail.send": (1, 2),
}
COMMANDS = {"system.uptime": ["/usr/bin/uptime"], "system.disk": ["/bin/df", "-k", "/"]}


class Hands:
    def __init__(self, owner):
        self.owner = owner
        self.root = owner.base

    def match(self, event, now):
        result = []
        for path in (self.root / "intentions").glob("*.json"):
            if path.is_symlink():
                continue
            rule = parse(path, {})
            if rule.get("retired") or rule.get("until", 0) <= now:
                continue
            if (rule.get("source"), rule.get("kind")) == (
                event["source"],
                event["kind"],
            ):
                result.append(rule)
        return result

    def intend(self, source, kind, until, action=None):
        from notes import KINDS

        if kind not in KINDS or not re.fullmatch(r"[a-zA-Z0-9._-]{1,60}", source):
            raise ValueError("Invalid intention")
        if action and action not in TOOLS:
            raise ValueError("Unknown tool")
        key = str(uuid.uuid4())
        self.owner.log(source, "intention", kind, "created", id=key)
        atomic(
            self.root / "intentions" / (key + ".json"),
            json.dumps(dict(source=source, kind=kind, until=until, action=action)),
        )
        return key

    def retire(self, key):
        p = self.root / "intentions" / (str(uuid.UUID(key)) + ".json")
        rule = parse(p, {})
        self.owner.log(rule["source"], "intention", rule["kind"], "retired", id=key)
        atomic(p, json.dumps(dict(rule, retired=True)))

    def react(self, event, intentions, key):
        for intent in intentions:
            tool = intent.get("action")
            if not tool:
                continue
            try:
                self.dispatch(tool, event, key)
            except PermissionError:
                return "I left this alone. You can review the reason in my day when you have a minute."
            except (OSError, ValueError, subprocess.SubprocessError):
                return "I tried to follow up, but I couldn't verify the result. We can check it together when you're free."
            return {
                "link.queue": "I saved the link in your room so you can open it later when you have time.",
                "service.start": "I asked the service manager to start it. We should check the next health signal before calling it fixed.",
                "reminder.add": "I left you a local reminder in your room so you can come back to this later.",
                "mail.draft": "I prepared a local draft about this. Nothing has been sent to anyone.",
            }.get(
                tool,
                "I checked the source you asked me to watch. You can review the record in my day.",
            )
        return ""

    def dispatch(self, name, event, key):
        o = self.owner
        source = event["source"]
        version, tier = TOOLS.get(name, (0, 3))
        grant = parse(self.root / "grants.json", {}).get(name, {})

        def deny(reason):
            o.log(
                source,
                "deny",
                reason,
                "blocked",
                tool=name if version else "unknown",
                tier=tier,
            )
            raise PermissionError(reason)

        with o.lock:
            if o.paused.is_set():
                deny("paused")
            if tier >= 2:
                deny("owner approval required" if tier == 2 else "not permitted")
            if grant.get("version") != version or source not in grant.get(
                "sources", []
            ):
                deny("no current grant")
            if name == "service.start" and event["kind"] != "health_failed":
                deny("no service failure")
            if tier == 1:
                attempts = [
                    r
                    for r in o.ledger()
                    if r.get("tier") == 1 and r["decision"] == "reserve"
                ]
                if len(attempts) >= 3:
                    deny("daily budget")
                if any(r.get("event") == key for r in attempts):
                    deny("already attempted")
            o.log(
                source,
                "reserve",
                "standing intention",
                "pending",
                tier=tier,
                tool=name,
                event=key,
                version=version,
            )
        try:
            if o.paused.is_set():
                deny("paused")
            result = self._execute(name, event, grant)
        except Exception:
            o.log(
                source,
                "result",
                "operation failed",
                "failed",
                tool=name,
                tier=tier,
                event=key,
            )
            raise
        o.log(
            source,
            "result",
            "operation returned",
            "completed",
            tool=name,
            tier=tier,
            event=key,
        )
        return result

    @staticmethod
    def _run(argv):
        return subprocess.run(
            argv, capture_output=True, check=True, timeout=8, text=True
        ).stdout[:8192]

    def _execute(self, name, event, grant):
        if name in COMMANDS:
            return self._run(COMMANDS[name])
        if name.startswith("service."):
            label = grant.get("label", "")
            if (
                not re.fullmatch(r"[a-zA-Z0-9.-]{3,100}", label)
                or label == "org.amirite.mia.brain"
            ):
                raise ValueError("Invalid label")
            target = f"gui/{os.getuid()}/{label}"
            info = self._run(["/bin/launchctl", "print", target])
            if name == "service.status":
                return "running" if "state = running" in info else "not running"
            if "state = not running" not in info and "state = exited" not in info:
                raise ValueError("Service is not confirmed stopped")
            return self._run(["/bin/launchctl", "kickstart", target])
        if name == "memory.read":
            return self.owner.db.mind.all()
        if name == "calendar.read":
            return parse(self.root / "calendar.json", [])
        if name == "mail.list":
            return self._run(
                ["/opt/homebrew/bin/himalaya", "envelope", "list", "--output", "json"]
            )
        if name == "mail.draft":
            draft = EmailMessage()
            draft["Subject"] = "Follow-up"
            draft.set_content(event["summary"])
            return atomic(
                self.root / "drafts" / (str(uuid.uuid4()) + ".eml"), draft.as_bytes()
            )
        if name.startswith("github."):
            repo = grant.get("repository", "")
            if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or ".." in repo:
                raise ValueError("Invalid repository")
            suffix = {
                "github.runs": "/actions/runs",
                "github.releases": "/releases",
                "github.repo": "",
            }[name]
            return self._run(["/opt/homebrew/bin/gh", "api", "repos/" + repo + suffix])
        if name in ("web.search", "web.fetch"):
            from tools import tool_web_fetch, tool_web_search

            if name == "web.search":
                return tool_web_search(grant["query"])
            if not safe_link(grant["url"]):
                raise ValueError("Invalid URL")
            return tool_web_fetch(grant["url"])
        if name in ("link.queue", "reminder.add"):
            item = dict(title=event["summary"], created=self.owner.clock())
            if name == "link.queue":
                if not safe_link(event.get("link", "")):
                    raise ValueError("Missing link")
                item["url"] = event["link"]
            return atomic(
                self.root / "links" / (str(uuid.uuid4()) + ".json"), json.dumps(item)
            )
        raise PermissionError("No implementation")
