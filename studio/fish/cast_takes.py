#!/usr/bin/env python3
"""Audition natural TTS takes and cast the most inflected, clean one per line.

    .venv/bin/python studio/fish/cast_takes.py studio/fish/deepthink-with-david-v4.json \
        --work /tmp/deepthink-v4-work

This is the "have the cake and eat it" alternative to WORLD pitch stretching:
every candidate is a straight Qwen3-TTS generation (no vocoder, no pitch
processing).  For each turn we generate several takes across the host's safe
references and seeds, then measure:

  * ASR match to the script (Parakeet, padded so short clips are reliable)
  * natural f0 span (WORLD harvest, p10-p90 semitones around the line median)
  * speaker-embedding cosine to the host's corpus anchor (ECAPA, when >= 0.8 s)
  * duration, plus a gentle pace prior toward the host's corpus words/second
    on longer lines so the pick is not always the fastest take

Takes that garble/drop words are rejected.  Among the rest, the highest
score against the host's corpus f0 span, identity, ASR and pace wins.  The selected
raw WAVs go into `<work>/cast/selected/` and `<work>/cast/selection.json`;
`build_show.py --work <work>` picks them up automatically instead of rendering.

Per-turn overrides in the JSON: none needed.  Optional top-level `"audition"`:
    refs:        {speaker: [ref, ...]}      (default below)
    seeds:       int | {speaker: int}       seeds per ref (default 2, Inner 4)
    fallback:    int                        extra seeds per ref if nothing passes ASR (default 2)
    min_asr:     float                      default 0.86
    base_seed:   int                        default 1000
    span_scale:  float                      multiplies f0-span targets (default 1.0; e.g. 0.72 for calm)
    wps_scale:   float                      multiplies words/s pace targets (default 1.0; e.g. 0.82 for slow)
    pace_weight: float                      weight of the pace prior on long lines (default 0.10)
"""
from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import json
import pathlib
import re
import shutil
import sys
import time

import numpy as np
import soundfile as sf

import build_show as bs

sys.path.insert(0, str(bs.ROOT / "tools"))
import diarize as D  # noqa: E402
import measure  # noqa: E402

DEFAULT_REFS = {
    "Marques": ["amphion", "refa"],
    "Andrew": ["amphion", "refb"],
    "David": ["refb", "amphion"],
    "Inner": ["amphion"],
}
DEFAULT_SEEDS = {"default": 2, "Inner": 4}
ASR_PAD_S = 0.35
ASR_GAIN = 1.12
# Natural speaking rates from data/dataset/clean.jsonl (median words/s).
# Used as a gentle pace prior on longer lines so casting does not always pick
# the fastest, most excitable take.
CORPUS_WPS = {"Marques": 4.08, "Andrew": 3.87, "David": 3.80}


def text_match(gold: str, heard: str) -> float:
    """Word-level similarity with benign ASR spelling variants normalised."""
    def toks(s: str) -> list[str]:
        s = s.lower().replace("’", "'")
        for a, b in [("deep think", "deepthink"), ("deep-think", "deepthink"),
                     ("alright", "all right"), ("gonna", "going to"),
                     ("wanna", "want to"), ("gotta", "got to"), ("ok", "okay")]:
            s = s.replace(a, b)
        s = re.sub(r"[^a-z0-9' ]", " ", s)
        return [w for w in s.split() if w not in {"a", "an", "the"}]

    gw, hw = toks(gold), toks(heard)
    if not gw:
        return 0.0
    wsim = difflib.SequenceMatcher(None, gw, hw).ratio()
    csim = difflib.SequenceMatcher(None, "".join(gw), "".join(hw)).ratio()
    return max(wsim, csim)


def pitch_stats(y: np.ndarray, sr: int = bs.SR) -> tuple[float, float]:
    import pyworld as pw

    if len(y) < int(0.25 * sr):
        return 0.0, 0.0
    f0, _ = pw.harvest(y.astype(np.float64), sr, f0_floor=60.0, f0_ceil=350.0, frame_period=10.0)
    v = f0[f0 > 0]
    if v.size < 20:
        return 0.0, 0.0
    med = float(np.median(v))
    st = 12.0 * np.log2(v / med)
    return float(np.percentile(st, 90) - np.percentile(st, 10)), med


def voice_identity(y: np.ndarray, y16_cache: dict, speaker: str, anchors: dict) -> float:
    if speaker == "Inner" or speaker not in anchors:
        return 0.0
    y16 = D.resample(np.asarray(y, dtype=np.float32), bs.SR, 16000)
    if len(y16) < int(0.4 * 16000):
        return 0.0
    e = D.embed(y16.astype(np.float32), [(0.0, len(y16) / 16000.0)], progress=False)[0]
    return float(e @ anchors[speaker])


def transcribe(stt, y: np.ndarray, tmp: pathlib.Path) -> str:
    pad = np.zeros(int(ASR_PAD_S * bs.SR), dtype=np.float32)
    yy = np.clip(np.concatenate([pad, y.astype(np.float32) * ASR_GAIN, pad]), -0.99, 0.99)
    sf.write(tmp, yy, bs.SR, subtype="PCM_16")
    r = stt.generate(str(tmp), chunk_duration=20.0)
    return " ".join(str(s.text) for s in getattr(r, "sentences", [])).strip()


def target_span(speaker: str, tone: str, span_scale: float = 1.0) -> float:
    if speaker in bs.INNER_SPEAKERS:
        return bs.INNER_TARGET_SPAN * span_scale
    return bs.CORPUS_F0_SPAN[speaker] * bs.STYLE_INFLECT_SCALE.get(tone, 1.0) * span_scale


def score_candidate(c: dict, speaker: str, tone: str, default_ref: str, cfg: dict | None = None) -> float:
    cfg = cfg or {}
    span_scale = float(cfg.get("span_scale", 1.0))
    wps_scale = float(cfg.get("wps_scale", 1.0))
    target = target_span(speaker, tone, span_scale)
    span = float(c.get("f0_span") or 0.0)
    # Width is good up to ~1.15x the host/style target; flat takes get partial
    # credit, and theatrical overshoot (e.g. a 24 st 0.6 s "Just think about
    # it.") is penalised above 1.30x so it cannot beat a clean natural read.
    if not target or span <= 0:
        span_term = 0.0
    else:
        ceiling = target * 1.15
        span_term = min(span, ceiling) / ceiling
        if span > target * 1.30:
            span_term -= 0.35 * min(1.0, span / (target * 1.30) - 1.0)
        span_term = max(0.0, span_term)
    dur = float(c.get("duration_s") or 0.0)
    ident = float(c.get("identity") or 0.0)
    asr = float(c.get("asr") or 0.0)
    words = int(c.get("words") or 0)
    bonus = 0.02 if c["ref"] == default_ref else 0.0
    if speaker in bs.INNER_SPEAKERS:
        return round(0.82 * span_term + 0.16 * asr + bonus, 5)
    if dur < 0.80:
        return round(0.75 * span_term + 0.07 * ident + 0.16 * asr + bonus, 5)
    if words >= 6 and dur >= 1.2 and speaker in CORPUS_WPS:
        wps = words / max(dur, 1e-3)
        wps_target = CORPUS_WPS[speaker] * wps_scale
        pace_term = max(0.0, 1.0 - abs(wps - wps_target) / (wps_target * 0.45))
        w_pace = max(0.0, min(0.40, float(cfg.get("pace_weight", 0.10))))
        rest = 0.98 - w_pace  # leaves 0.02 for the default-ref bonus
        return round(rest * (0.54 * span_term + 0.18 * ident + 0.16 * asr) / 0.88
                     + w_pace * pace_term + bonus, 5)
    return round(0.62 * span_term + 0.20 * ident + 0.16 * asr + bonus, 5)


def show_signature(show: dict, audition: dict) -> str:
    payload = {
        "turns": [(t["speaker"], bs.clean_for_tts(t["text"]), t.get("tone", "neutral"),
                   t.get("ref", "amphion"), int(t.get("seed", 17 + i * 7)))
                  for i, t in enumerate(show["turns"])],
        "audition": audition,
    }
    return hashlib.sha1(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--work", required=True)
    ap.add_argument("--model", default=str(pathlib.Path.home() / ".cache/amphion-david/models/qwen3-tts-base-1.7b-8bit"))
    ap.add_argument("--refs-dir", default=None)
    ap.add_argument("--force", action="store_true", help="ignore a cached selection.json")
    args = ap.parse_args()

    script_path = pathlib.Path(args.script).resolve()
    show = json.loads(script_path.read_text())
    turns = show["turns"]
    aud_cfg = dict(show.get("audition") or {})
    refs_by_speaker = {**DEFAULT_REFS, **aud_cfg.get("refs", {})}
    seeds_cfg = aud_cfg.get("seeds", DEFAULT_SEEDS)
    fallback_extra = int(aud_cfg.get("fallback", 2))
    min_asr = float(aud_cfg.get("min_asr", 0.86))
    base_seed = int(aud_cfg.get("base_seed", 1000))
    score_cfg = {
        "span_scale": float(aud_cfg.get("span_scale", 1.0)),
        "wps_scale": float(aud_cfg.get("wps_scale", 1.0)),
        "pace_weight": float(aud_cfg.get("pace_weight", 0.10)),
    }
    sig = show_signature(show, {"refs": refs_by_speaker, "seeds": seeds_cfg, "fallback": fallback_extra,
                                "min_asr": min_asr, "base_seed": base_seed, **score_cfg})

    work = pathlib.Path(args.work)
    cast_dir = work / "cast"
    cand_dir = cast_dir / "candidates"
    sel_dir = cast_dir / "selected"
    for d in (cand_dir, sel_dir):
        d.mkdir(parents=True, exist_ok=True)
    sel_file = cast_dir / "selection.json"
    if sel_file.exists() and not args.force:
        old = json.loads(sel_file.read_text())
        if old.get("signature") == sig and len(old.get("turns", [])) == len(turns):
            print(f"casting already current: {sel_file} ({len(turns)} turns); use --force to recompute")
            return 0

    # Resolve refs and build the candidate plan (original seed first, then new ones).
    ref_cache: dict[tuple[str, str], tuple[str, str]] = {}
    plan: list[dict] = []
    for i, t in enumerate(turns):
        spk = t["speaker"]
        refs = refs_by_speaker[spk]
        nseeds = seeds_cfg.get(spk, seeds_cfg.get("default", 2)) if isinstance(seeds_cfg, dict) else int(seeds_cfg)
        orig_seed = int(t.get("seed", 17 + i * 7))
        seeds = [orig_seed]
        k = 1
        while len(seeds) < nseeds:
            seeds.append(base_seed + i * 37 + k * 1009)
            k += 1
        plan.append({"turn": i, "speaker": spk, "text": bs.clean_for_tts(t["text"]),
                     "tone": t.get("tone", "neutral"), "default_ref": t.get("ref", "amphion"),
                     "refs": list(refs), "seeds": seeds, "next_seed_k": k})
        for ref in refs:
            key = (spk, ref)
            if key not in ref_cache:
                ref_cache[key] = bs.resolve_ref(spk, ref, args.refs_dir)

    def cand_path(i: int, ref: str, seed: int, text: str) -> pathlib.Path:
        h = hashlib.sha1(f"{ref}|{seed}|{text}".encode()).hexdigest()[:10]
        return cand_dir / f"{i:02d}-{plan[i]['speaker']}-{ref}-{seed}-{h}.wav"

    # Generate any missing straight-TTS candidates.
    tasks = []
    for p in plan:
        for ref in p["refs"]:
            for seed in p["seeds"]:
                path = cand_path(p["turn"], ref, seed, p["text"])
                if not path.exists():
                    tasks.append((p, ref, seed, path))
    model = None
    if tasks:
        print(f"generating {len(tasks)} straight-TTS candidates (no vocoder) ...", flush=True)
        from mlx_audio.tts.utils import load_model
        t0 = time.perf_counter()
        model = load_model(args.model)
        print(f"model loaded in {time.perf_counter() - t0:.1f}s", flush=True)

    def generate_one(p: dict, ref: str, seed: int, path: pathlib.Path) -> bool:
        try:
            y = bs.render_take(model, p["text"], ref_cache[(p["speaker"], ref)], seed)
        except Exception as exc:  # runaway guard, etc.
            print(f"  turn {p['turn']:02d} {ref} seed={seed}: rejected ({exc})", flush=True)
            return False
        sf.write(path, np.clip(y, -0.99, 0.99), bs.SR, subtype="PCM_16")
        return True

    for n, (p, ref, seed, path) in enumerate(tasks, 1):
        ok = generate_one(p, ref, seed, path)
        if n % 20 == 0 or n == len(tasks):
            print(f"  generated {n}/{len(tasks)} (last {'ok' if ok else 'failed'})", flush=True)

    # Load evaluation models once.
    print("loading evaluators (Parakeet + ECAPA anchors) ...", flush=True)
    from mlx_audio.stt import load as load_stt
    stt = load_stt(bs.ROOT / "models" / "parakeet-tdt-0.6b-v3")
    anchors_file = cast_dir / "anchors.npz"
    if anchors_file.exists():
        anchors = {k: v for k, v in np.load(anchors_file).items()}
    else:
        anchors = measure.anchors(bs.ROOT / "data/dataset/clean.jsonl", bs.ROOT / "data/refs/refs.json")
        np.savez(anchors_file, **anchors)
    tmp_eval = cast_dir / "_eval.wav"

    def evaluate_candidate(p: dict, ref: str, seed: int) -> dict | None:
        path = cand_path(p["turn"], ref, seed, p["text"])
        if not path.exists():
            return None
        y, sr = sf.read(path, dtype="float32")
        if y.ndim > 1:
            y = y.mean(axis=1)
        heard = transcribe(stt, y, tmp_eval)
        span, med = pitch_stats(y)
        ident = voice_identity(y, {}, p["speaker"], anchors)
        c = {
            "ref": ref, "seed": seed, "wav": str(path.relative_to(work)),
            "duration_s": round(len(y) / sr, 3), "f0_span": round(span, 2), "f0_median": round(med, 1),
            "identity": round(ident, 3), "asr": round(text_match(p["text"], heard), 3), "heard": heard,
            "words": len(p["text"].split()),
        }
        c["score"] = score_candidate(c, p["speaker"], p["tone"], p["default_ref"], score_cfg)
        return c

    out_turns = []
    for p in plan:
        cands = []
        for ref in p["refs"]:
            for seed in p["seeds"]:
                c = evaluate_candidate(p, ref, seed)
                if c:
                    cands.append(c)
        passed = [c for c in cands if c["asr"] >= min_asr]
        # If nothing passed ASR, try a couple more seeds per ref once.
        if not passed and fallback_extra > 0:
            print(f"  turn {p['turn']:02d} {p['speaker']}: no ASR-clean take yet; trying {fallback_extra} more seeds/ref", flush=True)
            if model is None:
                from mlx_audio.tts.utils import load_model
                model = load_model(args.model)
            for ref in p["refs"]:
                for _ in range(fallback_extra):
                    seed = base_seed + p["turn"] * 37 + p["next_seed_k"] * 1009
                    p["next_seed_k"] += 1
                    path = cand_path(p["turn"], ref, seed, p["text"])
                    if generate_one(p, ref, seed, path):
                        c = evaluate_candidate(p, ref, seed)
                        if c:
                            cands.append(c)
                            if c["asr"] >= min_asr:
                                passed = [x for x in cands if x["asr"] >= min_asr]
            passed = [c for c in cands if c["asr"] >= min_asr]
        pool = passed or cands
        if not pool:
            raise SystemExit(f"turn {p['turn']}: no usable candidate")
        best = max(pool, key=lambda c: c["score"])
        best = copy.deepcopy(best)
        best["clean"] = best["asr"] >= min_asr
        best["chosen_from"] = "asr-pass" if passed else "best-asr-fallback"
        sel_path = sel_dir / f"{p['turn']:02d}-{p['speaker']}.wav"
        shutil.copyfile(work / best["wav"], sel_path)
        best["wav"] = str(sel_path.relative_to(work))
        out_turns.append({"turn": p["turn"], "speaker": p["speaker"], "text": p["text"],
                          "tone": p["tone"], "selected": best, "candidates": cands})
        print(f"  {p['turn']:02d} {p['speaker']:7} pick {best['ref']:7} seed={best['seed']:<5} "
              f"span={best['f0_span']:4.2f} st id={best['identity']:.3f} asr={best['asr']:.2f}"
              f"{'' if best['clean'] else '  [BELOW ASR THRESHOLD]'}"
              f"  ({len(cands)} cands, {len(passed)} clean)", flush=True)

    payload = {
        "script": str(script_path), "signature": sig,
        "config": {"model": args.model, "refs": refs_by_speaker, "seeds": seeds_cfg,
                   "fallback": fallback_extra, "min_asr": min_asr, "base_seed": base_seed,
                   **score_cfg},
        "turns": out_turns,
    }
    sel_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    n_clean = sum(1 for t in out_turns if t["selected"]["clean"])
    means = {}
    for spk in ["Marques", "Andrew", "David", "Inner"]:
        xs = [t["selected"]["f0_span"] for t in out_turns if t["speaker"] == spk]
        if xs:
            means[spk] = round(float(np.median(xs)), 2)
    print(f"cast {len(out_turns)} turns -> {sel_file}; clean ASR {n_clean}/{len(out_turns)}; "
          f"selected f0-span medians {means}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
