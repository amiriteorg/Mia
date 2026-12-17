#!/usr/bin/env python3
"""Render a "think aloud" show from a JSON script with Qwen3-TTS ICL clones.

    .venv/bin/python studio/fish/build_show.py studio/fish/deepthink-with-david.json \
        --out /tmp/deepthink-raw.wav --work /tmp/deepthink-work

Each turn is synthesized with Qwen3-TTS 1.7B Base 8-bit (ICL mode).  Per-turn
optional fields:

    speaker     Marques | Andrew | David | Inner
    text        spoken text
    ref         amphion (default) | refa | refb   -- which host reference to clone
    seed        sampling seed (default: --seed + turn index * 7)
    tone        neutral | bright | warm | deadpan | soft
    gain_db     per-line level offset in dB
    dyn         short-term dynamics expander (1.0 = off, default 1.12 for voices)
    sfx_after   buzzer | ding
    sfx_delay   seconds after line end before SFX (default 0.04)
    gap_before  overlap timeline: seconds from the previous event to this line;
                negative values start this line during the previous tail
    pause_after legacy timeline: pause after this line / its SFX
    inflect_scale  multiplies the speaker's corpus f0-span target (default 1.0).
                A line's pitch span is measured first; if it is well below the
                target, WORLD stretches its f0 contour (median and formants
                untouched) by up to inflect_max (default 1.5).  Already-
                expressive lines are left alone.
    inflect_max    cap on the automatic f0-contour boost (default 1.5)
    inflect_boost  force a fixed f0-contour boost instead of the auto target

Turns from "Inner" use Andrew's reference with a dark, low-passed, roomy
"inside the head" effect.  With `"timeline": "overlap"` at the top of the
script, turns are placed at exact times (including overlaps); otherwise the
original sequential `pause_after` timeline is used.

Per-turn raw takes are cached in --work/raw keyed by voice + ref + seed + text,
so iterating on the acting, mix or one bad line does not re-render the show.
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
VOICE_BASE = {
    "Marques": "marques",
    "Andrew": "andrew",
    "David": "david",
    "Inner": "andrew",  # Andrew narrates the inside of David's head
}
INNER_SPEAKERS = {"Inner"}
TONE_CHOICES = {"neutral", "bright", "warm", "deadpan", "soft"}
# Corpus f0 p10-p90 spans (semitones) from data/dataset/clean.jsonl: the
# inflection target for spoken lines.  A line's own span is measured first and
# WORLD only stretches the contour if it is more than ~13% below target.
CORPUS_F0_SPAN = {"Marques": 9.62, "Andrew": 7.45, "David": 9.39}
INNER_TARGET_SPAN = 6.0
STYLE_INFLECT_SCALE = {"neutral": 1.0, "bright": 1.05, "warm": 1.0, "soft": 0.92, "deadpan": 0.82}


# --------------------------------------------------------------------------- #
# text / trimming helpers
# --------------------------------------------------------------------------- #
def clean_for_tts(text: str) -> str:
    text = text.replace("**", "").replace("`", "")
    text = " ".join(text.split())
    return text.strip()


def trim_audio(y: np.ndarray, sr: int) -> np.ndarray:
    """Trim silence and stray leading clicks, keeping short margins.

    TTS takes sometimes start with a 20-30 ms click or low-level pre-noise
    followed by a pause before the first word.  Start at the first sustained
    strong speech (two consecutive 10 ms frames above 25% of normal speech
    RMS), then step back over immediately preceding low-gate frames so soft
    initial consonants survive while stray leading sounds are dropped.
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
# performance treatment: dynamics, tone, inner voice, SFX, music
# --------------------------------------------------------------------------- #
def expand(y: np.ndarray, amount: float, sr: int = SR, smooth: float = 0.04) -> np.ndarray:
    """Widen the short-term level span inside a line, without a compressor.

    Measures a 20 ms RMS envelope in dB, scales its distance from the line's
    own median by `amount`, smooths the gain curve and applies it, so stressed
    syllables lean and the rest drop while the waveform/timbre is untouched.
    """
    if amount <= 0:
        return y
    hop = max(1, int(0.02 * sr))
    n = len(y) // hop
    if n < 4:
        return y
    rms = np.sqrt((y[: n * hop].reshape(-1, hop) ** 2).mean(1) + 1e-12)
    lvl = 20.0 * np.log10(np.maximum(rms, 1e-7))
    med = float(np.median(lvl[lvl > lvl.max() - 30.0]))
    want = med + (lvl - med) * amount
    gain = 10.0 ** ((want - lvl) / 20.0)
    gain = np.clip(gain, 0.35, 2.5)
    k = max(1, int(smooth * sr / hop))
    gain = np.convolve(gain, np.ones(k) / k, mode="same")
    curve = np.repeat(gain, hop)[: len(y)]
    if len(curve) < len(y):
        curve = np.pad(curve, (0, len(y) - len(curve)), mode="edge")
    return (y * curve.astype(np.float32)).astype(np.float32)


def _band(y: np.ndarray, lo: float, hi: float, sr: int = SR, order: int = 2) -> np.ndarray:
    from scipy.signal import butter, sosfilt

    nyq = sr / 2.0
    lo = max(20.0, lo)
    hi = min(nyq * 0.96, hi)
    sos = butter(order, [lo / nyq, hi / nyq], btype="bandpass", output="sos")
    return sosfilt(sos, y).astype(np.float32)


def apply_tone(mono: np.ndarray, tone: str, sr: int = SR) -> np.ndarray:
    """Subtle spectral colour, not an effect: bright / warm / deadpan / soft."""
    if tone == "bright":
        return (mono + 0.24 * _band(mono, 2500, 6500, sr) - 0.08 * _band(mono, 50, 110, sr)).astype(np.float32)
    if tone == "warm":
        return (mono + 0.20 * _band(mono, 80, 180, sr) - 0.11 * _band(mono, 2300, 4800, sr)).astype(np.float32)
    if tone == "deadpan":
        return (mono - 0.13 * _band(mono, 2500, 6000, sr)).astype(np.float32)
    if tone == "soft":
        return (mono - 0.08 * _band(mono, 2500, 5500, sr)).astype(np.float32)
    return mono


def inflect_pitch(
    mono: np.ndarray,
    sr: int,
    target_span: float | None,
    max_boost: float = 1.5,
    fixed_boost: float | None = None,
    max_dev: float = 9.0,
) -> tuple[np.ndarray, dict]:
    """Widen (or leave alone) a line's pitch contour using WORLD.

    F0 is scaled about the line's median in semitones; spectral envelope and
    aperiodicity are untouched, so formants/voice identity stay put while the
    top-to-bottom movement of the line grows.  Already-expressive lines are
    returned untouched.  `fixed_boost` forces a specific multiplier.
    """
    if fixed_boost is not None and fixed_boost <= 1.01:
        return mono, {"f0_boost": 1.0, "f0_span_before": None, "f0_span_after": None, "f0_resynth": False}
    if len(mono) < int(0.40 * sr):
        return mono, {"f0_boost": 1.0, "f0_span_before": None, "f0_span_after": None, "f0_resynth": False}
    if target_span is None and fixed_boost is None:
        return mono, {"f0_boost": 1.0, "f0_span_before": None, "f0_span_after": None, "f0_resynth": False}
    import pyworld as pw

    f0, sp, ap = pw.wav2world(mono.astype(np.float64), sr, frame_period=5.0)
    voiced = f0 > 0
    if int(voiced.sum()) < 25:
        return mono, {"f0_boost": 1.0, "f0_span_before": None, "f0_span_after": None, "f0_resynth": False}
    med = float(np.median(f0[voiced]))
    st = 12.0 * np.log2(f0[voiced] / med)
    before = float(np.percentile(st, 90) - np.percentile(st, 10))
    if fixed_boost is not None:
        need = float(fixed_boost)
    else:
        need = float(target_span) / max(before, 1e-3)
    if need <= 1.15 and fixed_boost is None:
        return mono, {"f0_boost": 1.0, "f0_span_before": round(before, 2),
                      "f0_span_after": round(before, 2), "f0_resynth": False}
    boost = float(np.clip(need, 1.0, max_boost if fixed_boost is None else 1.7))
    if boost <= 1.01:
        return mono, {"f0_boost": 1.0, "f0_span_before": round(before, 2),
                      "f0_span_after": round(before, 2), "f0_resynth": False}
    st2 = np.clip(st, -max_dev, max_dev) * boost
    f0_new = f0.copy()
    f0_new[voiced] = med * 2.0 ** (st2 / 12.0)
    out = pw.synthesize(f0_new, sp, ap, sr, frame_period=5.0).astype(np.float32)
    if len(out) < len(mono):
        out = np.pad(out, (0, len(mono) - len(out)))
    out = out[: len(mono)]
    rms_in = float(np.sqrt(np.mean(mono.astype(np.float32) ** 2) + 1e-12))
    rms_out = float(np.sqrt(np.mean(out ** 2) + 1e-12))
    out *= np.float32(rms_in / max(rms_out, 1e-9))
    after = float(np.percentile(st2, 90) - np.percentile(st2, 10))
    return out, {"f0_boost": round(boost, 2), "f0_span_before": round(before, 2),
                 "f0_span_after": round(after, 2), "f0_resynth": True}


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
    delay = int(0.012 * sr)
    n = max(len(dry), delay + max(len(w) for w in wet))
    out = np.zeros((n, 2), dtype=np.float32)
    out[: len(dry)] += dry[:, None]
    for ch, w in enumerate(wet):
        out[delay : delay + len(w), ch] += 0.17 * w
    sos_lp = butter(2, 6200.0, btype="lowpass", fs=sr, output="sos")
    out = sosfilt(sos_lp, out, axis=0).astype(np.float32)
    return out


def make_buzzer(sr: int) -> np.ndarray:
    from scipy.signal import butter, sosfilt

    dur = 0.42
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
    wave = wave / (np.max(np.abs(wave)) + 1e-9) * 0.27
    return to_stereo(wave)


def make_ding(sr: int) -> np.ndarray:
    dur = 0.72
    t = np.arange(int(dur * sr)) / sr
    partials = [(1046.5, 1.0, 0.26), (1568.0, 0.55, 0.19), (2093.0, 0.32, 0.14), (3136.0, 0.16, 0.09)]
    wave = np.zeros_like(t)
    for f, amp, tau in partials:
        wave += amp * np.sin(2 * np.pi * f * t) * np.exp(-t / tau)
    a = int(0.003 * sr)
    wave[:a] *= np.linspace(0, 1, a)
    wave[-int(0.08 * sr):] *= np.linspace(1, 0, int(0.08 * sr))
    wave = wave / (np.max(np.abs(wave)) + 1e-9) * 0.22
    return to_stereo(wave.astype(np.float32))


def _pad_note(freq: float, n: int, sr: int, rng: np.random.Generator, pan: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / sr
    wave = np.zeros(n, dtype=np.float32)
    for detune, phase in [(-0.0015, 0.0), (0.0015, 1.7)]:
        f = freq * (1.0 + detune)
        wave += np.sin(2 * np.pi * f * t + phase)
        wave += 0.22 * np.sin(2 * np.pi * 2 * f * t + 0.4 + phase)
        wave += 0.07 * np.sin(2 * np.pi * 3 * f * t + 1.1 + phase)
    wave *= 1.0 + 0.07 * np.sin(2 * np.pi * 0.35 * t + rng.uniform(0, 6.28))
    left = math.sqrt((1.0 - pan) * 0.5)
    right = math.sqrt((1.0 + pan) * 0.5)
    return np.stack([wave * left, wave * right], axis=1).astype(np.float32)


def make_pad(chords: list[tuple[list[float], float]], sr: int, seed: int, xfade: float = 0.28, peak: float = 0.12) -> np.ndarray:
    """Warm stereo pad moving through chords with crossfades."""
    rng = np.random.default_rng(seed)
    pieces = []
    pans = [-0.28, 0.22, -0.12, 0.3, -0.2, 0.14, 0.0]
    for freqs, dur in chords:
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
            ramp = np.linspace(0.0, 1.0, xf, dtype=np.float32)[:, None]
            out[start:pos] *= (1.0 - ramp)
            end = min(total, start + n)
            m = end - start
            out[start:end] += chord[:m] * np.linspace(0.0, 1.0, m, dtype=np.float32)[:, None]
            pos = end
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
    intro = make_pad([(c_maj9, 0.95), (f_maj9, 0.95)], sr, seed=11, peak=0.12)
    outro = make_pad([(f_maj9, 1.05), (c_maj9, 1.65)], sr, seed=12, peak=0.13)

    def bell(freq: float, dur: float = 1.0, amp: float = 0.065) -> np.ndarray:
        t = np.arange(int(dur * sr)) / sr
        w = (np.sin(2 * np.pi * freq * t) + 0.25 * np.sin(2 * np.pi * 2 * freq * t)) * np.exp(-t / 0.28)
        w[: int(0.004 * sr)] *= np.linspace(0, 1, int(0.004 * sr))
        w /= np.max(np.abs(w)) + 1e-9
        return to_stereo(w.astype(np.float32) * amp)

    intro_full = np.concatenate([intro, np.zeros((int(0.35 * sr), 2), dtype=np.float32)], axis=0)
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
# TTS
# --------------------------------------------------------------------------- #
def render_take(model, text: str, ref: tuple[str, str], seed: int) -> np.ndarray:
    import mlx.core as mx

    mx.random.seed(seed)
    words = len(text.split())
    # Long reference clips can occasionally send ICL sampling into a loop.
    # A normal take is 2-5 words/s; stop anything wildly longer than that.
    cap_s = max(12.0, words * 1.2 + 6.0)
    chunks = []
    total_s = 0.0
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
        chunk = np.asarray(res.audio, dtype=np.float32).reshape(-1)
        total_s += len(chunk) / SR
        if total_s > cap_s:
            raise RuntimeError(
                f"TTS take ran past {cap_s:.0f}s for {words} words (ref={ref[0]}); "
                "likely an ICL loop - change seed or use a shorter reference"
            )
        chunks.append(chunk)
    if not chunks:
        raise RuntimeError(f"TTS returned no audio for: {text[:60]}")
    return trim_audio(np.concatenate(chunks), SR)


def resolve_ref(speaker: str, refname: str, refs_dir: str | None) -> tuple[str, str]:
    voice = VOICE_BASE[speaker]
    if refname == "amphion":
        base = pathlib.Path(refs_dir) if refs_dir else AMPHION
        wav, txt = base / f"{voice}_ref.wav", base / f"{voice}_ref.txt"
    elif refname in ("refa", "refb"):
        base = ROOT / "data" / "refs" / voice
        wav, txt = base / f"{refname}.wav", base / f"{refname}.txt"
    else:
        raise SystemExit(f"unknown ref {refname!r} for {speaker} (use amphion, refa or refb)")
    if not wav.exists() or not txt.exists():
        raise SystemExit(f"missing reference {wav} / {txt}")
    return str(wav), txt.read_text().strip()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--out", required=True, help="raw stereo WAV output (24 kHz)")
    ap.add_argument("--work", default=None, help="working dir for cached takes, processed clips and timeline.json")
    ap.add_argument("--model", default=str(pathlib.Path.home() / ".cache/amphion-david/models/qwen3-tts-base-1.7b-8bit"))
    ap.add_argument("--refs-dir", default=None, help="directory holding the Amphion <voice>_ref.wav/.txt files")
    ap.add_argument("--seed", type=int, default=17)
    ap.add_argument("--no-music", action="store_true")
    args = ap.parse_args()

    script_path = pathlib.Path(args.script).resolve()
    show = json.loads(script_path.read_text())
    if not isinstance(show, dict) or "turns" not in show:
        raise SystemExit("script must be a JSON object with a 'turns' list")
    turns = show["turns"]
    if not turns:
        raise SystemExit("script has no turns")
    overlap_mode = show.get("timeline") == "overlap"
    world_inflect = bool(show.get("world_inflect", True))
    for i, t in enumerate(turns):
        if t.get("speaker") not in VOICE_BASE:
            raise SystemExit(f"turn {i}: unknown speaker {t.get('speaker')!r}")
        if not str(t.get("text", "")).strip():
            raise SystemExit(f"turn {i}: empty text")
        tone = t.get("tone", "neutral")
        if tone not in TONE_CHOICES:
            raise SystemExit(f"turn {i}: unknown tone {tone!r}")
        if t.get("sfx_after") not in (None, "buzzer", "ding"):
            raise SystemExit(f"turn {i}: unknown sfx {t.get('sfx_after')!r}")

    work = pathlib.Path(args.work) if args.work else None
    raw_dir = work / "raw" if work else None
    clip_dir = work / "clips" if work else None
    for d in (raw_dir, clip_dir):
        if d:
            d.mkdir(parents=True, exist_ok=True)

    # Optional casting pass (studio/fish/cast_takes.py): selected natural takes
    # override the script's ref/seed and bypass TTS rendering here.
    cast_turns = None
    if work is not None and (work / "cast" / "selection.json").exists():
        cast_file = work / "cast" / "selection.json"
        cast = json.loads(cast_file.read_text())
        cast_turns = cast.get("turns", [])
        if len(cast_turns) != len(turns):
            raise SystemExit(f"{cast_file}: {len(cast_turns)} cast turns, script has {len(turns)}; "
                             "rerun studio/fish/cast_takes.py")
        for i, (entry, t) in enumerate(zip(cast_turns, turns)):
            if entry.get("speaker") != t["speaker"] or entry.get("text") != t["text"]:
                raise SystemExit(f"{cast_file}: turn {i} is stale (speaker/text changed); rerun cast_takes.py")
            if not (work / entry["selected"]["wav"]).exists():
                raise SystemExit(f"{cast_file}: missing selected take {entry['selected']['wav']}; rerun cast_takes.py")
        print(f"using cast selection: {cast_file} ({len(cast_turns)} turns)", flush=True)

    # Resolve only the references actually requested.
    ref_cache: dict[tuple[str, str], tuple[str, str]] = {}
    turn_ref_names = []
    for i, t in enumerate(turns):
        refname = cast_turns[i]["selected"]["ref"] if cast_turns else t.get("ref", "amphion")
        turn_ref_names.append(refname)
        key = (t["speaker"], refname)
        if key not in ref_cache:
            ref_cache[key] = resolve_ref(t["speaker"], refname, args.refs_dir)

    # Cache paths + missing takes.
    seeds, texts, cache_paths, todo = [], [], {}, []
    for i, t in enumerate(turns):
        spk = t["speaker"]
        refname = turn_ref_names[i]
        text = clean_for_tts(t["text"])
        if cast_turns:
            seed = int(cast_turns[i]["selected"]["seed"])
            path = work / cast_turns[i]["selected"]["wav"]
        else:
            seed = int(t.get("seed", args.seed + i * 7))
            key = hashlib.sha1(f"{spk}|{refname}|{seed}|{text}".encode()).hexdigest()[:10]
            path = raw_dir / f"{i:02d}-{spk}-{refname}-{seed}-{key}.wav" if raw_dir else None
        seeds.append(seed)
        texts.append(text)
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

    # Render/load raw takes, then apply acting treatment (tone, dynamics, gain).
    clips: list[np.ndarray] = []
    meta: list[dict] = []
    for i, t in enumerate(turns):
        spk = t["speaker"]
        refname = turn_ref_names[i]
        seed = seeds[i]
        raw_path = cache_paths[i]
        gen_s = None
        if raw_path is not None and raw_path.exists():
            mono, sr_read = sf.read(raw_path, dtype="float32")
            if sr_read != SR:
                raise SystemExit(f"{raw_path}: sample rate {sr_read} != {SR}")
            label = "cached"
        else:
            if model is None:
                raise SystemExit(f"internal error: cache miss for turn {i} after TTS load")
            t1 = time.perf_counter()
            mono = render_take(model, texts[i], ref_cache[(spk, refname)], seed)
            gen_s = time.perf_counter() - t1
            if raw_path is not None:
                sf.write(raw_path, mono, SR, subtype="PCM_16")
            label = f"gen {gen_s:4.1f}s"
        mono = np.asarray(mono, dtype=np.float32).reshape(-1)
        default_dyn = 1.0 if spk in INNER_SPEAKERS else 1.12
        dyn = float(t.get("dyn", default_dyn))
        tone = t.get("tone", "neutral")
        gain_db = float(t.get("gain_db", 0.0))
        fixed_boost = t.get("inflect_boost")
        fixed_boost = float(fixed_boost) if fixed_boost is not None else None
        inflect_scale = float(t.get("inflect_scale", 1.0))
        inflect_off = {"f0_boost": 1.0, "f0_span_before": None, "f0_span_after": None, "f0_resynth": False}
        if spk in INNER_SPEAKERS:
            target_span = INNER_TARGET_SPAN * inflect_scale
            if world_inflect or fixed_boost is not None:
                y, f0info = inflect_pitch(mono, SR, target_span, max_boost=1.2, fixed_boost=fixed_boost)
            else:
                y, f0info = mono, dict(inflect_off)
            clip = inner_fx(y, SR, seed=seed + 1000)
        else:
            target_span = CORPUS_F0_SPAN[spk] * STYLE_INFLECT_SCALE.get(tone, 1.0) * inflect_scale
            y = expand(mono, dyn, SR) if dyn > 0 else mono
            y = apply_tone(y, tone, SR)
            if world_inflect or fixed_boost is not None:
                y, f0info = inflect_pitch(y, SR, target_span,
                                           max_boost=float(t.get("inflect_max", 1.5)),
                                           fixed_boost=fixed_boost)
            else:
                f0info = dict(inflect_off)
            clip = to_stereo(y)
        clip = fade(clip, SR, ms_in=6, ms_out=16)
        if abs(gain_db) > 1e-6:
            clip = (clip * np.float32(10.0 ** (gain_db / 20.0))).astype(np.float32)
        clips.append(clip)
        if clip_dir is not None:
            sf.write(clip_dir / f"{i:02d}-{spk}.wav", clip, SR, subtype="PCM_16")
        entry = {
            "turn": i, "speaker": spk, "text": t["text"], "ref": refname, "tone": tone,
            "gain_db": round(gain_db, 2), "dyn": round(dyn, 2), "seed": seed,
            "words": len(texts[i].split()), "audio_s": round(len(clip) / SR, 3),
            "target_f0_span": round(target_span, 2), **f0info,
        }
        if cast_turns:
            sel = cast_turns[i]["selected"]
            entry.update({
                "cast_score": sel.get("score"),
                "cast_asr": sel.get("asr"),
                "cast_identity": sel.get("identity"),
                "cast_f0_span": sel.get("f0_span"),
                "cast_candidates": len(cast_turns[i].get("candidates", [])),
            })
        meta.append(entry)
        if gen_s is not None:
            print(f"  {i:02d} {spk:7} {refname:7} {len(clip)/SR:5.2f}s  {label}  {texts[i][:52]}", flush=True)

    boosted = [m for m in meta if m.get("f0_resynth")]
    if boosted:
        print(f"inflection: WORLD contour boosted on {len(boosted)}/{len(meta)} turns "
              f"(mean boost {sum(m['f0_boost'] for m in boosted)/len(boosted):.2f}x, "
              f"spans {sum(m['f0_span_before'] for m in boosted)/len(boosted):.1f}->"
              f"{sum(m['f0_span_after'] for m in boosted)/len(boosted):.1f} st)", flush=True)

    intro, outro = (None, None) if args.no_music else make_music_bed(SR)
    bank = {"buzzer": make_buzzer(SR), "ding": make_ding(SR)}
    timeline: list[dict] = []

    if overlap_mode:
        # Absolute placement: gaps are from the previous event (line end, or
        # its SFX end if one fired).  Negative gap_before overlaps the tail of
        # the previous event's line or SFX.
        placements: list[tuple[float, np.ndarray, list[dict]]] = []
        if intro is not None:
            placements.append((0.0, intro, [{"kind": "intro", "start": 0.0, "end": len(intro) / SR}]))
            prev_anchor = len(intro) / SR
        else:
            prev_anchor = 0.25
        for i, (t, clip, m) in enumerate(zip(turns, clips, meta)):
            gap_before = float(t.get("gap_before", 0.30 if i == 0 else 0.14))
            start = prev_anchor + gap_before
            if start < 0:
                raise SystemExit(f"turn {i}: negative start time ({start:.3f}s); check gap_before")
            end = start + len(clip) / SR
            placements.append((start, clip, []))
            entry = dict(m)
            entry.update({"start": round(start, 3), "end": round(end, 3), "gap_before": round(gap_before, 3)})
            sfx_name = t.get("sfx_after")
            anchor = end
            if sfx_name:
                sfx = bank[sfx_name]
                delay = float(t.get("sfx_delay", 0.04))
                sfx_start = end + delay
                sfx_end = sfx_start + len(sfx) / SR
                placements.append((sfx_start, sfx, []))
                entry.update({"sfx_after": sfx_name, "sfx_start": round(sfx_start, 3), "sfx_end": round(sfx_end, 3)})
                anchor = sfx_end
            prev_anchor = anchor
            timeline.append(entry)
        last_event = prev_anchor
        outro_start = last_event + float(show.get("outro_gap", 0.40))
        if outro is not None:
            placements.append((outro_start, outro, [{"kind": "outro", "start": round(outro_start, 3), "end": round(outro_start + len(outro) / SR, 3)}]))
        total_s = max(start + len(buf) / SR for start, buf, _ in placements)
        out = np.zeros((int(math.ceil(total_s * SR)) + 8, 2), dtype=np.float32)
        for start, buf, _ in placements:
            s = int(round(start * SR))
            out[s : s + len(buf)] += buf
    else:
        out = np.zeros((0, 2), dtype=np.float32)
        if intro is not None:
            out = np.concatenate([out, intro], axis=0)
        else:
            out = np.concatenate([out, np.zeros((int(0.35 * SR), 2), dtype=np.float32)], axis=0)
        for i, (t, clip, m) in enumerate(zip(turns, clips, meta)):
            start = len(out) / SR
            out = np.concatenate([out, clip], axis=0)
            end = len(out) / SR
            entry = dict(m)
            entry.update({"start": round(start, 3), "end": round(end, 3)})
            gap = float(t.get("pause_after", 0.14))
            sfx_name = t.get("sfx_after")
            if sfx_name:
                sfx = bank[sfx_name]
                pre = 0.10
                out = np.concatenate([out, np.zeros((int(round(pre * SR)), 2), dtype=np.float32)], axis=0)
                sfx_start = len(out) / SR
                out = np.concatenate([out, sfx], axis=0)
                entry.update({"sfx_after": sfx_name, "sfx_start": round(sfx_start, 3), "sfx_end": round(len(out) / SR, 3)})
                remaining = max(0.0, gap - pre - len(sfx) / SR)
                n = int(round(remaining * SR))
                if n > 0:
                    out = np.concatenate([out, np.zeros((n, 2), dtype=np.float32)], axis=0)
            else:
                n = int(round(gap * SR))
                if n > 0:
                    out = np.concatenate([out, np.zeros((n, 2), dtype=np.float32)], axis=0)
            timeline.append(entry)
        if outro is not None:
            out = np.concatenate([out, outro], axis=0)
        else:
            out = np.concatenate([out, np.zeros((int(0.8 * SR), 2), dtype=np.float32)], axis=0)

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
            "timeline": "overlap" if overlap_mode else "sequential",
            "duration_s": round(dur, 3),
            "words": total_words,
            "turns": timeline,
        }, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
