"""CI only. Fixed public Arabic speech regression, never accepts a lesson as input."""
from pathlib import Path
import sys, json, wave, math, subprocess
import numpy as np
import pipeline as p

folder=Path("/tmp/trial")
folder.mkdir(exist_ok=True)
index=int(sys.argv[1])
phrases=[
"السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللهِ وَبَرَكَاتُهُ.",
"أَهْلًا بِكُمْ فِي دَرْسِ اليَوْمِ.",
"كَيْفَ نَسْتَمِعُ إِلَى الآخَرِينَ؟",
"نُصْغِي إِلَيْهِمْ بِاهْتِمَامٍ.",
"ثُمَّ نَتَحَدَّثُ بِهُدُوءٍ."
]
voice=p.speaker("jata")
parts=[voice.speak(t) for t in phrases]
# Frame-aligned pauses between sentences. No speed or pitch changes.
lengths=[math.ceil((len(x)+2400)/p.STEP) for x in parts]
for i in range(max(0,375-sum(lengths))):
    lengths[i%5]+=1
print("speech (seconds)",[round(len(x)/p.RATE,2) for x in parts],"frames",lengths,flush=True)
samples=(parts[index]*32767).round().astype('<i2').tobytes().ljust(lengths[index]*p.STEP*2,b'\x00')
p.wav(folder/f"{index}.wav",samples)
offset=sum(lengths[:index])
spec=dict(avatar="zainab",mode="avatar",voice="jata",size="large",title="",background=True,captions=True)
dest=folder/f"{index}.mp4"
p.movie(folder,index,spec,dest,offset,lengths[index],samples,[(0,len(parts[index]),phrases[index])])
(folder/f"{index}.txt").write_text(phrases[index])
print("Completed segment",index,offset,lengths[index],dest.stat().st_size)
