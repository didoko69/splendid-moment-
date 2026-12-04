import soundfile as sf, numpy as np, json, sys
sys.path.insert(0,'/home/claude/ep006')
from script import SEGMENTS
from kokoro_onnx import Kokoro
k=Kokoro("/home/claude/tts/kokoro.onnx","/home/claude/tts/voices.bin")
out=[]; t=0.0; allaud=[]
SR=24000
for name,txt in SEGMENTS:
    a,sr=k.create(txt,voice="am_michael",speed=1.13,lang="en-us")
    # trim silence
    thr=0.01; idx=np.where(np.abs(a)>thr)[0]
    a=a[max(0,idx[0]-200):idx[-1]+800]
    gap=0.12
    out.append(dict(name=name,text=txt,start=t,dur=len(a)/sr))
    allaud.append(a); allaud.append(np.zeros(int(gap*sr),dtype=a.dtype))
    t+=len(a)/sr+gap
aud=np.concatenate(allaud)
sf.write('voice.wav',aud,SR)
json.dump(out,open('timing.json','w'),indent=1)
print(t)
