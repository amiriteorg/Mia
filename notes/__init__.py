"""A private inbox on the mini. No network listener and no unsolicited playback."""

import hashlib
import os
import io
import json
import re
import shutil
import threading
import time
import uuid
import wave
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from mind import atomic

KINDS = {
    "health_failed": 3,
    "release": 1,
    "build_failed": 2,
    "calendar": 2,
    "weather_changed": 1,
}
OUTCOMES = {"dismissed": -1, "spoken": 1, "played": 0, "typed": 0}


def day(ts):
    return datetime.fromtimestamp(ts).date().isoformat()


def parse(path, fallback):
    return json.loads(path.read_text()) if path.exists() else fallback


def safe_link(value):
    u = urlsplit(value)
    return (
        u.scheme == "https" and bool(u.hostname) and not u.username and not u.password
    )


class Interruption:
    """Learn only from explicit feedback. Neither a tap nor silence counts as a reply."""

    def __init__(self, base):
        self.base = base

    def adapt(self, now, notes):
        path = self.base / "weights.json"
        last = parse(path, {})
        if last.get("next", 0) > now:
            return last["bias"]
        bias = dict(last.get("bias", {}))
        for kind in KINDS:
            votes = [
                OUTCOMES.get(n.get("feedback"), 0)
                for n in notes
                if n["kind"] == kind
                and now - 7 * 86400 <= n.get("feedback_at", 0) <= now
            ]
            if votes:
                bias[kind] = min(1, max(-2, bias.get(kind, 0) + sum(votes)))
        atomic(path, json.dumps({"next": now + 7 * 86400, "bias": bias}))
        return bias

    def score(self, event, relevance, now, notes):
        return KINDS[event["kind"]] * relevance + self.adapt(now, notes).get(
            event["kind"], 0
        )


class Presence:
    def __init__(self, base, db, engines, clock=time.time):
        self.base, self.db, self.engines, self.clock = Path(base), db, engines, clock
        for folder in ("notes", "inbox", "ledger", "intentions", "decisions", "links"):
            (self.base / folder).mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.pass_lock = threading.Lock()
        self.filter = Interruption(self.base)
        self.paused = threading.Event()
        if (self.base / "paused").exists():
            self.paused.set()
        from tools import autonomy_tools

        self.hands = autonomy_tools(self)
        self.started = self.clock()
        if not (self.base / "tracking-start").exists():
            atomic(self.base / "tracking-start", str(self.started))
        self.failed_disk = False

    def log(self, source, decision, reason, outcome, **extra):
        with self.lock:
            now = self.clock()
            row = dict(
                time=now,
                source=source,
                decision=decision,
                reason=reason,
                outcome=outcome,
                **extra,
            )
            path = self.base / "ledger" / (day(now) + ".jsonl")
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())

    def ledger(self, date=None):
        path = self.base / "ledger" / ((date or day(self.clock())) + ".jsonl")
        return (
            [json.loads(line) for line in path.read_text().splitlines()]
            if path.exists()
            else []
        )

    def pause(self, value):
        marker = self.base / "paused"
        if value:
            self.paused.set()
            atomic(marker, "paused\n")
        with self.lock:
            self.log(
                "owner", "pause" if value else "resume", "explicit control", "recorded"
            )
            if not value:
                marker.unlink(missing_ok=True)
                self.paused.clear()

    def quiet(self):
        opts = parse(self.base / "schedule.json", {})
        start, end = opts.get("start", 23), opts.get("end", 7)
        hour = datetime.fromtimestamp(self.clock()).hour
        night = start <= hour < end if start < end else hour >= start or hour < end
        return night or (self.base / "dnd").exists() or opts.get("dnd", False)

    def notes(self):
        return sorted(
            [parse(p, {}) for p in (self.base / "notes").glob("*.json")],
            key=lambda n: n["created"],
            reverse=True,
        )

    def state(self):
        quiet = self.quiet()
        latest = next(
            (
                n
                for n in self.notes()
                if n.get("feedback") not in ("spoken", "dismissed", "typed")
                and day(n["created"]) == day(self.clock())
            ),
            None,
        )
        if quiet or self.paused.is_set():
            latest = None
        return dict(
            quiet=bool(quiet),
            paused=self.paused.is_set(),
            note_id=latest["id"] if latest else None,
            card=latest["summary"][:65] if latest else None,
        )

    def lookup(self, nid):
        return parse(self.base / "notes" / (str(uuid.UUID(nid)) + ".json"), None)

    def feedback(self, nid, kind, text=""):
        if kind not in OUTCOMES:
            raise ValueError("Invalid outcome")
        with self.lock:
            note = self.lookup(nid)
            if not note:
                raise KeyError(nid)
            if kind == "played" and note.get("feedback"):
                return
            if note.get("feedback") == "spoken":
                return
            note.update(feedback=kind, feedback_at=self.clock())
            if kind == "typed":
                if not text.strip():
                    raise ValueError("Empty reply")
                note["reply"] = text.strip()[:1200]
            self.log(note["source"], "feedback", note["id"], kind)
            atomic(self.base / "notes" / (nid + ".json"), json.dumps(note))

    def week(self):
        today = datetime.fromtimestamp(self.clock()).date()
        start = today - timedelta(days=6)
        since = self.base / "tracking-start"
        if not since.exists():
            atomic(since, str(self.started))
        first = datetime.fromtimestamp(float(since.read_text())).date()
        notes = self.notes()
        result = []
        for i in range(7):
            date = start + timedelta(days=i)
            batch = [n for n in notes if day(n["created"]) == str(date)]
            result.append(
                dict(
                    date=str(date),
                    observed=date >= first,
                    notes=len(batch),
                    spoken=sum(n.get("feedback") == "spoken" for n in batch),
                    dismissed=sum(n.get("feedback") == "dismissed" for n in batch),
                    unanswered=sum(
                        n.get("feedback") in (None, "played") for n in batch
                    ),
                )
            )
        return result

    def observe(self, kind, source, summary, stamp, link=""):
        if kind not in KINDS or not re.fullmatch(r"[a-zA-Z0-9._-]{1,60}", source):
            raise ValueError("Unrecognised source")
        if not summary.strip() or len(summary) > 200 or (link and not safe_link(link)):
            raise ValueError("Invalid event")
        key = hashlib.sha256(f"{source}|{kind}|{stamp}|{summary}".encode()).hexdigest()
        atomic(
            self.base / "inbox" / (key + ".json"),
            json.dumps(
                dict(kind=kind, source=source, summary=summary, stamp=stamp, link=link)
            ),
        )

    def sense(self):
        free = shutil.disk_usage(self.base).free
        low = free < 8 * 1024**3
        if low and not self.failed_disk:
            self.observe(
                "health_failed",
                "mini.disk",
                f"The mini has {free / 1024**3:.1f} gigabytes of free storage remaining.",
                self.clock(),
            )
        self.failed_disk = low
        for observe in (self.hands.observe_services, self.hands.observe_calendar):
            if self.paused.is_set():
                break
            try:
                observe(self.clock())
            except (OSError, ValueError, TypeError, KeyError):
                self.log("senses", "defer", observe.__name__, "unavailable")

    def process(self):
        if not self.pass_lock.acquire(blocking=False):
            return
        try:
            if self.paused.is_set():
                return
            self.sense()
            self.filter.adapt(self.clock(), self.notes())
            self.week()
            for path in sorted((self.base / "inbox").glob("*.json"))[:100]:
                if self.paused.is_set():
                    break
                if path.is_symlink():
                    continue
                try:
                    event = parse(path, {})
                    if self.consider(event):
                        path.unlink(missing_ok=True)
                except (KeyError, ValueError, TypeError):
                    self.log("inbox", "reject", "invalid event", "quarantined")
                    path.rename(path.with_suffix(".invalid"))
        finally:
            self.pass_lock.release()

    def consider(self, event):
        now = self.clock()
        kind, source, stamp = event["kind"], event["source"], float(event["stamp"])
        summary = " ".join(event["summary"].split())
        if (
            kind not in KINDS
            or not summary
            or len(summary) > 200
            or not re.fullmatch(r"[a-zA-Z0-9._-]{1,60}", source)
        ):
            raise ValueError("Invalid event")
        key = hashlib.sha256(f"{source}|{kind}|{stamp}|{summary}".encode()).hexdigest()
        record = self.base / "decisions" / key
        if record.exists():
            return True

        def finish(reason):
            self.log(source, "evaluate", reason, kind, event=key)
            atomic(record, reason)
            return True

        if not 0 <= now - stamp <= 12 * 3600:
            return finish("stale or future")
        if self.paused.is_set() or self.quiet():
            return False
        previous = self.notes()
        if any(n["event"] == key for n in previous):
            return finish("already delivered")
        if sum(day(n["created"]) == day(now) for n in previous) >= 2:
            return finish("daily note limit")
        matches = self.hands.match(event, now)
        # Repeated reports of one unresolved incident do not earn another interruption.
        if any(
            n["source"] == source
            and n["kind"] == kind
            and n["summary"] == summary
            and now - n["created"] < 86400
            for n in previous
        ):
            return finish("repeat incident")
        relevance = 3 if matches else (2 if source == "mini.disk" else 1)
        if self.filter.score(event, relevance, now, previous) < 3:
            return finish("low relevance")
        self.log(
            source,
            "consider",
            "matched intention" if matches else "severity",
            kind,
            event=key,
        )
        receipt = self.base / "decisions" / (key + ".action")
        if receipt.exists():
            action = receipt.read_text()
        else:
            action = self.hands.react(event, matches, key)
            atomic(receipt, action)
        when = datetime.fromtimestamp(stamp).strftime("%H:%M")
        text = f"At {when}, I picked this up from {source.replace('.', ' ')}. {summary.rstrip('.')}. "
        text += (
            action
            or "I haven't changed anything. If it's useful, we can take a look at it together when you have a minute."
        )
        if self.paused.is_set() or self.quiet():
            return False
        try:
            audio = self.engines.synthesize(text, voice="mia", language="en")
        except Exception as exc:
            self.log(source, "audio", type(exc).__name__, "deferred", event=key)
            return False
        with wave.open(io.BytesIO(audio), "rb") as wav:
            seconds = wav.getnframes() / wav.getframerate()
        if not 10 <= seconds <= 40:
            if action:
                self.log(
                    source,
                    "report",
                    "audio duration rejected",
                    "text receipt only",
                    event=key,
                )
            return finish("outside 10–40 seconds")
        with self.lock:
            if self.paused.is_set() or self.quiet():
                return False
            nid = str(uuid.uuid4())
            note = dict(
                id=nid,
                event=key,
                created=self.clock(),
                kind=kind,
                source=source,
                observed=stamp,
                summary=summary,
                text=text,
                seconds=round(seconds, 2),
            )
            if event.get("link") and safe_link(event["link"]):
                note["link"] = event["link"]
            self.log(source, "publish", "event above threshold", nid, event=key)
            atomic(self.base / "notes" / (nid + ".wav"), audio)
            atomic(self.base / "notes" / (nid + ".json"), json.dumps(note))
            self.db.x(
                "INSERT INTO inner_life(kind,text,mood,created_at) VALUES (?,?,?,?)",
                ("event", text, "attentive", self.clock()),
            )
            return finish("audio ready")
