"""Opt-in APNs relay. Run separately from the loopback-only voice gateway."""

import base64
import json
import os
import re
import subprocess
import sys

import uuid
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "app"), str(root)]
from mind import HOME
from notes import Presence


def encoded(value):
    data = value if isinstance(value, bytes) else json.dumps(value).encode()
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def authorization(config, now):
    key = serialization.load_pem_private_key(
        (HOME / "apns.p8").read_bytes(), password=None
    )
    body = (
        encoded(dict(alg="ES256", kid=config["key"]))
        + b"."
        + encoded(dict(iss=config["team"], iat=int(now)))
    )
    r, s = utils.decode_dss_signature(key.sign(body, ec.ECDSA(hashes.SHA256())))
    return (
        body + b"." + encoded(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
    ).decode()


def payload(nid):
    return {
        "aps": {
            "alert": {"title": "Mia", "body": "A voice note is ready."},
            "category": "NOTE",
            "mutable-content": 1,
            "interruption-level": "passive",
        },
        "note": str(uuid.UUID(nid)),
    }


def relay(p):
    cfg = p.base / "apns.json"
    if not cfg.is_file() or p.quiet() or (p.base / "paused").exists():
        return
    config = json.loads(cfg.read_text())
    if config.get("enabled") is not True:
        return
    nid = p.state()["note_id"]
    if not nid or p.lookup(nid).get("feedback"):
        return
    now = p.clock()
    if now - p.lookup(nid)["created"] > 3600:
        return
    token = config["device"]
    if not re.fullmatch(r"[a-fA-F0-9]{32,256}", token):
        raise ValueError("Invalid pairing")
    host = {
        "sandbox": "api.sandbox.push.apple.com",
        "production": "api.push.apple.com",
    }[config["environment"]]
    headers = [
        "authorization: bearer " + authorization(config, now),
        "apns-topic: org.amirite.mia",
        "apns-expiration: 0",
        "apns-push-type: alert",
        "apns-priority: 5",
        "apns-collapse-id: " + nid,
    ]
    options = {
        "url": f"https://{host}/3/device/{token}",
        "data": json.dumps(payload(nid)),
    }
    params = "".join(
        k + " = " + json.dumps(v) + "\n"
        for k, v in [*options.items(), *(("header", v) for v in headers)]
    )
    receipt = p.base / "decisions" / (nid + ".apns")
    try:
        receipt.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        return
    p.log("apns", "reserve", "owner enabled notification", nid)
    if p.quiet() or (p.base / "paused").exists():
        p.log("apns", "cancel", "quiet or paused", nid)
        return
    try:
        proc = subprocess.run(
            [
                "/usr/bin/curl",
                "-q",
                "--silent",
                "--http2",
                "--proto",
                "=https",
                "--max-time",
                "12",
                "--output",
                "/dev/null",
                "--write-out",
                "%{http_code}",
                "--config",
                "-",
            ],
            capture_output=True,
            text=True,
            input=params,
            timeout=16,
            env={},
        )
        accepted = proc.returncode == 0 and proc.stdout == "200"
    except (OSError, subprocess.TimeoutExpired):
        accepted = False
    p.log(
        "apns",
        "submit",
        "opaque identifier only",
        "accepted" if accepted else "unconfirmed",
        note=nid,
    )


if __name__ == "__main__":
    os.umask(0o077)
    relay(Presence(HOME, None, None))
