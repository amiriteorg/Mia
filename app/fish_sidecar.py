"""Persistent Fish Realtime1-Mini Thinker sidecar (native Swift + MLX).

The sidecar is a tiny JSON-lines process around deeflect/fish-realtime-mlx's
FishRealtimeSession: it loads the 35B-A3B direct25bit checkpoint once and keeps
the 30 Gated DeltaNet states + KV caches warm across live voice turns.  Mia
writes 16 kHz mono Int16 PCM for the user's utterance (Fish hears the actual
voice, no ASR in the loop) and streams back reply text, which goes straight to
Mia's original voice TTS.

Environment overrides:
  MIA_FISH_SIDECAR   path to the fish-sidecar executable
  MIA_FISH_MODEL     path to the MLX direct25bit checkpoint directory
  MIA_FISH_LOG       sidecar stderr log path
"""
from __future__ import annotations

import base64
import json
import os
import pathlib
import queue
import subprocess
import sys
import threading
import time
from typing import Iterator, Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_SIDECAR = "/Volumes/Anaut/mia/fish/fish-realtime-mlx/.build/xcode/Build/Products/Release/fish-sidecar"
DEFAULT_MODEL = "/Volumes/Anaut/mia/fish/direct25bit"
DEFAULT_LOG = "/tmp/mia-fish-sidecar.log"


class FishUnavailable(RuntimeError):
    pass


class FishSidecar:
    """Thread-safe owner of one persistent fish-sidecar process."""

    def __init__(self, sidecar_path: Optional[str] = None, model_dir: Optional[str] = None):
        self.sidecar_path = pathlib.Path(sidecar_path or os.environ.get("MIA_FISH_SIDECAR") or DEFAULT_SIDECAR)
        self.model_dir = pathlib.Path(model_dir or os.environ.get("MIA_FISH_MODEL") or DEFAULT_MODEL)
        self.log_path = pathlib.Path(os.environ.get("MIA_FISH_LOG") or DEFAULT_LOG)
        self.proc: Optional[subprocess.Popen] = None
        self._ready = False
        self._start_lock = threading.Lock()
        self._req_lock = threading.Lock()
        self._req_id = 0
        self._conv_id: Optional[str] = None
        self.last_error: Optional[str] = None

    # -- lifecycle ----------------------------------------------------------
    def available(self) -> bool:
        return self.sidecar_path.exists() and (self.model_dir / "config.json").exists()

    def loaded(self) -> bool:
        return self._ready and self.proc is not None and self.proc.poll() is None

    def ensure_started(self, timeout: float = 180.0) -> None:
        if self.loaded():
            return
        if not self.available():
            raise FishUnavailable(
                f"fish-sidecar not installed (binary={self.sidecar_path.exists()}, "
                f"model={(self.model_dir / 'config.json').exists()})"
            )
        with self._start_lock:
            if self.loaded():
                return
            self._ready = False
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            logf = open(self.log_path, "a")
            self.proc = subprocess.Popen(
                [str(self.sidecar_path), "--model", str(self.model_dir)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=logf,
                text=True,
                bufsize=1,
                cwd="/tmp",
            )
            q: "queue.Queue[str]" = queue.Queue()

            def _read_ready():
                try:
                    q.put(self.proc.stdout.readline() if self.proc and self.proc.stdout else "")
                except Exception as e:  # noqa: BLE001
                    q.put("")
                    self.last_error = str(e)

            threading.Thread(target=_read_ready, daemon=True).start()
            try:
                line = q.get(timeout=timeout)
            except queue.Empty:
                self.stop()
                raise FishUnavailable(f"fish-sidecar did not become ready in {timeout:.0f}s (see {self.log_path})")
            try:
                msg = json.loads(line)
            except Exception:
                msg = {}
            if msg.get("type") != "ready":
                tail = ""
                try:
                    tail = self.log_path.read_text()[-400:]
                except OSError:
                    pass
                self.stop()
                raise FishUnavailable(f"fish-sidecar failed to start: {line!r} {tail}")
            self._conv_id = None
            self._ready = True

    def stop(self) -> None:
        self._ready = False
        proc, self.proc = self.proc, None
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass

    def preload_async(self) -> None:
        if self.available() and not self.loaded():
            threading.Thread(target=self._preload_safe, daemon=True).start()

    def _preload_safe(self) -> None:
        try:
            self.ensure_started()
        except Exception as e:  # noqa: BLE001
            self.last_error = str(e)

    # -- requests -----------------------------------------------------------
    def _next_id(self) -> str:
        self._req_id += 1
        return str(self._req_id)

    def reset(self, timeout: float = 15.0) -> None:
        self.ensure_started()
        with self._req_lock:
            reset_id = self._next_id()
            self._send({"id": reset_id, "action": "reset"})
            self._read_until_done(reset_id, timeout=timeout)
            self._conv_id = None

    def _send(self, obj: dict) -> None:
        if not self.loaded():
            raise FishUnavailable("fish-sidecar is not running")
        assert self.proc is not None and self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def _readline(self, timeout: float) -> str:
        """Read one protocol line with a timeout (sidecar only writes a few lines/s)."""
        if self.proc is None or self.proc.stdout is None:
            raise FishUnavailable("fish-sidecar is not running")
        q: "queue.Queue[str]" = queue.Queue()

        def _rd():
            try:
                q.put(self.proc.stdout.readline())
            except Exception:  # noqa: BLE001
                q.put("")

        threading.Thread(target=_rd, daemon=True).start()
        try:
            return q.get(timeout=timeout)
        except queue.Empty:
            raise FishUnavailable(f"fish-sidecar timed out after {timeout:.0f}s")

    @staticmethod
    def _matches(msg: dict, rid: str) -> bool:
        # Interrupting a generator leaves unread lines in the persistent pipe.
        # Only fatal process errors are unscoped in the Swift protocol.
        return msg.get("id") == rid or (msg.get("type") == "error" and "id" not in msg)

    def _read_until_done(self, rid: str, timeout: float = 120.0) -> dict:
        deadline = time.time() + timeout
        full = ""
        while True:
            if time.time() >= deadline:
                raise FishUnavailable("fish-sidecar reset timed out")
            line = self._readline(max(0.5, deadline - time.time()))
            if not line:
                self.last_error = "fish-sidecar exited"
                self.stop()
                raise FishUnavailable("fish-sidecar exited unexpectedly (see " + str(self.log_path) + ")")
            try:
                msg = json.loads(line)
            except Exception:
                continue
            if not self._matches(msg, rid):
                continue
            kind = msg.get("type")
            if kind == "delta":
                full += str(msg.get("text") or "")
            elif kind == "error":
                raise FishUnavailable(str(msg.get("error") or "fish-sidecar error"))
            elif kind == "done":
                if not full:
                    full = str(msg.get("text") or "")
                msg["text"] = full
                return msg

    def stream_reply(
        self,
        *,
        conv_id: Optional[str] = None,
        system: str = "",
        pcm16: bytes = b"",
        text: str = "",
        think: bool = False,
        max_tokens: int = 160,
        temperature: float = 0.6,
    ) -> Iterator[tuple[str, object]]:
        """Yield ('delta', str) events then ('done', {text, stats})."""
        self.ensure_started()
        with self._req_lock:
            if conv_id and self._conv_id and conv_id != self._conv_id:
                reset_id = self._next_id()
                self._send({"id": reset_id, "action": "reset"})
                self._read_until_done(reset_id, timeout=20)
            if conv_id:
                self._conv_id = conv_id
            rid = self._next_id()
            req = {
                "id": rid,
                "action": "chat",
                "system": system,
                "text": text or "",
                "audio": base64.b64encode(pcm16 or b"").decode("ascii"),
                "think": bool(think),
                "max_tokens": int(max_tokens),
                "temperature": float(temperature),
            }
            self._send(req)
            deadline = time.time() + (240.0 if think else 120.0)
            full = ""
            while True:
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise FishUnavailable("fish-sidecar reply timed out")
                line = self._readline(max(0.5, remaining))
                if not line:
                    self.last_error = "fish-sidecar exited mid-reply"
                    self.stop()
                    raise FishUnavailable("fish-sidecar exited mid-reply")
                try:
                    msg = json.loads(line)
                except Exception:
                    continue
                if not self._matches(msg, rid):
                    continue
                kind = msg.get("type")
                if kind == "delta":
                    piece = str(msg.get("text") or "")
                    if piece:
                        full += piece
                        yield "delta", piece
                elif kind == "error":
                    raise FishUnavailable(str(msg.get("error") or "fish-sidecar error"))
                elif kind == "done":
                    if not full:
                        full = str(msg.get("text") or "")
                        if full:
                            yield "delta", full
                    if os.environ.get("MIA_FISH_DEBUG"):
                        print(f"[fish] done id={rid} chars={len(full)} text={full[:100]!r} stats={msg.get('stats')}",
                              file=sys.stderr, flush=True)
                    yield "done", {"text": full, "stats": msg.get("stats") or {}}
                    return
