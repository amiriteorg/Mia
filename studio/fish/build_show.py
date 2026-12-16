#!/usr/bin/env python3
"""Render a "think aloud" show from a JSON script with Qwen3-TTS ICL clones.

    .venv/bin/python studio/fish/build_show.py studio/fish/deepthink-with-david.json \
        --out /tmp/deepthink-raw.wav --work /tmp/deepthink-work

Each turn is synthesized in the speaker's Waveform clone (Qwen3-TTS 1.7B Base
8-bit, ICL mode with the Amphion references).  Turns from the "Inner" speaker
use Andrew's reference with a dark, low-passed, roomy "inside the head" effect.
Turns can trigger a synthesized game-show buzzer or ding after the line.

Per-turn raw takes are cached in --work/raw keyed by speaker + text + seed, so
iterating on the mix or one bad line does not re-render the whole show.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import sys
import time

import numpy as np
import soundfile as sf

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
AMPHION = ROOT / "studio" / "amphion"
SR = 24000
VOICES = {
    "Marques": "marques_ref",
    "Andrew": "andrew_ref",
    "David": "david_ref",
    "Inner": "andrew_ref",  # Andrew narrates the inside of David's head
}
INNER_SPEAKERS = {"Inner"}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def clean_for_tts(text: str) -> str:
    text = text.replace("**", "").replace("`", "")
    text = " ".join(text.split())
    return text.strip()


def trim_audio(y: np.ndarray, sr: int) -> np.ndarray:
    """Trim silence and stray leading clicks, keeping short margins.

    TTS takes sometimes start with a 20-30 ms click followed by a pause before
    the first word.  Start at the first sustained speech (3 active 10 ms
    frames out of 4), then step back over any immediately preceding active
    frames so soft initial consonants survive.
    """
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    if y.size == 0:
        return y
    hop = max(1, int(0.01 * sr))
    frames = len(y) // hop
    if frames < 6:
        return y
    rms = np.sqrt(np.mean(y[: frames * hop].reshape(frames, hop) ** 2, axis=1) + 1e-12)
    active_ref = float(np.percentile(rms, 90))
    low_gate = max(1e-4, 0.04 * active_ref)
    active_low = rms > low_gate
    # Find where speech really starts: two consecutive strong frames (>25% of
    # normal speech RMS).  Then step back over immediately preceding low-gate
    # frames so soft initial consonants stay, while leading clicks/breath
    # separated from speech by silence are dropped.
    onset = None
    for i in range(frames - 1):
        if rms[i] > 0.25 * active_ref and rms[i + 1] > 0.25 * active_ref:
            onset = i
            break
    if onset is None:
        for i in range(frames - 3):
            if active_low[i : i + 4].sum() >= 3:
                onset = i
                break
    if onset is None:
        idx = np.where(active_low)[0]
        if idx.size == 0:
            return y
        onset = int(idx[0])
    while onset > 0 and active_low[onset - 1]:
        onset -= 1
    last = int(np.where(active_low)[0][-1])
    start = max(0, onset * hop - hop)
    end = min(len(y), (last + 1) * hop + 2 * hop)
    return y[start:end]


def fade(y: np.ndarray, sr: int, ms_in: float = 8, ms_out: float = 18) -> np.ndarray:
    y = np.array(y, dtype=np.float32, copy=True)
    if y.ndim == 1:
        y = y[:, None]
    n_in = min(len(y), max(1, int(sr * ms_in / 1000)))
    n_out = min(len(y), max(1, int(sr * ms_out / 1000)))
    y[:n_in] *= np.linspace(0.0, 1.0, n_in, dtype=np.float32)[:, None]
    y[-n_out:] *= np.linspace(1.0, 0.0, n_out, dtype=np.float32)[:, None]
    return y


def to_stereo(mono: np.ndarray) -> np.ndarray:
    mono = np.asarray(mono, dtype=np.float32).reshape(-1, 1)
    return np.concatenate([mono, mono], axis=1)


# --------------------------------------------------------------------------- #
# "inside David's head" voice treatment
# --------------------------------------------------------------------------- #
def inner_fx(mono: np.ndarray, sr: int, seed: int = 7) -> np.ndarray:
    """Darken Andrew's voice and put it in a small, soft, wide room."""
    from scipy.signal import butter, fftconvolve, sosfilt

    rng = np.random.default_rng(seed)
    sos = butter(2, [115.0, 5200.0], btype="bandpass", fs=sr, output="sos")
    dry = sosfilt(sos, mono).astype(np.float32)

    ir_n = int(0.42 * sr)
    tt = np.arange(ir_n) / sr
    irs = []
    for _ in range(2):
        noise = rng.normal(0.0, 1.0, ir_n).astype(np.float32)
        noise = sosfilt(butter(2, 4300.0, btype="lowpass", fs=sr, output="sos"), noise).astype(np.float32)
        noise *= np.exp(-tt / 0.12).astype(np.float32)
        noise[: int(0.006 * sr)] *= np.linspace(0.0, 1.0, int(0.006 * sr), dtype=np.float32)
        noise /= math.sqrt(float(np.sum(noise ** 2)) + 1e-9)
        irs.append(noise)

    wet = [fftconvolve(dry, ir).astype(np.float32) for ir in irs]
    # tiny Haas offset keeps the inner voice close, while the reverb opens it up
    delay = int(0.012 * sr)
    n = max(len(dry), delay + max(len(w) for w in wet))
    out = np.zeros((n, 2), dtype=np.float32)
    out[: len(dry)] += dry[:, None]
    for ch, w in enumerate(wet):
        out[delay : delay + len(w), ch] += 0.17 * w
    # soften the very top end once more for an "in the head" feel
    sos_lp = butter(2, 6200.0, btype="lowpass", fs=sr, output="sos")
    out = sosfilt(sos_lp, out, axis=0).astype(np.float32)
    return out


# --------------------------------------------------------------------------- #
# synthesized SFX and music bed
# --------------------------------------------------------------------------- #
def make_buzzer(sr: int) -> np.ndarray:
    from scipy.signal import butter, sosfilt

    dur = 0.46
    t = np.arange(int(dur * sr)) / sr
    saw = lambda f: 2.0 * ((t * f) % 1.0) - 1.0
    wave = 0.55 * saw(123.0) + 0.45 * saw(131.0) + 0.35 * np.sin(2 * np.pi * 246.0 * t)
    wave = sosfilt(butter(2, 1100.0, btype="lowpass", fs=sr, output="sos"), wave).astype(np.float32)
    env = np.ones_like(wave)
    a = int(0.008 * sr)
    r = int(0.06 * sr)
    env[:a] = np.linspace(0, 1, a)
    env[-r:] = np.linspace(1, 0, r)
    wave = wave * env
    wave = wave / (np.max(np.abs(wave)) + 1e-9) * 0.34
    return to_stereo(wave)


def make_ding(sr: int) -> np.ndarray:
    dur = 0.95
    t = np.arange(int(dur * sr)) / sr
    partials = [(1046.5, 1.0, 0.30), (1568.0, 0.55, 0.22), (2093.0, 0.32, 0.16), (3136.0, 0.16, 0.10)]
    wave = np.zeros_like(t)
    for f, amp, tau in partials:
        wave += amp * np.sin(2 * np.pi * f * t) * np.exp(-t / tau)
    a = int(0.003 * sr)
    wave[:a] *= np.linspace(0, 1, a)
    wave[-int(0.08 * sr):] *= np.linspace(1, 0, int(0.08 * sr))
    wave = wave / (np.max(np.abs(wave)) + 1e-9) * 0.32
    return to_stereo(wave.astype(np.float32))


def _pad_note(freq: float, n: int, sr: int, rng: np.random.Generator, pan: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / sr
    wave = np.zeros(n, dtype=np.float32)
    for detune, phase in [(-0.0015, 0.0), (0.0015, 1.7)]:
        f = freq * (1.0 + detune)
        wave += np.sin(2 * np.pi * f * t + phase)
        wave += 0.22 * np.sin(2 * np.pi * 2 * f * t + 0.4 + phase)
        wave += 0.07 * np.sin(2 * np.pi * 3 * f * t + 1.1 + phase)
    # slow, gentle swell
    wave *= 1.0 + 0.07 * np.sin(2 * np.pi * 0.35 * t + rng.uniform(0, 6.28))
    left = math.sqrt((1.0 - pan) * 0.5)
    right = math.sqrt((1.0 + pan) * 0.5)
    return np.stack([wave * left, wave * right], axis=1).astype(np.float32)


def make_pad(chords: list[tuple[list[float], float]], sr: int, seed: int, xfade: float = 0.28, peak: float = 0.16) -> np.ndarray:
    """Warm stereo pad moving through chords with crossfades."""
    rng = np.random.default_rng(seed)
    pieces = []
    pans = [-0.28, 0.22, -0.12, 0.3, -0.2, 0.14, 0.0]
    for ci, (freqs, dur) in enumerate(chords):
        n = int(dur * sr)
        chord = np.zeros((n, 2), dtype=np.float32)
        for k, f in enumerate(freqs):
            chord += _pad_note(f, n, sr, rng, pans[k % len(pans)]) / max(1, len(freqs) ** 0.65)
        pieces.append(chord)
    xf = int(xfade * sr)
    total = int(sum(d for _, d in chords) * sr) - xf * (len(chords) - 1)
    out = np.zeros((total, 2), dtype=np.float32)
    pos = 0
    for ci, chord in enumerate(pieces):
        n = len(chord)
        if ci == 0:
            out[:n] += chord
            pos = n
        else:
            start = pos - xf
            # fade in the next chord over the previous tail
            ramp = np.linspace(0.0, 1.0, xf, dtype=np.float32)[:, None]
            out[start:pos] *= (1.0 - ramp)
            end = min(total, start + n)
            m = end - start
            out[start:end] += chord[:m] * np.linspace(0.0, 1.0, m, dtype=np.float32)[:, None]
            pos = end
    # global attack / release and level
    a = int(0.28 * sr)
    r = int(0.75 * sr)
    out[:a] *= np.linspace(0.0, 1.0, a, dtype=np.float32)[:, None]
    out[-r:] *= np.linspace(1.0, 0.0, r, dtype=np.float32)[:, None]
    out = out / (np.max(np.abs(out)) + 1e-9) * peak
    return out.astype(np.float32)


def make_music_bed(sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Intro and outro sting in C / F major."""
    c_maj9 = [130.81, 261.63, 329.63, 392.00, 493.88, 587.33]
    f_maj9 = [174.61, 220.00, 261.63, 329.63, 392.00, 523.25]
    intro = make_pad([(c_maj9, 0.95), (f_maj9, 0.95)], sr, seed=11, peak=0.15)
    outro = make_pad([(f_maj9, 1.05), (c_maj9, 1.65)], sr, seed=12, peak=0.16)
    # little bell motif over the intro and resolve at the end
    def bell(freq, dur=1.0, amp=0.09):
        t = np.arange(int(dur * sr)) / sr
        w = (np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * 2 * freq * t)) * np.exp(-t / 0.28)
        w[: int(0.004 * sr)] *= np.linspace(0, 1, int(0.004 * sr))
        w /= np.max(np.abs(w)) + 1e-9
        return to_stereo(w.astype(np.float32) * amp)

    intro_full = np.concatenate([intro, np.zeros((int(0.45 * sr), 2), dtype=np.float32)], axis=0)
    for t0, f in [(0.08, 783.99), (0.46, 1046.5), (0.84, 1318.5)]:
        b = bell(f)
        s = int(t0 * sr)
        intro_full[s : s + len(b)] += b
    outro_full = np.concatenate([outro, np.zeros((int(0.9 * sr), 2), dtype=np.float32)], axis=0)
    for t0, f in [(0.18, 1046.5), (0.64, 783.99), (1.12, 523.25)]:
        b = bell(f)
        s = int(t0 * sr)
        outro_full[s : s + len(b)] += b
    return intro_full, outro_full


# --------------------------------------------------------------------------- #
# TTS rendering
# --------------------------------------------------------------------------- #
def render_turn(model, turn: dict, ref: tuple[str, str], seed: int) -> np.ndarray:
    import mlx.core as mx

    mx.random.seed(seed)
    text = clean_for_tts(turn["text"])
    chunks = []
    for res in model.generate(
        text=text,
        ref_audio=ref[0],
        ref_text=ref[1],
        lang_code="english",
        temperature=0.5,
        top_k=50,
        top_p=0.9,
        repetition_penalty=1.5,
    ):
        chunks.append(np.asarray(res.audio, dtype=np.float32).reshape(-1))
    if not chunks:
        raise RuntimeError(f"TTS returned no audio for turn: {text[:60]}")
    return trim_audio(np.concatenate(chunks), SR)


def append_silence(out: np.ndarray, seconds: float, sr: int) -> np.ndarray:
    n = int(round(seconds * sr))
    if n <= 0:
        return out
    return np.concatenate([out, np.zeros((n, 2), dtype=np.float32)], axis=0)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--out", required=True, help="raw stereo WAV output (24 kHz)")
    ap.add_argument("--work", default=None, help="working dir for cached takes, processed clips and timeline.json")
    ap.add_argument("--model", default=str(pathlib.Path.home() / ".cache/amphion-david/models/qwen3-tts-base-1.7b-8bit"))
    ap.add_argument("--refs-dir", default=str(AMPHION), help="directory holding <voice>_ref.wav/.txt")
    ap.add_argument("--seed", type=int, default=17)
    ap.add_argument("--no-music", action="store_true")
    args = ap.parse_args()

    script_path = pathlib.Path(args.script).resolve()
    show = json.loads(script_path.read_text())
    turns = show.get("turns", show if isinstance(show, list) else [])
    if not turns:
        raise SystemExit("script has no turns")
    for i, t in enumerate(turns):
        if t["speaker"] not in VOICES:
            raise SystemExit(f"turn {i}: unknown speaker {t['speaker']!r}")
        if not str(t.get("text", "")).strip():
            raise SystemExit(f"turn {i}: empty text")

    work = pathlib.Path(args.work) if args.work else None
    raw_dir = work / "raw" if work else None
    clip_dir = work / "clips" if work else None
    for d in (raw_dir, clip_dir):
        if d:
            d.mkdir(parents=True, exist_ok=True)

    refs_dir = pathlib.Path(args.refs_dir)
    refs = {}
    for spk, base in VOICES.items():
        audio = refs_dir / f"{base}.wav"
        text = (refs_dir / f"{base}.txt").read_text().strip()
        if not audio.exists():
            raise SystemExit(f"missing reference clip {audio}")
        refs[spk] = (str(audio), text)

    # figure out which turns need the TTS model
    todo = []
    cache_paths = {}
    for i, turn in enumerate(turns):
        seed = int(turn.get("seed", args.seed + i * 7))
        key = hashlib.sha1(f"{turn['speaker']}|{seed}|{clean_for_tts(turn['text'])}".encode()).hexdigest()[:10]
        path = raw_dir / f"{i:02d}-{turn['speaker']}-{seed}-{key}.wav" if raw_dir else None
        cache_paths[i] = path
        if path is None or not path.exists():
            todo.append(i)
    model = None
    if todo:
        print(f"loading {args.model} for {len(todo)} takes ...", flush=True)
        from mlx_audio.tts.utils import load_model

        t0 = time.perf_counter()
        model = load_model(args.model)
        print(f"loaded in {time.perf_counter() - t0:.1f}s", flush=True)

    timeline = []
    cursor = 0.0
    intro, outro = (None, None) if args.no_music else make_music_bed(SR)
    out = np.zeros((0, 2), dtype=np.float32)
    if intro is not None:
        out = np.concatenate([out, intro], axis=0)
        cursor = len(out) / SR
    else:
        out = append_silence(out, 0.35, SR)
        cursor = len(out) / SR

    sfx_bank = {"buzzer": make_buzzer(SR), "ding": make_ding(SR)}
    for i, turn in enumerate(turns):
        spk = turn["speaker"]
        seed = int(turn.get("seed", args.seed + i * 7))
        text = clean_for_tts(turn["text"])
        raw_path = cache_paths[i]
        if raw_path is not None and raw_path.exists():
            mono, sr_read = sf.read(raw_path, dtype="float32")
            if sr_read != SR:
                raise SystemExit(f"{raw_path}: sample rate {sr_read} != {SR}")
            cached = True
        else:
            if model is None:
                raise SystemExit(f"internal error: cache miss for turn {i} after TTS load check")
            t1 = time.perf_counter()
            mono = render_turn(model, turn, refs[spk], seed)
            gen_s = time.perf_counter() - t1
            if raw_path is not None:
                sf.write(raw_path, mono, SR, subtype="PCM_16")
            cached = False
        mono = np.asarray(mono, dtype=np.float32).reshape(-1)
        if spk in INNER_SPEAKERS:
            clip = inner_fx(mono, SR, seed=seed + 1000)
        else:
            clip = to_stereo(mono)
        clip = fade(clip, SR, ms_in=6, ms_out=16)
        if clip_dir is not None:
            sf.write(clip_dir / f"{i:02d}-{spk}.wav", clip, SR, subtype="PCM_16")
        start_s = cursor
        out = np.concatenate([out, clip], axis=0)
        cursor = len(out) / SR
        entry = {
            "turn": i,
            "speaker": spk,
            "style": "inner" if spk in INNER_SPEAKERS else "voice",
            "text": turn["text"],
            "start": round(start_s, 3),
            "end": round(cursor, 3),
            "audio_s": round(len(clip) / SR, 3),
            "seed": seed,
            "cached": cached,
            "words": len(text.split()),
        }
        gap = float(turn.get("pause_after", 0.14))
        sfx_name = turn.get("sfx_after")
        if sfx_name:
            if sfx_name not in sfx_bank:
                raise SystemExit(f"turn {i}: unknown sfx {sfx_name!r}")
            sfx = sfx_bank[sfx_name]
            out = append_silence(out, 0.10, SR)
            sfx_start = len(out) / SR
            out = np.concatenate([out, sfx], axis=0)
            entry["sfx_after"] = sfx_name
            entry["sfx_start"] = round(sfx_start, 3)
            entry["sfx_end"] = round(len(out) / SR, 3)
            remaining = max(0.0, gap - 0.10 - len(sfx) / SR)
            out = append_silence(out, remaining, SR)
        else:
            out = append_silence(out, gap, SR)
        cursor = len(out) / SR
        timeline.append(entry)
        if not cached:
            print(f"  {i:02d} {spk:8} {len(clip)/SR:5.2f}s  gen {gen_s:4.1f}s  {text[:58]}", flush=True)
        else:
            print(f"  {i:02d} {spk:8} {len(clip)/SR:5.2f}s  cached        {text[:58]}", flush=True)

    if outro is not None:
        out = np.concatenate([out, outro], axis=0)
    else:
        out = append_silence(out, 0.8, SR)

    # master headroom (the final loudnorm pass sets the delivery level)
    out = fade(out, SR, ms_in=20, ms_out=30)
    peak = float(np.max(np.abs(out)))
    if peak > 0.97:
        out *= 0.97 / peak
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out_path, out.astype(np.float32), SR, subtype="FLOAT")
    dur = len(out) / SR
    total_words = sum(e["words"] for e in timeline)
    print(f"wrote {out_path}: {dur:.1f}s, {total_words} words, {total_words/dur:.2f} wps, raw peak {peak:.3f}", flush=True)
    if work:
        (work / "timeline.json").write_text(json.dumps({
            "title": show.get("title", ""),
            "script": str(script_path),
            "model": args.model,
            "duration_s": round(dur, 3),
            "words": total_words,
            "turns": timeline,
        }, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
