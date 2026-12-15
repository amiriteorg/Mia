#!/usr/bin/env python3
"""Render a studio episode script with Qwen3-TTS 1.7B Base ICL voice clones.

    .venv/bin/python studio/amphion/render_dialogue.py \
        studio/episodes/smart-home-is-dumb.json \
        --out samples/amphion-dialogue/smart-home-is-dumb.wav

Each turn is synthesized from the speaker's reference clip + transcript
(ICL), trimmed, and placed on a conversational timeline: 60 ms between a
host's own consecutive turns, 120 ms across speakers.  Uses the same talker
settings as run_david.sh v3 (1.7B Base 8-bit, temperature 0.5, ICL repetition
penalty 1.5).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

import numpy as np
import soundfile as sf

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def load_json(path: str | pathlib.Path) -> dict:
    return json.loads(pathlib.Path(path).read_text())


def trim_audio(y: np.ndarray, sr: int) -> np.ndarray:
    """Remove leading/trailing silence, keeping 20 ms margins."""
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    if y.size == 0:
        return y
    hop = max(1, int(0.02 * sr))
    frames = len(y) // hop
    if frames < 2:
        return y
    rms = np.sqrt(np.mean(y[: frames * hop].reshape(frames, hop) ** 2, axis=1) + 1e-12)
    active = np.percentile(rms, 90)
    gate = max(1e-4, 0.025 * active)
    idx = np.where(rms > gate)[0]
    if idx.size == 0:
        return y
    start = max(0, idx[0] * hop - hop)
    end = min(len(y), (idx[-1] + 1) * hop + hop)
    return y[start:end]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("episode")
    ap.add_argument("--voices", default=str(HERE / "voices.json"))
    ap.add_argument("--model", default=str(pathlib.Path.home() / ".cache/amphion-david/models/qwen3-tts-base-1.7b-8bit"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default=None, help="keep per-turn WAVs here")
    ap.add_argument("--gap", type=float, default=0.12, help="pause across speakers (s)")
    ap.add_argument("--same-gap", type=float, default=0.06, help="pause for a host's own run (s)")
    ap.add_argument("--lead", type=float, default=0.15)
    ap.add_argument("--tail", type=float, default=0.35)
    ap.add_argument("--temperature", type=float, default=0.5)
    ap.add_argument("--top-k", type=int, default=50)
    ap.add_argument("--top-p", type=float, default=0.9)
    ap.add_argument("--repetition", type=float, default=1.5)
    ap.add_argument("--seed", type=int, default=17)
    args = ap.parse_args()

    from mlx_audio.tts.utils import load_model
    import mlx.core as mx

    ep_path = pathlib.Path(args.episode).resolve()
    ep = load_json(ep_path)
    voices = load_json(args.voices)["voices"]
    turns = ep["turns"]
    for name in sorted({t["speaker"] for t in turns}):
        if name not in voices:
            raise SystemExit(f"no voice for {name!r} in {args.voices}")
    refs = {}
    for name, v in voices.items():
        base = pathlib.Path(args.voices).resolve().parent
        audio = base / v["audio"]
        text = (base / v["text"]).read_text().strip()
        refs[name] = (str(audio), text)

    print(f"loading {args.model} ...", flush=True)
    t0 = time.perf_counter()
    model = load_model(args.model)
    print(f"loaded in {time.perf_counter() - t0:.1f}s; {len(turns)} turns", flush=True)

    work = pathlib.Path(args.work) if args.work else None
    if work:
        work.mkdir(parents=True, exist_ok=True)
    sr_out = 24000
    pieces: list[np.ndarray] = [np.zeros(int(args.lead * sr_out), dtype=np.float32)]
    report = []
    mx.random.seed(args.seed)
    for i, turn in enumerate(turns):
        sp = turn["speaker"]
        ref_audio, ref_text = refs[sp]
        t1 = time.perf_counter()
        chunks = []
        for res in model.generate(
            text=turn["text"],
            ref_audio=ref_audio,
            ref_text=ref_text,
            lang_code="english",
            temperature=args.temperature,
            top_k=args.top_k,
            top_p=args.top_p,
            repetition_penalty=args.repetition,
        ):
            chunks.append(np.asarray(res.audio, dtype=np.float32).reshape(-1))
        audio = trim_audio(np.concatenate(chunks), sr_out)
        dur = len(audio) / sr_out
        gen_s = time.perf_counter() - t1
        if work:
            sf.write(work / f"{i:03d}-{sp}.wav", audio, sr_out)
        if i > 0:
            same = turns[i - 1]["speaker"] == sp
            gap = args.same_gap if same else args.gap
            pieces.append(np.zeros(int(gap * sr_out), dtype=np.float32))
        pieces.append(audio)
        nwords = len(turn["text"].split())
        report.append({"turn": i, "speaker": sp, "words": nwords, "audio_s": round(dur, 2),
                       "wps": round(nwords / dur, 2) if dur > 0 else 0, "gen_s": round(gen_s, 2)})
        print(f"  {i:02d} {sp:8} {dur:5.2f}s  {turn['text'][:60]}", flush=True)

    pieces.append(np.zeros(int(args.tail * sr_out), dtype=np.float32))
    full = np.concatenate(pieces)
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, full, sr_out, subtype="PCM_16")
    total_words = sum(r["words"] for r in report)
    print(f"wrote {out}: {len(full) / sr_out:.1f}s, {total_words} words, {total_words / (len(full) / sr_out):.2f} wps", flush=True)
    if work:
        (work / "render_report.json").write_text(json.dumps({
            "episode": str(ep_path), "model": args.model, "seed": args.seed,
            "turns": report, "duration_s": round(len(full) / sr_out, 2), "words": total_words,
        }, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
