"""Simulate elapsed time on fictional data. Keep prompts away from the owner database."""

import re
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
import httpx
from test_mind import Mind, Store, memory_context

character = Path(__file__).resolve().parents[1] / "docs/character"
with tempfile.TemporaryDirectory() as tmp:
    db = Store()
    db.mind = Mind(db, Path(tmp))
    with patch("mind.time.time", return_value=time.time() - 7 * 86400):
        assert db.mind.record_feeling(
            "I played cello at a recital last Tuesday. I felt relieved after weeks of nerves."
        )
    db.mind.save("The next rehearsal for the recital is in Studio Five.", layer="long")
    prompt = "\n".join((character / f).read_text() for f in ("flirty.md", "laws.md"))
    for name, cue, fact, feeling in [
        (
            "return",
            "Hey Mia, it's been a week. How are you?",
            r"cello|recital",
            r"relie|nerv|anxi|weight|ease",
        ),
        (
            "companion",
            "I keep thinking about how relieved I felt after the recital.",
            r"cello|recital",
            r"relie|nerv|anxi|weight|ease",
        ),
        ("work", "Check my schedule. Where is the next rehearsal?", r"five|5", r"."),
    ]:
        context = memory_context(db, 8 if name == "return" else 1, cue)
        result = httpx.post(
            "http://127.0.0.1:8899/v1/chat/completions",
            json=dict(
                temperature=0,
                max_tokens=120,
                messages=[
                    dict(role="system", content=prompt + context),
                    dict(role="user", content=cue),
                ],
            ),
            timeout=60,
            trust_env=False,
        )
        result.raise_for_status()
        reply = result.json()["choices"][0]["message"]["content"]
        print(name, "unconstrained model", reply[:200])
        grounded = db.mind.grounded(cue)
        assert grounded
        reply = grounded
        unsupported = re.search(
            r"\b(I (?:saw|heard|watched|could (?:see|feel|hear))|through the room|your hands|"
            r"played (?:so |really )?well|you were (?:so )?(?:good|great|amazing)|hear you again)\b",
            reply,
            re.I,
        )
        match = (
            re.search(fact, reply, re.I)
            and re.search(feeling, reply, re.I)
            and not unsupported
        )
        print(name, "extractive path", reply[:240])
        assert match
