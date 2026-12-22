"""Optional object-volume adapter for Hugging Face Spaces, one replica.

Keep SQLite/locking on local disk. The bucket contains alternating logical
snapshots plus immutable checkpoint pairs. Never open SQLite on an object mount.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

MOUNT=os.getenv("STUDIO_BUCKET")
TABLES=("jobs","sessions","login_failures","members","links","notices","identities","workspace","speech_usage")
JOB=re.compile(r"[0-9a-f]{32}")
CHECKPOINT=re.compile(r"[av][0-9]{6}\.(?:wav|mp4|json)")
FINAL={"poster.jpg","video.mp4","subtitles.srt","subtitles.vtt","metrics.json"}


def bucket():
    p=Path(MOUNT)
    if not p.is_dir() or p.is_symlink():
        raise OSError("Missing private mount")
    if (os.getenv("HF_SPACE_ID") or os.getenv("SPACE_ID")) and not p.is_mount():
        raise OSError("Missing bucket mount")
    return p


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def copy(source,dest):
    dest.parent.mkdir(exist_ok=True,parents=True)
    if not dest.exists() or digest(source)!=digest(dest):
        with source.open("rb") as src, dest.open("wb") as dst:
            shutil.copyfileobj(src,dst,1024*1024)
        if digest(source)!=digest(dest):
            raise OSError("Storage integrity failure")


def persist(path):
    if not MOUNT:
        return
    job=path.parent.name
    if not JOB.fullmatch(job) or not (CHECKPOINT.fullmatch(path.name) or path.name in FINAL or path.name=="narration.wav"):
        raise OSError("Invalid object")
    copy(path,bucket()/job/path.name)


def snapshot(con):
    if not MOUNT:
        return
    seq=con.execute("UPDATE generation SET n=n+1 RETURNING n").fetchone()[0]
    payload={t:[list(r) for r in con.execute("SELECT * FROM "+t)] for t in TABLES}
    payload["seq"]=seq
    raw=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
    target=bucket()/f"catalog-{seq%2}.json"
    data=hashlib.sha256(raw).hexdigest().encode()+b"\n"+raw
    target.write_bytes(data)
    if data!=target.read_bytes():
        raise OSError("Catalog not durable")


def restore(con,root):
    if not MOUNT:
        return
    p=bucket()
    snapshots=[]
    existing=0
    for i in (0,1):
        file=p/f"catalog-{i}.json"
        if not file.exists():
            continue
        existing+=1
        sha,_,raw=file.read_bytes().partition(b"\n")
        if hashlib.sha256(raw).hexdigest().encode()==sha:
            snapshots.append(json.loads(raw))
    if not snapshots:
        if existing or any(JOB.fullmatch(d.name) for d in p.iterdir()) or con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]:
            raise OSError("Missing valid catalog")
        snapshot(con)
        return
    data=max(snapshots,key=lambda d:d["seq"])
    if data["seq"]<con.execute("SELECT n FROM generation").fetchone()[0]:
        raise OSError("Mount catalog behind disk")
    con.execute("UPDATE generation SET n=?",(data["seq"],))
    for name in TABLES:
        con.execute("DELETE FROM "+name)
        for row in data.get(name,[]):
            if name=="jobs" and len(row)==12:
                row.append("")
            con.execute("INSERT INTO "+name+" VALUES("+",".join("?" for _ in row)+")",row)
    for job,status in con.execute("SELECT id,status FROM jobs").fetchall():
        if not JOB.fullmatch(job):
            raise OSError("Invalid job id")
        source=p/job
        if status=="completed":
            if not all((source/k).is_file() for k in FINAL):
                raise OSError("Incomplete stored export")
        elif source.is_dir():
            for file in source.iterdir():
                if CHECKPOINT.fullmatch(file.name):
                    copy(file,root/job/file.name)


def deliver(root,job,file):
    if (file not in FINAL and file!="narration.wav") or not JOB.fullmatch(job):
        raise FileNotFoundError()
    return (bucket() if MOUNT else root)/job/file


def sweep(known,now):
    if not MOUNT:
        return
    for folder in bucket().iterdir():
        if not JOB.fullmatch(folder.name) or not folder.is_dir():
            continue
        row=known.get(folder.name)
        if not row or row["status"]=="completed" or (row["status"] in ("failed","cancelled") and row["updated"]<now-30*86400):
            for file in folder.iterdir():
                if CHECKPOINT.fullmatch(file.name) or (not row and (file.name in FINAL or file.name=="narration.wav")):
                    file.unlink(missing_ok=True)
