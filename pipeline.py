"""Headless rendering. Every boundary is on the same 24 kHz sample timeline."""
import functools
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import wave
import numpy as np

from jata_voice import JataVoice
import storage
import azure_voice

BASE = Path(__file__).resolve().parent
PORTRAITS = BASE / "public/avatars"
AVATARS = {p.stem for p in PORTRAITS.glob("*.jpg")}
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
RATE, FPS, STEP = 24000, 25, 960
FONT = os.environ.get("LESSON_FONT", "Noto Sans Arabic")
REV = "pcm24-v4"
VOICES = ["jata"] + (list(azure_voice.VOICES) if azure_voice.cap() else [])
if os.getenv("TINY_MODEL_DIR"):
    VOICES.extend(["nf2", "sf1"])


@functools.lru_cache(1)
def speaker(voice):
    if voice in azure_voice.VOICES:
        return azure_voice.AzureVoice(voice)
    if voice == "jata":
        return JataVoice()
    if voice in VOICES:
        from tiny_voice import TinyVoice
        return TinyVoice(voice)
    raise ValueError("Unavailable speaker")


def split(text, limit=185):
    """Pack phrases into sentences without replacing marks or dropping words."""
    parts = []
    for line in text.splitlines():
        block = ""
        for word in line.split():
            if len(word) > 100:
                raise ValueError("Long unbroken word")
            if block and (len(block)+len(word)+1 > limit or
                          re.search(r'[.!?؟…][»”"]?$', block) or
                          (len(block) > 90 and block.endswith(("،", "؛", ",")))):
                parts.append(block)
                block = ""
            block = (block+" "+word).strip()
        if block:
            parts.append(block)
    if not parts or " ".join(parts) != " ".join(text.split()):
        raise ValueError("Coverage")
    return parts


def spoken(text, mapping):
    if not mapping:
        return text
    keys = "|".join(map(re.escape, sorted(mapping, key=len, reverse=True)))
    return re.sub(r"(?<![\wً-ْٰ])(?:"+keys+r")(?![\wً-ْٰ])", lambda m: mapping[m[0]], text)


def protect(left,right):
    plain = lambda s: re.sub("[ً-ْٰ]","",s)
    return bool(re.search(r"(?:^|\s)(?:عليه|عليها|عليهما|عليهم|عليهن)$",plain(left))
                and plain(right).startswith("السلام"))


def cue_groups(text):
    tokens = text.split()
    groups = []
    start = 0
    for i, token in enumerate(tokens):
        phrase = " ".join(tokens[start:i+1])
        if i+1<len(tokens) and protect(token,tokens[i+1]):
            continue
        if (len(phrase) > 48 or i-start >= 8 or
            (len(phrase) >= 26 and token.endswith(("،", ",", "؛", "؟", "."))) or
            i == len(tokens)-1):
            groups.append((start, phrase))
            start = i+1
    if len(groups) > 1 and len(groups[-1][1]) < 12:
        a, last = groups.pop()
        groups[-1] = groups[-1][0], groups[-1][1]+" "+last
    return groups


def cues_for(text, words, count):
    tokens=text.split()
    groups=cue_groups(text)
    if len(words) != len(tokens):
        if len(groups)>1:
            raise ValueError("Multiple captions require measured word boundaries")
        return [(0,count,text)]
    starts = [round(words[i][1]*RATE) for i, _ in groups] + [count]
    if any(x>=y for x,y in zip(starts,starts[1:])):
        raise ValueError("Invalid word clock")
    starts[0] = 0
    return [(starts[i], starts[i+1], phrase) for i, (_, phrase) in enumerate(groups)]


def put(path, raw):
    tmp = path.with_suffix(path.suffix+".new")
    with tmp.open("wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def cached(path, key):
    try:
        meta = json.loads(path.with_suffix(".json").read_bytes())
        if key == meta["key"] and meta["sha"] == sha(path):
            return meta
    except (OSError, KeyError, ValueError):
        pass


def record(path, key, **metadata):
    meta = dict(key=key, sha=sha(path), **metadata)
    put(path.with_suffix(".json"), json.dumps(meta).encode())
    storage.persist(path)
    storage.persist(path.with_suffix(".json"))
    return meta


def wav(path, raw):
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        f.writeframes(raw)


def synth(path, text, spec):
    voice = spec["voice"]
    phrase = spoken(text, spec["dictionary"])
    key = hashlib.sha256(repr((REV, voice, text, phrase)).encode()).hexdigest()
    info = cached(path, key)
    if info:
        return info
    pcm, words = speaker(voice).speak_timed(phrase)
    # If a number, pronunciation or ligature changed the token count, capture
    # the actual audio length of each cue rather than interpolating positions.
    if len(words)!=len(text.split()) and len(text.split())>1:
        grouped=cue_groups(text)
        if len(grouped)>1:
            blocks,real=[],[]
            tick=0
            for _,label in grouped:
                chunk=speaker(voice).speak(spoken(label,spec["dictionary"]))
                blocks.append(chunk)
                real.append((tick,tick+len(chunk),label))
                tick+=len(chunk)
            pcm=np.concatenate(blocks)
        else:
            real=[(0,len(pcm),text)]
    else:
        real=cues_for(text,words,len(pcm))
    if len(pcm) < 1000 or not np.isfinite(pcm).all() or np.abs(pcm).max() > 1:
        raise ValueError("PCM")
    raw = (pcm * 32767).round().astype("<i2").tobytes()
    tmp = path.with_suffix(".part")
    wav(tmp, raw)
    tmp.replace(path)
    return record(path, key, samples=len(pcm), cues=real,
                  aligned=len(words) == len(text.split()))


def stamp(n, ass=False):
    ticks = round(n*(100 if ass else 1000)/RATE)
    t, frac = divmod(ticks, 100 if ass else 1000)
    s = f"{t//3600:02}:{(t//60)%60:02}:{t%60:02}"
    return s+(f".{frac:02}" if ass else f",{frac:03}")


def linebreak(text):
    if len(text) <= 31:
        return text
    n = min((i for i,x in enumerate(text) if x == " " and not protect(text[:i],text[i+1:])),
            key=lambda i:abs(i-len(text)/2), default=None)
    return text if not n else text[:n]+"\n"+text[n+1:]


def subtitles(cues, root):
    srt, vtt = [], ["WEBVTT\n\n"]
    for i,(a,b,text) in enumerate(cues,1):
        timing = f"{stamp(a)} --> {stamp(b)}"
        srt.append(f"{i}\n{timing}\n{linebreak(text)}\n\n")
        import html
        vtt.append(timing.replace(",",".")+"\n"+html.escape(linebreak(text),quote=False)+"\n\n")
    put(root/"subtitles.srt", "".join(srt).encode())
    put(root/"subtitles.vtt", "".join(vtt).encode())


def esc(text):
    if re.search("[ء-ي]",text):
        text = "\n".join("\u202b"+s+"\u200f\u202c" for s in text.split("\n"))
    return text.replace("\\\\","\\\u200b").replace("{","\\{").replace("}","\\}").replace("\n",r"\N")


def compose(cues, spec, samples):
    slides = spec["mode"] == "slides"
    size = 61 if spec["size"] == "large" else 54
    bg = spec["background"]
    data = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
ScaledBorderAndShadow: yes
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
"""
    for name,pt,clr,outline,edge,align,margin in [
        ("Heading",48,"94CFEE","00162414",0,5,50),
        ("Body",size+4,"FFFFFF","30162414",0,5,48),
        ("Caption",size,"FFFFFF","40140F0C" if bg else "00140F0C",8 if bg else 2,2,51)]:
        border = 3 if name=="Caption" and bg else 1
        data += f"Style: {name},{FONT},{pt},&H00{clr},&H00FFFFFF,&H{outline},&H90000000,0,0,0,0,100,100,0,0,{border},{edge},0,{align},65,65,{margin},1\n"
    data+="[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    def add(a,b,style,control,text):
        return f"Dialogue: 0,{stamp(a,True)},{stamp(b,True)},{style},,0,0,0,,{control}{esc(text)}\n"
    if slides:
        title = spec["title"] or "استوديو الدروس"
        if len(title)>50:
            title = title[:49]+"…"
        data += add(0,samples,"Heading",r"{\pos(862,135)}",linebreak(title))
    for a,b,text in cues:
        if slides:
            data += add(a,b,"Body",r"{\an5\pos(862,369)\fad(130,90)\q2}",linebreak(text))
        elif spec["captions"]:
            data += add(a,b,"Caption","",linebreak(text))
    return data


def ff(args, cwd, timeout=900):
    return subprocess.run([FFMPEG,"-nostdin","-v","error","-y","-threads","2",*args],
                          cwd=cwd, timeout=timeout, capture_output=True, check=True).stdout


def movie(root, idx, spec, path, start, frames, raw, cues):
    """The avatar never restarts at caption boundaries. Use bounded visual blocks."""
    slide = spec["mode"] == "slides"
    key = hashlib.sha256(repr((REV, spec["avatar"],spec["mode"],spec["captions"],spec["size"],
        spec["background"],spec["title"],cues,start,frames)).encode()+raw).hexdigest()
    if cached(path,key):
        return
    put(root/"layout.ass",compose(cues,spec,frames*STEP).encode())
    if slide:
        args = ["-framerate","25","-i",str(PORTRAITS/(spec["avatar"]+".jpg"))]
        filters = ("scale=-2:618,crop=400:618,pad=1280:720:48:50:color=0x18372E,"
                   "drawbox=x=48:y=50:w=400:h=618:c=0xB49A70@0.72:t=2,"
                   "drawbox=x=797:y=216:w=130:h=2:c=0xB49A70@0.7:t=fill,"
                   "drawbox=x=520:y=644:w=684:h=2:c=0xB49A70@0.4:t=fill,loop=loop=-1:size=1:start=0,setpts=N/(25*TB),")
    else:
        wav(root/"input.wav",raw)
        env = {**os.environ, "MOTION_AVATARS":str(PORTRAITS)}
        motion = [sys.executable,str(BASE/"motion/render.py"),"--avatar",spec["avatar"],
                  "--audio","input.wav","--output","motion.mp4","--offset-frames",str(start),
                  "--seed",root.name,"--device",os.getenv("MOTION_DEVICE","cpu")]
        subprocess.run(motion,cwd=root,env=env,check=True,timeout=5400,capture_output=True)
        args = ["-i","motion.mp4"]
        filters = "fps=25,scale=1280:720,"
    ff([*args,"-vf",filters+"setsar=1,ass=layout.ass:shaping=complex,format=yuv420p",
        "-frames:v",str(frames),"-an","-c:v","libx264","-threads","2","-preset","veryfast",
        "-pix_fmt","yuv420p","-colorspace","bt709","-color_primaries","bt709",
        "-color_trc","bt709","-crf","19","-video_track_timescale","24000","partial.mp4"],root)
    (root/"partial.mp4").replace(path)
    record(path,key,frames=frames)


def verify(path,samples,frames):
    """Decode both streams; a short stream or a mismatched clock is a failed render."""
    report = ff(["-xerror","-i",str(path),"-map","0:v:0","-an","-fps_mode","passthrough",
                 "-progress","pipe:1","-f","null","-"],path.parent,3600).decode()
    actual = int(re.findall(r"^frame=(\d+)",report,re.M)[-1])
    # Count PCM bytes on disk rather than loading an entire lecture.
    with tempfile.TemporaryFile(dir=path.parent) as out:
        subprocess.run([FFMPEG,"-nostdin","-v","error","-xerror","-i",str(path),"-map","0:a:0",
                        "-vn","-ac","1","-ar",str(RATE),"-f","s16le","-"],stdout=out,
                       stderr=subprocess.PIPE,timeout=1200,check=True)
        decoded = out.tell()//2
    if actual != frames or not samples <= decoded < samples+2048 or not 0<=frames*STEP-samples<STEP:
        raise RuntimeError(f"A/V mismatch frames={actual}/{frames} audio={decoded}/{samples}")
    return {"frames":actual,"decoded":decoded,"source":samples}


def render(root,spec,progress):
    root = Path(root).resolve()
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    parts = split(spec["script"])
    if spec["voice"] in azure_voice.VOICES:
        parts=[label for t in parts for _,label in cue_groups(t)]
    points, files, samples = [], [], 0
    for i, text in enumerate(parts):
        progress("narration",i,len(parts))
        path = root/f"a{i:06}.wav"
        info = synth(path,text,spec)
        points.extend((samples+a,samples+b,s) for a,b,s in info["cues"])
        files.append((path,samples,info["samples"]))
        samples += info["samples"]
    progress("captions",0,1)
    subtitles(points,root)
    if " ".join(x[2] for x in points)!=" ".join(spec["script"].split()):
        raise ValueError("Caption coverage")
    frames = math.ceil(samples/STEP)
    # One audio encode avoids cumulative AAC priming and per-scene video rounding.
    with wave.open(str(root/"narration.wav"),"wb") as narration:
        narration.setparams((1,2,RATE,0,"NONE","not compressed"))
        for path,_,n in files:
            with wave.open(str(path),"rb") as part:
                data = part.readframes(n)
                if len(data)!=n*2:
                    raise RuntimeError("Incomplete checkpoint")
                narration.writeframes(data)
    # One global gain keeps every checkpoint on the same 24 kHz timeline.
    measures=subprocess.run([FFMPEG,"-nostdin","-hide_banner","-i","narration.wav",
        "-af","loudnorm=I=-18:TP=-2:LRA=10:print_format=json","-f","null","-"],
        cwd=root,capture_output=True,timeout=900,check=True).stderr.decode()
    report=json.loads(measures[measures.rindex("{"):])
    integrated,peak=float(report["input_i"]),float(report["input_tp"])
    if not math.isfinite(integrated+peak):
        raise ValueError("No audible speech")
    gain=min(12,-18-integrated,-2-peak)
    ff(["-i","narration.wav","-af",f"volume={gain:.4f}dB","-ar","24000","-ac","1",
        "-c:a","pcm_s16le","balanced.wav"],root)
    (root/"balanced.wav").replace(root/"narration.wav")
    cuts = [0]
    limit = (45 if spec["mode"]=="slides" else 10)*RATE
    for a,b,_ in points:
        if b-cuts[-1]*STEP>=limit and samples-b>RATE:
            cuts.append(round(b/STEP))
    cuts.append(frames)
    timeline = []
    with wave.open(str(root/"narration.wav"),"rb") as src:
        for idx,(start,end) in enumerate(zip(cuts,cuts[1:])):
            progress("animation",idx,len(cuts)-1)
            start_n, end_n = start*STEP,end*STEP
            local = [(max(0,a-start_n),min(end_n,b)-start_n,text) for a,b,text in points
                     if (a+STEP//2)//STEP>=start and (a+STEP//2)//STEP<end]
            path=root/f"v{idx:06}.mp4"
            audio=src.readframes(end_n-start_n).ljust(2*(end_n-start_n),b'\x00')
            movie(root,idx,spec,path,start,end-start,audio,local)
            timeline.append(f"file '{path.name}'\n")
    progress("finalizing",0,1)
    put(root/"sequence.txt","".join(timeline).encode())
    ff(["-f","concat","-safe","1","-i","sequence.txt","-i","narration.wav",
        "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-ar","24000",
        "-b:a","96k","-movflags","+faststart","export.mp4"],root,1800)
    result = verify(root/"export.mp4",samples,frames)
    put(root/"metrics.json",json.dumps(result).encode())
    ff(["-ss","0.25","-i","export.mp4","-frames:v","1","-vf","scale=480:270","poster.jpg"],root)
    (root/"export.mp4").replace(root/"video.mp4")
    return samples/RATE
