"""Routing contract for the menu bar and existing PWA."""
import json
import sys
from unittest.mock import Mock
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from fish_sidecar import FishSidecar
from live import configure_live, live_provider_id


class PresenceTests(unittest.TestCase):
    def test_cancelled_turn_cannot_leak_into_same_or_different_conversation(self):
        for next_conversation in ("a", "b"):
            with self.subTest(next_conversation=next_conversation):
                bridge = FishSidecar()
                bridge.ensure_started = Mock()
                bridge._send = Mock()
                changing = next_conversation == "b"
                rid = "3" if changing else "2"
                packets = [
                    ("1", "delta", "started"), ("1", "delta", "stale"), ("1", "done", "stale"),
                    *([("2", "done", "")] if changing else []),
                    (rid, "delta", "fresh"), (rid, "done", "fresh"),
                ]
                bridge._readline = Mock(side_effect=[
                    json.dumps({"id": key, "type": kind, "text": text})
                    for key, kind, text in packets
                ])
                first = bridge.stream_reply(conv_id="a")
                self.assertEqual(next(first), ("delta", "started"))
                first.close()
                result = list(bridge.stream_reply(conv_id=next_conversation))
                self.assertEqual(result, [("delta", "fresh"), ("done", {"text": "fresh", "stats": {}})])

    def test_existing_client(self):
        cfg = {"tools": True}
        configure_live(cfg, {"provider_id": None})
        self.assertEqual(live_provider_id(cfg, {"provider_id": "stored"}), "stored")
        configure_live(cfg, {"provider_id": "explicit"})
        self.assertEqual(live_provider_id(cfg, {"provider_id": "stored"}), "explicit")
        self.assertNotIn("local_only", cfg)
        self.assertTrue(cfg["tools"])

    def test_local_socket_cannot_inherit_or_switch_to_remote(self):
        cfg = {"provider_id": "prior", "tools": True}
        for event in [{"local_only": True},
                      {"tools": True, "provider_id": "new", "local_only": False}]:
            configure_live(cfg, event)
            self.assertIsNone(live_provider_id(cfg, {"provider_id": "stored"}))
            self.assertTrue(cfg["local_only"])
            self.assertFalse(cfg["tools"])


if __name__ == "__main__":
    unittest.main()
