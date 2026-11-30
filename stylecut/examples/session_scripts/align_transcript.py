from pocketsphinx import Decoder
import wave, json, sys
w=wave.open("/home/claude/c14/audio.wav","rb"); data=w.readframes(w.getnframes())
segs=json.load(open(sys.argv[1]))
out=[]
for a,b,text in segs:
    d=Decoder(samprate=16000, bestpath=False)
    seg=data[int(a*16000)*2:int(b*16000)*2]
    try:
        d.set_align_text(text)
        d.start_utt(); d.process_raw(seg,full_utt=True); d.end_utt()
        ws=[(s.word, round(a+s.start_frame/100,2), round(a+s.end_frame/100,2)) for s in d.seg() if s.word not in ('<s>','</s>','<sil>','(NULL)')]
        print(f"OK  {a:5.2f} {' '.join(f'{x}@{s}' for x,s,e in ws)}")
    except Exception as ex:
        ws=None; print(f"ERR {a:5.2f} {text} :: {ex}")
    out.append({"a":a,"b":b,"text":text,"words":ws})
json.dump(out,open(sys.argv[2],"w"))
