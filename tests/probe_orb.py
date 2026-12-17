"""Exercise the actual Mac binary, with generated input and muted playback."""
import json
from pathlib import Path
import subprocess
import tempfile
import urllib.request
import wave

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "build/Mia.app/Contents/MacOS/MiaOrb"
BASE = "http://127.0.0.1:8899/api/conversations"


def api(path, method):
    req = urllib.request.Request(BASE + path, data=b'{}' if method == 'POST' else None,
                                 method=method, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.load(res)


def exercise(root):
    audio = root / "question.aiff"
    wav = root / "question.wav"
    pcm = root / "question.pcm"
    subprocess.run(["say", "-o", audio, "What's seventeen times twenty four? Give just the answer."], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", audio, wav], check=True)
    with wave.open(str(wav), "rb") as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (16000, 1, 2)
        pcm.write_bytes(f.readframes(f.getnframes()))
    cid = api("", "POST")["id"]
    try:
        for mode in [[], ["--interrupt"], [], ["--deep"]]:
            print(mode or ["fish"], flush=True)
            result = subprocess.run([APP, "--probe", pcm, cid, *mode], timeout=100, text=True,
                                    stdout=subprocess.PIPE)
            print(result.stdout.strip(), flush=True)
            result.check_returncode()
            assert "states=thinking,speaking" in result.stdout
            assert ("interrupted=true" in result.stdout) == ("--interrupt" in mode)
            assert "resting" in result.stdout
        messages = api("/" + cid, "GET")["messages"]
        print("completed replies", sum(m["role"] == "assistant" for m in messages))
    finally:
        api("/" + cid, "DELETE")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        exercise(Path(directory))
