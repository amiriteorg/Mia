"""Real-time-paced harness for Nemotron VoiceChat via mlx-audio.

Feeds a 16 kHz WAV at wall-clock speed in 80 ms frames, optionally feeds a
second WAV as a barge-in, and logs first-text / first-audio latency relative
to the end of the first user utterance.
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import numpy as np
import soundfile as sf
import mlx.core as mx


def load_wav16(path: str) -> np.ndarray:
    y, sr = sf.read(path, dtype="float32")
    if y.ndim > 1:
        y = y.mean(1)
    if sr != 16000:
        from scipy.signal import resample_poly
        g = np.gcd(sr, 16000)
        y = resample_poly(y, 16000 // g, sr // g).astype(np.float32)
    return y.astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="/tmp/bakeoff/models/voicechat-4bit")
    ap.add_argument("--input", required=True)
    ap.add_argument("--barge-file", default=None)
    ap.add_argument("--barge-at", type=float, default=1.2,
                    help="seconds after first assistant audio to start barge-in audio")
    ap.add_argument("--tail", type=float, default=6.0)
    ap.add_argument("--outdir", default="/tmp/bakeoff/results/voicechat")
    ap.add_argument("--system", default=None)
    ap.add_argument("--tag", default="q1")
    args = ap.parse_args()
    Path(args.outdir).mkdir(parents=True, exist_ok=True)

    from mlx_audio.sts import load
    t0 = time.perf_counter()
    model = load(args.model)
    load_s = time.perf_counter() - t0
    print(f"loaded in {load_s:.2f}s", flush=True)

    # warmup with 1.0 s of silence on a throwaway session
    warm = model.create_duplex_session(system_prompt=args.system, seed=0)
    for _ in range(12):
        warm.push_audio(np.zeros(1280, dtype=np.float32), sample_rate=16000)
    warm.flush()

    user = load_wav16(args.input)
    barge = load_wav16(args.barge_file) if args.barge_file else None
    frame = 1280
    frame_dt = frame / 16000.0
    pad = np.zeros((-len(user)) % frame, dtype=np.float32)
    user = np.concatenate([user, pad])
    n_user_frames = len(user) // frame
    session = model.create_duplex_session(system_prompt=args.system, seed=0)

    events = []
    audio_out = []
    step_ms = []
    assistant_text = ""
    user_text = ""
    first_text_t = None
    first_audio_t = None
    first_audio_frame = None
    first_voiced_t = None
    first_voiced_frame = None
    text_events = []
    last_speech_t = None
    barge_start_t = None
    barge_stop_t = None
    barge_stop_text = None
    barge_stopped = False
    reply_active = False

    t_start = time.perf_counter()
    # feed the user utterance at real-time pace
    for i in range(n_user_frames):
        target = t_start + (i + 1) * frame_dt
        now = time.perf_counter()
        if target > now:
            time.sleep(target - now)
        chunk = user[i * frame:(i + 1) * frame]
        t_call = time.perf_counter()
        evs = session.push_audio(chunk, sample_rate=16000)
        step_ms.append((time.perf_counter() - t_call) * 1000)
        t_ev = time.perf_counter()
        for ev in evs:
            if ev.kind == "user_transcript_delta":
                user_text = ev.text or (user_text + (ev.delta or ""))
            elif ev.kind == "assistant_text_delta":
                if (ev.delta or "").strip():
                    text_events.append((round(t_ev - t_start, 2), ev.delta))
                assistant_text += (ev.delta or "")
                if first_text_t is None and (ev.delta or "").strip():
                    first_text_t = t_ev
            elif ev.kind == "audio":
                if ev.samples is not None:
                    audio_out.append(np.asarray(ev.samples).astype(np.float32))
                if first_audio_t is None:
                    first_audio_t = t_ev
                    first_audio_frame = i
                if first_voiced_t is None and ev.samples is not None and len(ev.samples) > 0:
                    r = float(np.sqrt(np.mean(np.asarray(ev.samples).astype(np.float32) ** 2)))
                    if r > 0.01:
                        first_voiced_t = t_ev
                        first_voiced_frame = i
                reply_active = True
    last_speech_t = time.perf_counter()

    # trailing silence / barge-in loop
    n_tail = int(args.tail / frame_dt)
    barge_frames = []
    if barge is not None:
        bpad = np.zeros((-len(barge)) % frame, dtype=np.float32)
        barge = np.concatenate([barge, bpad])
        barge_frames = [barge[i * frame:(i + 1) * frame] for i in range(len(barge) // frame)]
    bi = 0
    for j in range(n_tail):
        target = last_speech_t + (j + 1) * frame_dt
        now = time.perf_counter()
        if target > now:
            time.sleep(target - now)
        chunk = np.zeros(frame, dtype=np.float32)
        # start barge-in once audio has been flowing for barge_at seconds
        if barge is not None and barge_start_t is None and first_audio_t is not None and (time.perf_counter() - first_audio_t) >= args.barge_at:
            barge_start_t = time.perf_counter()
        if barge_start_t is not None:
            elapsed = time.perf_counter() - barge_start_t
            idx = int(elapsed / frame_dt)
            if idx < len(barge_frames):
                chunk = barge_frames[idx]
        t_call = time.perf_counter()
        evs = session.push_audio(chunk, sample_rate=16000)
        dt_ms = (time.perf_counter() - t_call) * 1000
        step_ms.append(dt_ms)
        t_ev = time.perf_counter()
        for ev in evs:
            if ev.kind == "user_transcript_delta":
                user_text = ev.text or (user_text + (ev.delta or ""))
            elif ev.kind == "assistant_text_delta":
                if (ev.delta or "").strip():
                    text_events.append((round(t_ev - t_start, 2), ev.delta))
                assistant_text += (ev.delta or "")
                if first_text_t is None and (ev.delta or "").strip():
                    first_text_t = t_ev
                if barge_start_t is not None and not barge_stopped and (ev.delta or "").strip():
                    pass
            elif ev.kind == "audio":
                if ev.samples is not None:
                    audio_out.append(np.asarray(ev.samples).astype(np.float32))
                if first_audio_t is None:
                    first_audio_t = t_ev
                    first_audio_frame = n_user_frames + j
                if first_voiced_t is None and ev.samples is not None and len(ev.samples) > 0:
                    r = float(np.sqrt(np.mean(np.asarray(ev.samples).astype(np.float32) ** 2)))
                    if r > 0.01:
                        first_voiced_t = t_ev
                        first_voiced_frame = n_user_frames + j
    # flush
    evs = session.flush()
    for ev in evs:
        if ev.kind == "assistant_text_delta":
            assistant_text += (ev.delta or "")

    if audio_out:
        wav = np.concatenate(audio_out)
        sf.write(Path(args.outdir) / f"voicechat-{args.tag}.wav", wav, 22050)
    else:
        wav = np.zeros(1, dtype=np.float32)

    def rel(t):
        return None if t is None else round((t - last_speech_t) * 1000, 1)

    arr = np.asarray(step_ms)
    out = {
        "model": "Nemotron-VoiceChat-11B-4bit (mlx-audio)",
        "tag": args.tag,
        "load_s": round(load_s, 2),
        "input_s": round(len(user) / 16000 + (len(barge)/16000 if barge is not None else 0), 2),
        "first_text_ms_after_speech_end": rel(first_text_t),
        "first_text_ms_after_input_start": None if first_text_t is None else round((first_text_t - t_start) * 1000, 1),
        "first_voiced_audio_ms_after_speech_end": rel(first_voiced_t),
        "first_voiced_audio_ms_after_input_start": None if first_voiced_t is None else round((first_voiced_t - t_start) * 1000, 1),
        "first_voiced_frame_index": first_voiced_frame,
        "answer_end_wall_s": round(last_speech_t - t_start, 2),
        "text_events_first10": text_events[:10],
        "user_frames": n_user_frames,
        "cut_in_before_speech_end": bool(first_audio_t is not None and first_audio_t < last_speech_t),
        "user_transcript": user_text,
        "assistant_text": assistant_text.strip(),
        "step_ms_mean": round(float(arr.mean()), 2),
        "step_ms_p50": round(float(np.percentile(arr, 50)), 2),
        "step_ms_p95": round(float(np.percentile(arr, 95)), 2),
        "step_ms_max": round(float(arr.max()), 2),
        "frames_over_80ms": int((arr > 80).sum()),
        "frames_total": int(arr.size),
        "output_audio_s": round(len(wav) / 22050, 2),
        "barge_in_used": barge is not None,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))
    Path(args.outdir).mkdir(parents=True, exist_ok=True)
    (Path(args.outdir) / f"voicechat-{args.tag}.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
