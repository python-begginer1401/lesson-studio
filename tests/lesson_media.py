"""End-to-end synthetic checks only. Never supply user input to CI."""
from pathlib import Path
import base64, hashlib, json, subprocess, sys, tempfile, time, wave
import numpy as np
import pipeline as p

def review(name, data):
    raw=base64.b64encode(data).decode()
    print("BYTES",name,len(data),hashlib.sha256(data).hexdigest())
    for offset in range(0,len(raw),6000):
        print("REVIEW",name,offset,raw[offset:offset+6000])

body="""السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللهِ وَبَرَكَاتُهُ.
أَهْلًا بِكُمْ فِي دَرْسِنَا اليَوْمَ عَنْ آدَابِ الحِوَارِ.
كيف نُحسن الاستماع إلى الآخرين؟
نبدأ بترك المتحدث يكمل فكرته، وننتظر قليلًا قبل أن نجيب.
وإذا لم نفهم ما يقصده، يمكن أن نسأله بلطف.
هل يمكن أن توضّح لي هذه النقطة؟
ثم نعبّر عن رأينا بهدوء، ونختار كلماتنا بعناية.
لِنُجَرِّبْ ذَلِكَ مَعًا فِي حِوَارِنَا القَادِمِ."""
spec=dict(title="آداب الحوار",script=body,avatar="zainab",mode="slides",voice="jata",
          captions=True,size="large",background=True,dictionary={})
audition="\n".join(body.splitlines()[:3])
def run(root,test):
    start=time.monotonic()
    sec=p.render(root,test,lambda *_:None)
    print("Duration",sec,"render seconds",round(time.monotonic()-start,2),flush=True)
    v=(root/"video.mp4").read_bytes()
    assert v.index(b"moov")<v.index(b"mdat")
    detail=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(root/"video.mp4")]))
    video,audio=detail["streams"]
    assert video["codec_name"]=="h264" and audio["codec_name"]=="aac"
    assert int(video["width"])==1280 and int(video["height"])==720
    assert abs(float(audio["duration"])-sec)<.05 and abs(float(video["duration"])-sec)<.05
    assert video["avg_frame_rate"]=="25/1"
    print("VERIFIED",len(v),video["nb_frames"],video["duration"],audio["duration"],audio["sample_rate"])
    return sec

with tempfile.TemporaryDirectory() as work:
    root=Path(work)
    if sys.argv[1]=="samples":
        hashes=set()
        for name in ("jata","nf2","sf1"):
            pcm=p.speaker(name).speak(audition)
            path=root/(name+".wav")
            p.wav(path,(pcm*32767).round().astype("<i2").tobytes())
            hashes.add(p.sha(path))
            print("Voice",name,len(pcm)/24000,"s",abs(pcm).max())
            review(path.name,path.read_bytes())
        assert len(hashes)==3
    elif sys.argv[1]=="lesson":
        run(root,spec)
        for f in ("video.mp4","subtitles.srt","subtitles.vtt"):
            review(f,(root/f).read_bytes())
    else:
        goal=int(sys.argv[1])
        import math
        lines=p.split(body)
        length=sum(len(p.speaker("jata").speak(line)) for line in lines)/p.RATE
        spec["script"]="\n".join([body]*math.ceil(goal/length))
        actual=run(root,spec)
        assert goal<=actual<goal+length+1
