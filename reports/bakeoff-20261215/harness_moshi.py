import argparse, json, time
from pathlib import Path
import numpy as np, soundfile as sf
import mlx.core as mx
import mlx.nn as nn
import rustymimi, sentencepiece, sphn
from moshi_mlx import models, utils

ap=argparse.ArgumentParser()
ap.add_argument('--model-dir', default='/tmp/bakeoff/models/moshi-q4')
ap.add_argument('--input', required=True)
ap.add_argument('--tag', default='q1')
ap.add_argument('--tail', type=float, default=6.0)
ap.add_argument('--outdir', default='/tmp/bakeoff/results/moshi')
args=ap.parse_args()
Path(args.outdir).mkdir(parents=True, exist_ok=True)
d=Path(args.model_dir)
t0=time.perf_counter()
lm_config=models.config_v0_1()
model=models.Lm(lm_config)
model.set_dtype(mx.bfloat16)
nn.quantize(model, bits=4, group_size=32)
model.load_weights(str(d/'model.q4.safetensors'), strict=True)
text_tokenizer=sentencepiece.SentencePieceProcessor(str(d/'tokenizer_spm_32k_3.model'))
audio_tokenizer=rustymimi.Tokenizer(str(d/'tokenizer-e351c8d8-checkpoint125.safetensors'), num_codebooks=8)
model.warmup()
load_s=time.perf_counter()-t0
in_pcms,_=sphn.read(args.input, sample_rate=24000)
y=np.asarray(in_pcms).reshape(-1)
user_s=len(y)/24000
pad_right=int(args.tail*24000)
in_pcms=np.pad(y,(int(0.5*24000), pad_right), mode='constant')
steps=len(in_pcms)//1920
gen=models.LmGen(model=model, max_steps=steps+5, text_sampler=utils.Sampler(top_k=25,temp=0.8), audio_sampler=utils.Sampler(top_k=250,temp=0.8), cfg_coef=1.0, check=False)
all_out=[]; words=[]; step_ms=[]; first_voiced_step=None
t1=time.perf_counter()
for idx in range(steps):
    pcm_data=in_pcms[idx*1920:(idx+1)*1920]
    other=audio_tokenizer.encode_step(pcm_data[None,None,:])
    other=mx.array(other).transpose(0,2,1)[:,:,:8]
    ts=time.perf_counter()
    tt=gen.step(other[0])
    step_ms.append((time.perf_counter()-ts)*1000)
    tok=tt[0].item()
    if tok not in (0,3):
        w=text_tokenizer.id_to_piece(tok).replace('▁',' ')
        words.append((idx, w))
    at=gen.last_audio_tokens()
    if at is not None:
        at=np.array(at[:,:,None]).astype(np.uint32)
        out_pcm=audio_tokenizer.decode_step(at)
        all_out.append(out_pcm)
        if first_voiced_step is None and out_pcm.size and float(np.sqrt(np.mean(out_pcm.astype(np.float32)**2)))>0.01:
            first_voiced_step=idx
wall=time.perf_counter()-t1
pcm=np.concatenate(all_out, axis=-1)[0,0] if all_out else np.zeros(1,dtype=np.float32)
sf.write(Path(args.outdir)/f'moshi-{args.tag}.wav', pcm, 24000)
import re
text=''.join(w for _,w in words)
first_text_step=words[0][0] if words else None
out={
 'model':'Moshi 7B 4-bit (moshi_mlx)',
 'tag':args.tag,
 'load_s':round(load_s,2),
 'user_s':round(user_s,2),
 'steps':steps,
 'tail_s':args.tail,
 'wall_s':round(wall,2),
 'steps_per_s':round(steps/wall,2),
 'realtime_possible':bool(steps/wall >= 12.5),
 'step_ms_mean':round(float(np.mean(step_ms)),2),
 'step_ms_p95':round(float(np.percentile(step_ms,95)),2),
 'first_text_step':first_text_step,
 'first_text_sim_s_after_speech_end': None if first_text_step is None else round((first_text_step*0.08)-(0.5+user_s),2),
 'first_voiced_step':first_voiced_step,
 'first_voiced_sim_s_after_speech_end': None if first_voiced_step is None else round((first_voiced_step*0.08)-(0.5+user_s),2),
 'text':text[:500],
 'output_audio_s':round(len(pcm)/24000,2),
}
print(json.dumps(out,indent=2,ensure_ascii=False))
(Path(args.outdir)/f'moshi-{args.tag}.json').write_text(json.dumps(out,indent=2))
