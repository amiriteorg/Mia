#!/usr/bin/env python3
"""Lay a quiet night bed under a voice track: real room tone + soft slow water.

    .venv/bin/python studio/fish/add_night_bed.py \
        --voice /tmp/night-voice.wav --roomtone data/atmos/roomtone.wav \
        --out /tmp/night-mix.wav

The room tone is the hosts' own recording space (looped with equal-power
crossfades); the water is low-passed brown noise with a slow swell.  Both sit
~20-25 dB under speech and fade in/out.  No synthesis touches the voice.
"""
from __future__ import annotations

import argparse
import pathlib

import numpy as np
import soundfile as sf

SR = 24000


def rms_db(x: np.ndarray) -> float:
    return 20.0 * np.log10(float(np.sqrt(np.mean(x.astype(np.float64) ** 2) + 1e-12)))


def loop_crossfade(y: np.ndarray, n: int, sr: int, xfade_s: float = 1.5) -> np.ndarray:
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    xf = int(xfade_s * sr)
    loop_len = len(y)
    out = np.zeros(n + loop_len + xf, dtype=np.float32)
    pos = 0
    first = True
    while pos < n:
        seg = y.copy()
        if not first:
            seg[:xf] *= np.linspace(0.0, 1.0, xf, dtype=np.float32)
            out[pos : pos + xf] *= np.linspace(1.0, 0.0, xf, dtype=np.float32)
        out[pos : pos + loop_len] += seg
        pos += loop_len - xf
        first = False
    return out[:n]


def make_water(n: int, sr: int, rng: np.random.Generator) -> np.ndarray:
    from scipy.signal import butter, sosfilt

    nyq = sr / 2.0
    sos = butter(2, [55.0 / nyq, 1400.0 / nyq], btype="bandpass", output="sos")
    t = np.arange(n, dtype=np.float64) / sr
    out = np.zeros((n, 2), dtype=np.float32)
    for ch in range(2):
        w = rng.normal(0.0, 1.0, n).astype(np.float64)
        brown = sosfilt(sos, w).astype(np.float32)
        swell = (0.55
                 + 0.28 * np.sin(2 * np.pi * 0.07 * t + rng.uniform(0, 6.283))
                 + 0.17 * np.sin(2 * np.pi * 0.13 * t + rng.uniform(0, 6.283))).astype(np.float32)
        out[:, ch] = brown * swell
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--roomtone", default=str(pathlib.Path(__file__).resolve().parents[2] / "data/atmos/roomtone.wav"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--tail", type=float, default=5.0, help="seconds of bed after the voice ends")
    ap.add_argument("--room-rms", type=float, default=-44.0, help="room-tone target RMS dBFS before mastering")
    ap.add_argument("--water-rms", type=float, default=-41.0, help="water target RMS dBFS before mastering")
    ap.add_argument("--fade-in", type=float, default=3.0)
    ap.add_argument("--fade-out", type=float, default=6.0)
    ap.add_argument("--seed", type=int, default=3)
    args = ap.parse_args()

    y, sr = sf.read(args.voice, dtype="float32", always_2d=True)
    if sr != SR:
        raise SystemExit(f"voice sample rate {sr} != {SR}")
    ny, nch = y.shape
    lead = y
    if nch == 1:
        lead = np.repeat(y, 2, axis=1)
    tail_n = int(args.tail * sr)
    voice = np.zeros((ny + tail_n, 2), dtype=np.float32)
    voice[:ny] = lead

    n = len(voice)
    rt, rt_sr = sf.read(args.roomtone, dtype="float32", always_2d=False)
    if rt.ndim > 1:
        rt = rt.mean(axis=1)
    if rt_sr != SR:
        raise SystemExit(f"room tone sample rate {rt_sr} != {SR}")
    room = loop_crossfade(rt, n, SR)
    room = room * np.float32(10.0 ** ((args.room_rms - rms_db(room)) / 20.0))
    room2 = np.stack([room, room], axis=1)

    rng = np.random.default_rng(args.seed)
    water = make_water(n, SR, rng)
    water = water * np.float32(10.0 ** ((args.water_rms - rms_db(water)) / 20.0))

    bed = room2 + water
    fi = min(n, int(args.fade_in * sr))
    fo = min(n, int(args.fade_out * sr))
    bed[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    bed[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]

    mix = voice + bed
    peak = float(np.max(np.abs(mix)))
    if peak > 0.97:
        mix *= np.float32(0.97 / peak)
    sf.write(args.out, mix.astype(np.float32), SR, subtype="FLOAT")
    dur = len(mix) / SR
    print(f"wrote {args.out}: {dur:.1f}s, voice {ny/SR:.1f}s + tail {args.tail:.1f}s, "
          f"bed RMS {rms_db(bed[int(2*sr):-int(3*sr)]):.1f} dBFS, mix peak {peak:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
