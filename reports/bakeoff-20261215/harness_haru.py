import argparse, json, time
from pathlib import Path
import numpy as np, soundfile as sf
from mlx_audio import audio_io
from mlx_audio.sts import load


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="/tmp/bakeoff/models/haru-4b")
    ap.add_argument("--input", required=True)
    ap.add_argument("--ref", default="/tmp/bakeoff/audio/ref_24k.wav")
    ap.add_argument("--tail", type=float, default=6.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--outdir", default="/tmp/bakeoff/results/haru")
    ap.add_argument("--tag", default="q1")
    ap.add_argument("--card", default="You are Mia, a warm, concise voice companion. Answer in one or two short sentences.")
    args = ap.parse_args()
    Path(args.outdir).mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    model = load(args.model)
    load_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    res = model.generate(args.input, ref_audio=args.ref, system_prompt=args.card,
                         tail_seconds=args.tail, seed=args.seed)
    gen_s = time.perf_counter() - t1
    audio = np.asarray(res.audio, dtype=np.float32).reshape(-1)
    sr = int(res.sample_rate)
    sf.write(Path(args.outdir) / f"haru-{args.tag}.wav", audio, sr)
    # detect first voiced frame (133 ms) after start-of-audio; user speech 16k duration
    y, usr = sf.read(args.input, dtype="float32")
    if y.ndim > 1: y = y.mean(1)
    user_s = len(y) / usr
    hop = 3200
    rms = []
    for i in range(0, len(audio) - hop + 1, hop):
        rms.append(float(np.sqrt(np.mean(audio[i:i+hop] ** 2))))
    first_voiced_frame = next((i for i, r in enumerate(rms) if r > 0.01), None)
    out = {
        "model": "Haru-4B (mlx-audio)",
        "tag": args.tag,
        "load_s": round(load_s, 2),
        "generate_s": round(gen_s, 2),
        "user_audio_s": round(user_s, 2),
        "output_audio_s": round(len(audio) / sr, 2),
        "rtf_wall": round(gen_s / (user_s + args.tail), 3),
        "first_voiced_frame": first_voiced_frame,
        "first_voiced_at_sim_s": None if first_voiced_frame is None else round(first_voiced_frame * hop / sr, 2),
        "first_voiced_ms_after_user_speech_sim": None if first_voiced_frame is None else round(first_voiced_frame * hop / sr * 1000 - user_s * 1000, 1),
        "text": str(res.text).strip(),
        "rms_frames": [round(r, 4) for r in rms[:12]],
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    (Path(args.outdir) / f"haru-{args.tag}.json").write_text(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
