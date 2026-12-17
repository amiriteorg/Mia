"""Routing contract for the menu bar and existing PWA."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from live import configure_live, live_provider_id


class PresenceTests(unittest.TestCase):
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
