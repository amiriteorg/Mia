import json, pathlib, sys, time
sys.path.insert(0, '/Users/galahad/.invincible-app/scratch/2026-12-09-https-huggingface-co-coherelabs-cohere-0ea4daab/cohere-transcribe/tools')
import repair
base=pathlib.Path('/tmp/bakeoff/results/asr')
out={}
for p in sorted(base.glob('*.wav')):
    t=time.time()
    try:
        sents=repair.transcribe(p)
        text=' '.join(s['text'] for s in sents).strip()
    except Exception as e:
        text='ERROR '+repr(e)
    out[p.stem]={'text':text,'asr_s':round(time.time()-t,1)}
    print(p.stem, '|', text, flush=True)
(base/'asr.json').write_text(json.dumps(out, indent=2))
