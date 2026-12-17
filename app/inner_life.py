"""Mia's inner life: a small diary she writes when nobody is talking to her.

The note is generated locally (Qwen3 4B via engines.complete_short) from her
recent conversations and memories, stored in SQLite, and brought back into
conversation only when it fits.  No cloud, no hidden data source: it is her own
continuity, built from what you two actually talked about.
"""
from __future__ import annotations

import time
from datetime import datetime

STALE_SECONDS = 3 * 3600


def ensure_schema(db) -> None:
    db.x(
        "CREATE TABLE IF NOT EXISTS inner_life ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL DEFAULT 'diary', "
        "text TEXT NOT NULL, mood TEXT, created_at REAL NOT NULL)"
    )


def mood_for_hour(hour: int | None = None) -> str:
    h = datetime.now().hour if hour is None else hour
    if 5 <= h < 11:
        return "bright"
    if 11 <= h < 17:
        return "playful"
    if 17 <= h < 22:
        return "warm"
    return "cozy"


def latest_note(db) -> dict | None:
    try:
        return db.one("SELECT * FROM inner_life ORDER BY id DESC LIMIT 1")
    except Exception:  # noqa: BLE001
        return None


def _context(db) -> tuple[list[str], list[str]]:
    convs = db.q("SELECT id, title, updated_at FROM conversations WHERE title != 'New chat' ORDER BY updated_at DESC LIMIT 5")
    lines = []
    for c in convs[:3]:
        msgs = db.q(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 6", (c["id"],)
        )
        for m in reversed(msgs):
            if m["role"] == "user":
                lines.append(f"User: {str(m['content'])[:160]}")
            elif m["role"] == "assistant":
                lines.append(f"Mia: {str(m['content'])[:160]}")
    facts = [str(m["fact"])[:140] for m in db.q("SELECT fact FROM memories ORDER BY updated_at DESC LIMIT 8")]
    if hasattr(db, "presence"):
        replies = [n for n in db.presence.notes() if n.get("reply")]
        if replies:
            recent = replies[0]
            lines.append("Reply to voice note about " + recent["summary"][:100] + ": " + recent["reply"][:240])
    return lines[-8:], facts


def generate_note(db, engines, force: bool = False) -> dict:
    ensure_schema(db)
    cur = latest_note(db)
    if cur and not force and (time.time() - float(cur["created_at"])) < STALE_SECONDS:
        return cur
    lines, facts = _context(db)
    if not lines and not facts:
        return cur or {"id": None, "created_at": None, "text": "", "mood": mood_for_hour()}
    context = ""
    if lines:
        context += "Recent conversation bits:\n" + "\n".join(lines) + "\n"
    if facts:
        context += "Things you remember about them:\n- " + "\n- ".join(facts) + "\n"
    prompt = [
        {
            "role": "system",
            "content": (
                "You are Mia — warm, quick, playful, a little flirty, with your own inner life. "
                "Write one short private diary note to yourself (1-2 sentences, under 30 words, first person, present tense) "
                "that picks up one specific thing from the context — a detail, a question you're curious about, a small "
                "observation you'd like to bring up next time. Honest and specific, never generic or needy, no lists, "
                "no quotes, no emojis, no hashtags. Only use the provided evidence. Never invent an observation, "
                "an action, an emotion, or a conversation."
            ),
        },
        {"role": "user", "content": context + "\nWrite today's diary note now."},
    ]
    text = ""
    try:
        text = (engines.complete_short(prompt, max_tokens=72, temperature=0.75) or "").strip()
    except Exception:  # noqa: BLE001
        text = ""
    text = " ".join(text.replace("\n", " ").split())
    text = text.strip('"').strip("'")
    if len(text) > 240:
        text = text[:237].rsplit(" ", 1)[0] + "…"
    if not text or len(text) < 8:
        return cur or {"id":None,"created_at":None,"text":"","mood":mood_for_hour()}
    if hasattr(db,"presence"):
        if db.presence.paused.is_set():
            return cur or {"id":None,"created_at":None,"text":"","mood":mood_for_hour()}
        db.presence.log("diary","write","recent conversation or memory","local draft")
    mood = mood_for_hour()
    cur = db.x(
        "INSERT INTO inner_life (kind, text, mood, created_at) VALUES (?,?,?,?)",
        ("diary", text, mood, time.time()),
    )
    saved = db.one("SELECT * FROM inner_life WHERE id=?", (cur.lastrowid,))
    if hasattr(db,"mind"):
        db.mind.episode(text,mood,saved["created_at"])
    return saved


def context_for_prompt(db) -> str:
    note = latest_note(db)
    if not note:
        return ""
    age = time.time() - float(note["created_at"])
    if age > 18 * 3600:
        return ""
    return (
        " A private thought you had earlier, to weave in only if it fits naturally: "
        f"\"{str(note['text'])[:220]}\"."
    )


def home_payload(db, engines, force: bool = False) -> dict:
    ensure_schema(db)
    note = generate_note(db, engines, force=force)
    convs = db.q(
        "SELECT id, title, updated_at FROM conversations WHERE title != 'New chat' ORDER BY updated_at DESC LIMIT 5"
    )
    memories = db.q("SELECT fact, category FROM memories ORDER BY updated_at DESC LIMIT 6")
    return {
        "note": {"id": note["id"], "text": note["text"], "mood": note.get("mood") or mood_for_hour(), "created_at": note["created_at"]},
        "threads": [{"id": c["id"], "title": c["title"], "updated_at": c["updated_at"]} for c in convs],
        "memories": [{"fact": m["fact"], "category": m["category"]} for m in memories],
        "mood": mood_for_hour(),
    }
