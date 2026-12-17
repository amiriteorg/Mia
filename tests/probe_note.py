"""Generate an isolated fixture through the real local Mia TTS and note gate."""

import tempfile
import sys
import time
from pathlib import Path
from unittest.mock import Mock
from datetime import datetime
import httpx

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "app"), str(root)]
from notes import Presence


class Local:
    @staticmethod
    def synthesize(text, voice, language):
        response = httpx.post(
            "http://127.0.0.1:8899/api/tts",
            json=dict(text=text, voice=voice, language=language),
            timeout=120,
            trust_env=False,
        )
        response.raise_for_status()
        return response.content


with tempfile.TemporaryDirectory() as tmp:
    now = datetime(2026, 12, 17, 12, 30).timestamp()
    p = Presence(tmp, Mock(), Local(), lambda: now)
    p.hands.intend("fixture", "build_failed", now + 600)
    p.observe(
        "build_failed",
        "fixture",
        "This is a test recording. A sample build failed during the audio check.",
        now,
    )
    start = time.monotonic()
    p.process()
    notes = p.notes()
    assert len(notes) == 1 and 10 <= notes[0]["seconds"] <= 40
    print(
        "seconds",
        notes[0]["seconds"],
        "render_ms",
        round(1000 * (time.monotonic() - start)),
    )
    if "--save" in sys.argv:
        target = root / "build" / "presence2"
        target.mkdir(parents=True, exist_ok=True)
        (target / "sample.wav").write_bytes(
            (Path(tmp) / "notes" / (notes[0]["id"] + ".wav")).read_bytes()
        )
