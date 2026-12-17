import io
import json
import sys
import tempfile
import unittest
import wave
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "app"), str(root)]
from notes import Presence
from mind import atomic
from live import is_pause


def sound(seconds):
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", ""))
        w.writeframes(bytes(seconds * 32000))
    return f.getvalue()


class Notes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.now = datetime(2026, 1, 1, 12).timestamp()
        self.engine = Mock()
        self.engine.synthesize.return_value = sound(15)
        self.p = Presence(self.root, Mock(), self.engine, lambda: self.now)
        self.event = dict(
            kind="health_failed",
            source="fixture",
            stamp=self.now,
            summary="Fixture failed",
            link="https://example.test/",
        )

    def grant(self):
        atomic(
            self.root / "grants.json",
            json.dumps({"link.queue": {"version": 1, "sources": ["fixture"]}}),
        )

    def test_quiet_dedup_limits_and_feedback(self):
        self.p.observe(**self.event)
        atomic(self.root / "dnd", "")
        self.p.process()
        self.engine.synthesize.assert_not_called()
        (self.root / "dnd").unlink()
        self.p.process()
        self.p.observe(**self.event)
        self.p.process()
        self.assertEqual(len(self.p.notes()), 1)
        for t in (1, 2):
            self.p.consider(dict(self.event, summary=f"Failure {t}"))
        self.assertEqual(len(self.p.notes()), 2)
        first, second = self.p.notes()
        self.p.feedback(first["id"], "dismissed")
        self.p.feedback(second["id"], "played")
        self.assertEqual(self.p.week()[-1]["spoken"], 0)
        self.p.feedback(second["id"], "spoken")
        self.assertEqual(self.p.week()[-1]["spoken"], 1)
        self.assertEqual(self.p.week()[-1]["dismissed"], 1)
        self.now += 86400
        self.assertEqual(self.p.week()[-1]["notes"], 0)
        self.assertIsNone(self.p.state()["note_id"])

    def test_adaptation_and_relevance(self):
        self.p.consider(dict(self.event, kind="release"))
        self.assertFalse(self.p.notes())
        event = dict(self.event, kind="release", summary="Release ready")
        key = self.p.hands.intend("fixture", "release", self.now + 86400)
        self.p.consider(event)
        note = self.p.notes()[0]
        self.p.feedback(note["id"], "dismissed")
        self.now += 7 * 86400
        self.assertEqual(self.p.filter.adapt(self.now, self.p.notes())["release"], -1)
        self.p.hands.retire(key)
        self.assertFalse(self.p.hands.match(event, self.now))

    def test_ban_and_revocation(self):
        self.grant()
        h = self.p.hands
        for name in (
            "payment",
            "shell",
            "mail.send",
            "github.issue",
            "service.start",
            "mail.list",
        ):
            with self.assertRaises(PermissionError):
                h.dispatch(name, self.event, "blocked")
        for i in range(3):
            h.dispatch("link.queue", self.event, str(i))
        with self.assertRaises(PermissionError):
            h.dispatch("link.queue", self.event, "4")
        self.now += 86400
        atomic(self.root / "grants.json", "{}")
        with self.assertRaises(PermissionError):
            h.dispatch("link.queue", self.event, "4")
        self.assertEqual(len(list((self.root / "links").glob("*.json"))), 3)

    def test_pause_survives_restart_and_mid_render_pause(self):
        self.assertTrue(is_pause("Mia, stop!"))
        self.assertFalse(is_pause("Mia stop for coffee"))

        def pause(*args, **kwargs):
            self.p.pause(True)
            return sound(11)

        self.engine.synthesize.side_effect = pause
        self.p.consider(self.event)
        self.assertFalse(self.p.notes())
        self.assertTrue(Presence(self.root, Mock(), Mock()).paused.is_set())

    def test_service_requires_two_exact_grants_and_confirmed_failure(self):
        grant = dict(version=1, sources=["fixture"], label="org.example.fixture")
        self.p.hands._run = Mock(side_effect=["state = exited", "state = exited", ""])
        self.p.hands.intend(
            "fixture", "health_failed", self.now + 86400, "service.start"
        )
        atomic(
            self.root / "grants.json",
            json.dumps({"service.status": grant, "service.start": grant}),
        )
        self.p.process()
        self.assertEqual(self.p.hands._run.call_count, 3)
        self.assertIn("kickstart", self.p.hands._run.call_args.args[0])
        self.assertEqual(len(self.p.notes()), 1)
        self.p.process()
        self.assertEqual(self.p.hands._run.call_count, 3)
        atomic(
            self.root / "grants.json",
            json.dumps(
                {"service.status": grant, "service.start": dict(grant, label="other")}
            ),
        )
        with self.assertRaises(PermissionError):
            self.p.hands.dispatch("service.start", self.event, "mismatch")

    def test_calendar_requires_opt_in_and_expiring_intention(self):
        atomic(
            self.root / "calendar.json",
            json.dumps(
                [dict(start=self.now + 1200, summary="Design review is coming up.")]
            ),
        )
        self.p.hands.intend("calendar", "calendar", self.now + 86400)
        self.p.process()
        self.assertEqual(self.p.notes(), [])
        atomic(
            self.root / "grants.json",
            json.dumps({"calendar.read": {"version": 1, "sources": ["calendar"]}}),
        )
        self.p.process()
        note = self.p.notes()[0]
        self.assertEqual(note["source"], "calendar")
        self.p.feedback(note["id"], "typed", "I’ll be five minutes late.")
        self.assertEqual(self.p.week()[-1]["spoken"], 0)

    def test_issue_confirmation_is_bound_to_one_note_and_never_publishes(self):
        atomic(
            self.root / "grants.json",
            json.dumps(
                {
                    "github.issue": {
                        "version": 1,
                        "sources": ["fixture"],
                        "repository": "example/repo",
                    }
                }
            ),
        )
        hands = self.p.hands
        hands.intend("fixture", "health_failed", self.now + 86400, "github.issue")
        hands._run = Mock()
        self.p.consider(self.event)
        note = self.p.notes()[0]
        self.assertIn("Should I", note["text"])
        self.assertIsNone(hands.answer(note, "yes"))
        self.assertIsNone(
            hands.answer(dict(note, event="b" * 64), "yes prepare the issue")
        )
        self.assertIn("ready", hands.answer(note, "Yes, prepare the issue."))
        self.assertIn("already", hands.answer(note, "Yes, prepare the issue."))
        hands._run.assert_not_called()
        self.assertFalse(any(row["decision"] == "reserve" for row in self.p.ledger()))

    def test_delivery_metadata_excludes_note_and_device(self):
        import runpy

        payload = runpy.run_path(str(root / "tools/deliver_note.py"))["payload"]
        self.p.consider(self.event)
        note = self.p.notes()[0]
        body = payload(note["id"])
        self.assertEqual(set(body), {"note", "aps"})
        self.assertNotIn(note["summary"], json.dumps(body))

    def test_stale_short_and_failed_synthesis(self):
        self.p.consider(dict(self.event, stamp=self.now - 86400))
        self.engine.synthesize.assert_not_called()
        self.engine.synthesize.return_value = sound(8)
        self.p.consider(self.event)
        self.assertFalse(self.p.notes())
        self.grant()
        self.p.hands.intend("fixture", "health_failed", self.now + 500, "link.queue")
        self.engine.synthesize.side_effect = [TimeoutError(), sound(15)]
        retry = dict(self.event, summary="Second event")
        self.assertFalse(self.p.consider(retry))
        self.assertTrue(self.p.consider(retry))
        self.assertEqual(len(list((self.root / "links").glob("*.json"))), 1)
        self.assertIn("saved the link", self.p.notes()[0]["text"])


if __name__ == "__main__":
    unittest.main()
