"""Read-only room plus deliberate owner controls. No general tool RPC."""

import uuid
from datetime import date
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from notes import parse


class Feedback(BaseModel):
    action: str
    text: str = ""


class Pause(BaseModel):
    paused: bool


def note_id(nid):
    try:
        return str(uuid.UUID(nid))
    except ValueError:
        raise HTTPException(404, "Unknown note")


def routes(db):
    router = APIRouter()

    @router.get("/api/room")
    def room():
        p = db.presence
        return dict(
            **p.state(),
            ready=bool(
                p.engines.tts is not None
                and (p.engines.asr_fast is not None or p.engines.asr is not None)
            ),
            diary=db.q(
                "SELECT id, text, created_at, mood FROM inner_life ORDER BY id DESC LIMIT 50"
            ),
            notes=p.notes()[:50],
            memory=db.mind.all(),
            ledger=p.ledger()[-80:],
            week=p.week(),
            proposals=[
                {k: item[k] for k in ("title", "repository", "status")}
                for f in (p.base / "proposals").glob("*.json")
                if not f.is_symlink()
                for item in [parse(f, {})]
                if item.get("status") == "ready for owner review"
            ],
            cards=[
                parse(f, {})
                for f in sorted((p.base / "links").glob("*.json"))
                if not f.is_symlink()
            ],
            archive=db.q(
                "SELECT id,title,updated_at FROM conversations WHERE EXISTS "
                "(SELECT 1 FROM messages WHERE conversation_id=conversations.id) ORDER BY updated_at DESC"
            ),
        )

    @router.get("/api/room/day/{when}")
    def ledger(when: str):
        try:
            return db.presence.ledger(date.fromisoformat(when).isoformat())
        except ValueError:
            raise HTTPException(400, "Invalid date")

    @router.get("/api/notes/{nid}/audio")
    def audio(nid: str):
        key = note_id(nid)
        path = db.presence.base / "notes" / (key + ".wav")
        if not db.presence.lookup(key) or not path.is_file() or path.is_symlink():
            raise HTTPException(404, "No recording")
        return FileResponse(
            path, media_type="audio/wav", headers={"Cache-Control": "no-store"}
        )

    @router.post("/api/notes/{nid}/feedback")
    def feedback(nid: str, body: Feedback):
        if body.action not in ("dismissed", "typed", "played"):
            raise HTTPException(400, "Unsupported feedback")
        try:
            db.presence.feedback(note_id(nid), body.action, body.text)
        except (ValueError, KeyError):
            raise HTTPException(400, "Invalid note or reply")
        return {"ok": True}

    @router.post("/api/autonomy")
    def pause(body: Pause, request: Request):
        if (
            request.headers.get("x-mia-control") != "owner"
            or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
        ):
            raise HTTPException(403, "Use the local room")
        db.presence.pause(body.paused)
        return db.presence.state()

    return router
