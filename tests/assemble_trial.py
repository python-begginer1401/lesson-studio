"""Join fixed test clips, check timing, decoded motion and the actual audio."""
import wave,subprocess,base64,json
from pathlib import Path
from datetime import timedelta
def stamp(n): return "0"+str(timedelta(milliseconds=n//24)).split('.')[0]+f",{n//24%1000:03d}"
n=0
concat=[]
srt=[]
with wave.open("Zainab.wav","wb") as dest:
    dest.setparams((1,2,24000,0,"NONE",""))
    for i in range(5):
        with wave.open(f"{i}.wav","rb") as src:
            count=src.getnframes()
            assert count%960==0
            dest.writeframes(src.readframes(count))
        concat.append(f"file '{i}.mp4'\n")
        srt.append(f"{i+1}\n{stamp(n)} --> {stamp(n+count)}\n{Path(f'{i}.txt').read_text()}\n\n")
        n+=count
Path("Zainab.srt").write_text("".join(srt))
Path("seq.txt").write_text("".join(concat))
def run(cmd):
    return subprocess.check_output(cmd.split())
run("ffmpeg -v error -f concat -safe 1 -i seq.txt -i Zainab.wav -c:v copy -c:a aac -b:a 96k -movflags +faststart Zainab.mp4")
detail=json.loads(run("ffprobe -v error -show_streams -of json Zainab.mp4"))
v,a=detail["streams"]
assert v["codec_name"]=="h264" and a["codec_name"]=="aac"
assert int(v["nb_frames"])*960==n and n>=360000
assert abs(float(a["duration"])-n/24000)<.043
print(v["width"],v["height"],v["nb_frames"],v["duration"],a["duration"])
run("ffmpeg -v error -xerror -i Zainab.mp4 -f null -")
import numpy as np
for label,crop in [("mouth","120:58:584:204"),("eyes","154:48:560:135"),("wall","154:48:0:10")]:
    px=np.frombuffer(run("ffmpeg -v error -i Zainab.mp4 -vf crop="+crop+" -pix_fmt gray -f rawvideo -"),np.uint8)
    changes=np.abs(np.diff(px.reshape(n//960,-1).astype(np.int16),axis=0)).mean(1)
    print(label,"interframe mean, max",changes.mean(),changes.max())
    if label=="mouth": assert changes.max()>1
# Return the small CI fixture for inspection via the same channel as layout_review.py.
for name in ("Zainab.mp4","Zainab.srt"):
    b=base64.b64encode(Path(name).read_bytes()).decode()
    for offset in range(0,len(b),6000): print("REVIEW",name,offset,b[offset:offset+6000])
