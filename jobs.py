"""Single-host durable queue. Only the supervisor holding the volume lock may recover jobs."""
import contextlib
import errno
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import uuid

import pipeline
import storage

ACTIVE = ("narration","captions","animation","finalizing")
TERMINAL = ("completed","cancelled","failed","draft")
EXPORTS = {"narration.wav","poster.jpg","video.mp4","subtitles.srt","subtitles.vtt","metrics.json"}
AVATAR_READY = os.getenv("ENABLE_AVATARS")=="1"
ROOT = Path(os.environ.get("STUDIO_DATA","/data")).resolve()
LIMIT = int(os.getenv("STUDIO_LIMIT_GB","16")) * 1024**3


class Fault(Exception):
    def __init__(self,code,status=400):
        self.code, self.status = code,status


def initialize():
    ROOT.mkdir(mode=0o700, parents=True,exist_ok=True)
    import accounts
    with db(sync=False) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript("""
        CREATE TABLE IF NOT EXISTS generation (n INTEGER NOT NULL);
        INSERT INTO generation SELECT 0 WHERE NOT EXISTS(SELECT 1 FROM generation);
        CREATE TABLE IF NOT EXISTS jobs (
          id TEXT PRIMARY KEY, request TEXT UNIQUE NOT NULL, spec TEXT NOT NULL,
          created INTEGER NOT NULL, updated INTEGER NOT NULL, status TEXT NOT NULL,
          done INTEGER DEFAULT 0, total INTEGER DEFAULT 0, duration REAL DEFAULT 0,
          error TEXT, attempts INTEGER DEFAULT 0, available INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS queue ON jobs(status,available,created);
        CREATE TABLE IF NOT EXISTS sessions (digest TEXT PRIMARY KEY, expires INTEGER);
        CREATE TABLE IF NOT EXISTS login_failures (at INTEGER);
        """)
        con.executescript(accounts.SCHEMA)
        if not any(r[1]=="owner" for r in con.execute("PRAGMA table_info(jobs)")):
            con.execute("ALTER TABLE jobs ADD COLUMN owner TEXT NOT NULL DEFAULT ''")
        storage.restore(con,ROOT)
        if accounts.owner():
            con.execute("UPDATE jobs SET owner=? WHERE owner=''",(accounts.owner(),))


@contextlib.contextmanager
def db(sync=True):
    con = sqlite3.connect(ROOT/"studio.sqlite",timeout=10)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA synchronous=FULL")
        with con:
            yield con
            if sync and con.total_changes:
                storage.snapshot(con)
    finally:
        con.close()


def spec_for(data):
    spec={k:data.get(k) for k in ("title","script","voice","avatar","mode","captions","size","background","dictionary")}
    if not isinstance(spec["script"],str) or not spec["script"].strip():
        raise Fault("empty")
    if not isinstance(spec["title"],str) or len(spec["title"])>140 or len(spec["script"])>100000:
        raise Fault("invalid")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]",spec["script"]+spec["title"]):
        raise Fault("invalid")
    if (spec["mode"] not in ("avatar","slides") or not isinstance(spec["avatar"],str)
        or spec["avatar"] not in pipeline.AVATARS or spec["voice"] not in pipeline.VOICES
        or spec["size"] not in ("normal","large")
        or any(type(spec[k]) is not bool for k in ("captions","background"))):
        raise Fault("invalid")
    if spec["mode"]=="avatar" and not AVATAR_READY:
        raise Fault("unavailable",409)
    d=spec["dictionary"]
    if not isinstance(d,dict) or len(d)>100:
        raise Fault("invalid")
    for a,b in d.items():
        if any(not isinstance(s,str) or not s.strip() or len(s)>80 or "\n" in s for s in (a,b)):
            raise Fault("invalid")
    if data.get("draft") is not True:
        try:
            from jata_voice import speech_copy
            pieces=pipeline.split(spec["script"])
            if len(pieces)>2500:
                raise ValueError()
            for t in pieces:
                copy=pipeline.spoken(t,d)
                if len(copy)>500:
                    raise ValueError()
                if spec["voice"] not in pipeline.azure_voice.VOICES:
                    speech_copy(copy)
        except ValueError:
            raise Fault("invalid")
    return spec


def safe_space():
    if shutil.disk_usage(ROOT).free < 512*1024**2:
        raise Fault("storage",507)
    used = sum(p.stat().st_size for p in ROOT.glob("*/*") if p.is_file())
    if used >= LIMIT:
        raise Fault("storage",507)


def submit(data,user=""):
    key=data.get("request_id")
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_-]{16,80}",key):
        raise Fault("invalid")
    key=user+"|"+key if user else key
    spec=json.dumps(spec_for(data),ensure_ascii=False,sort_keys=True)
    status="draft" if data.get("draft") is True else "waiting"
    now=int(time.time())
    job=uuid.uuid4().hex
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        prev=con.execute("SELECT id,spec FROM jobs WHERE request=?",(key,)).fetchone()
        if prev:
            if prev["spec"]!=spec:
                raise Fault("invalid",409)
            return prev["id"]
        safe_space()
        if con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]>=250:
            raise Fault("storage",507)
        if status=="waiting":
            prev=con.execute("SELECT id FROM jobs WHERE spec=? AND owner=? AND status NOT IN ('draft','failed','completed','cancelled')",(spec,user)).fetchone()
            if prev:
                return prev["id"]
            if con.execute("SELECT COUNT(*) FROM jobs WHERE status='waiting'").fetchone()[0]>=8:
                raise Fault("busy",429)
        con.execute("INSERT INTO jobs(id,request,spec,created,updated,status,owner) VALUES(?,?,?,?,?,?,?)",
                    (job,key,spec,now,now,status,user))
    return job


def lookup(job):
    with db() as con:
        row=con.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
        if not row:
            raise Fault("missing",404)
        return row


def listing(user=""):
    with db() as con:
        return [{**json.loads(row["spec"]),**{k:row[k] for k in
                ("id","status","created","done","total","duration","error")}}
                for row in con.execute("SELECT * FROM jobs WHERE owner=? ORDER BY created DESC,rowid DESC",(user,))]


def change(job, op):
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row=con.execute("SELECT status FROM jobs WHERE id=?",(job,)).fetchone()
        if not row:
            raise Fault("missing",404)
        s=row[0]
        if op=="cancel" and s not in TERMINAL:
            con.execute("UPDATE jobs SET status='cancelled',updated=unixepoch() WHERE id=?",(job,))
        elif op=="retry" and s in ("cancelled","failed"):
            safe_space()
            con.execute("""UPDATE jobs SET status='waiting',updated=unixepoch(),attempts=0,
                available=0,error=NULL,done=0,total=0 WHERE id=?""",(job,))
        elif op=="delete" and s in TERMINAL:
            con.execute("DELETE FROM jobs WHERE id=?",(job,))
        else:
            raise Fault("busy",409)


def rename(job,title):
    if not isinstance(title,str) or len(title)>140 or re.search(r"[\x00-\x1f]",title):
        raise Fault("invalid")
    with db() as con:
        if not con.execute("UPDATE jobs SET spec=json_set(spec,'$.title',?),updated=unixepoch() "
                           "WHERE id=? AND status IN ('draft','completed','cancelled','failed')",
                           (title.strip(),job)).rowcount:
            raise Fault("busy",409)


def cleanup():
    # Only the supervisor removes directories, never while a child is running.
    with db() as con:
        known={r["id"]:r for r in con.execute("SELECT id,status,updated FROM jobs")}
    storage.sweep(known,time.time())
    for root in ROOT.iterdir():
        if not re.fullmatch("[0-9a-f]{32}",root.name) or not root.is_dir():
            continue
        row=known.get(root.name)
        if row is None:
            shutil.rmtree(root)
        elif row["status"]=="completed" or (row["status"] in ("cancelled","failed")
                                            and row["updated"] < time.time()-30*86400):
            for file in root.iterdir():
                if file.is_file() and file.name not in EXPORTS:
                    file.unlink(missing_ok=True)


def recover():
    with db() as con:
        con.execute("""UPDATE jobs SET status='waiting',done=0,total=0,
          updated=unixepoch() WHERE status IN ('captions','animation','narration','finalizing')""")


def claim():
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row=con.execute("""SELECT id FROM jobs WHERE status='waiting' AND available<=unixepoch()
                            ORDER BY created,rowid LIMIT 1""").fetchone()
        if row:
            con.execute("UPDATE jobs SET status='narration',updated=unixepoch(),error=NULL WHERE id=?",tuple(row))
            return row[0]


def set_state(job,status,done,total,duration=0):
    with db(sync=status=="completed") as con:
        changed=con.execute("""UPDATE jobs SET status=?,done=?,total=?,duration=?,updated=unixepoch()
                               WHERE id=? AND status IN ('narration','animation','captions','finalizing')""",
                             (status,done,total,duration,job)).rowcount
        if not changed:
            raise SystemExit(0)


def failure(job,code,transient=False):
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row=con.execute("SELECT status,attempts FROM jobs WHERE id=?",(job,)).fetchone()
        if not row or row["status"] not in ACTIVE:
            return
        attempts=row["attempts"]+1
        status="waiting" if attempts<=3 and transient else "failed"
        con.execute("""UPDATE jobs SET status=?,attempts=?,error=?,available=?,updated=unixepoch()
                    WHERE id=?""",(status,attempts,code,int(time.time()+5*2**min(attempts,6)),job))


def work(job):
    def progress(stage,done,total):
        if done%10==0 or stage!="narration":
            safe_space()
        set_state(job,stage,done,total)
    try:
        spec=json.loads(lookup(job)["spec"])
        duration=pipeline.render(ROOT/job,spec,progress)
        for name in EXPORTS:
            storage.persist(ROOT/job/name)
        set_state(job,"completed",1,1,duration)
    except Fault as exc:
        failure(job,exc.code)
    except ValueError:
        failure(job,"invalid")
    except subprocess.TimeoutExpired:
        failure(job,"timeout",True)
    except OSError as exc:
        full = exc.errno in (errno.ENOSPC,errno.EDQUOT)
        failure(job,"storage" if full else "render",not full)
    except Exception as exc:
        print("Render error",job,type(exc).__name__,flush=True)
        failure(job,"render",True)


def supervise(stop):
    recover()
    sweep=0
    while not stop.is_set():
        if time.monotonic()>=sweep:
            cleanup()
            sweep=time.monotonic()+(300 if storage.MOUNT else 30)
        job=claim()
        if not job:
            stop.wait(0.8)
            continue
        proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),job],start_new_session=True)
        try:
            while proc.poll() is None:
                if stop.wait(.5):
                    break
                with db() as con:
                    row=con.execute("SELECT status,updated FROM jobs WHERE id=?",(job,)).fetchone()
                if not row or row["status"] not in ACTIVE:
                    break
                if time.time()-row["updated"]>7200:
                    failure(job,"timeout",True)
                    break
        finally:
            if proc.poll() is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(proc.pid,signal.SIGTERM)
                try:
                    proc.wait(6)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()
        if not stop.is_set():
            failure(job,"render",True)
            cleanup()


def lock():
    handle=(ROOT/"queue.lock").open("a")
    fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
    return handle


if __name__=="__main__":
    work(sys.argv[1])
