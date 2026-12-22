"""Private same-origin family workspace. TLS is terminated by the reverse proxy."""
import hashlib
import hmac
from http.cookies import SimpleCookie
from http import HTTPStatus
import io
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit
import wave

import jobs
from jobs import Fault
import pipeline
import storage
import accounts
import bridge

BASE=pipeline.BASE
SPACE=os.getenv("HF_SPACE_HOST") or os.getenv("SPACE_HOST")
ORIGIN=("https://"+SPACE if SPACE else os.getenv("STUDIO_ORIGIN","")).rstrip("/")
SESSION="__Host-lesson"
MAX_AGE=30*86400
LIMIT=10*1024*1024
PRIVATE=[("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),
         ("Referrer-Policy","no-referrer"),("Cross-Origin-Resource-Policy","same-origin"),
         ("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'")]
password=None
processing=threading.BoundedSemaphore(1)
worker=None


def check_config():
    global password
    origin=urlsplit(ORIGIN)
    if origin.scheme!="https" or not origin.hostname or origin.path or origin.username or origin.query or origin.fragment:
        raise RuntimeError("Configure a single HTTPS origin")
    path=os.environ.get("STUDIO_PASSWORD_FILE","/run/secrets/studio_password")
    secret=os.environ.pop("STUDIO_PASSWORD",None)
    service_only=os.environ.get("STUDIO_SERVICE_ONLY")=="1"
    if service_only:
        bridge.secret()
    if SPACE and (not storage.MOUNT or not (secret or accounts.owner() or service_only)):
        raise RuntimeError("Private storage and family password must be configured")
    password=None if accounts.owner() or service_only else (secret.encode() if secret else Path(path).read_bytes().rstrip(b"\r\n"))
    if not accounts.owner() and not service_only and not 16<=len(password)<=512:
        raise RuntimeError("A 16 to 512 byte family password is required")
    if jobs.AVATAR_READY:
        os.environ["MOTION_AVATARS"]=str(pipeline.PORTRAITS)
        subprocess.run([sys.executable,str(BASE/"motion/install_models.py"),"--check"],check=True,timeout=300)


def cookie(token,seconds):
    return ("Set-Cookie",f"{SESSION}={token}; HttpOnly; Secure; Path=/; Max-Age={seconds}; SameSite=Strict")


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def logged_in(env):
    cookies=SimpleCookie()
    try:
        cookies.load(env.get("HTTP_COOKIE",""))
    except Exception:
        return None
    if SESSION not in cookies:
        return None
    key=digest(cookies[SESSION].value)
    with jobs.db() as db:
        if db.execute("SELECT digest FROM sessions WHERE digest=? AND expires>unixepoch()",(key,)).fetchone():
            return key


def login(data):
    supplied=data.get("password")
    if not isinstance(supplied,str) or len(supplied)>512:
        raise Fault("login",401)
    ok=not accounts.owner() and password and hmac.compare_digest(supplied.encode(),password)
    with jobs.db() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM login_failures WHERE at<unixepoch()-300")
        if db.execute("SELECT COUNT(*) FROM login_failures").fetchone()[0]>=10:
            raise Fault("busy",429)
        user=accounts.authenticate(db,data) if accounts.owner() else None
        if ok or user:
            token=secrets.token_urlsafe(32)
            db.execute("DELETE FROM sessions WHERE expires<=unixepoch()")
            db.execute("INSERT INTO sessions VALUES(?,unixepoch()+?)",(digest(token),MAX_AGE))
            db.execute("DELETE FROM identities WHERE digest NOT IN (SELECT digest FROM sessions)")
            if user:
                db.execute("INSERT INTO identities VALUES(?,?)",(digest(token),user))
            return cookie(token,MAX_AGE)
        db.execute("INSERT INTO login_failures VALUES(unixepoch())")
    raise Fault("login",401)


def binary(path,env,start,attachment=False):
    size=path.stat().st_size
    a,b=0,size-1
    status=200
    headers=[("Content-Type",mimetypes.guess_type(str(path))[0] or "application/octet-stream"),
             ("Accept-Ranges","bytes"),("Content-Disposition",f'{"attachment" if attachment else "inline"}; filename="{path.name}"')]
    if r:=env.get("HTTP_RANGE"):
        m=re.fullmatch(r"bytes=(\d{0,15})-(\d{0,15})",r)
        if not m or not any(m.groups()):
            raise Fault("range",416)
        if not m[1]:
            a=max(0,size-int(m[2]))
        else:
            a=int(m[1])
            if m[2]:
                b=min(b,int(m[2]))
        if a>b or a>=size:
            raise Fault("range",416)
        status=206
        headers.append(("Content-Range",f"bytes {a}-{b}/{size}"))
    f=path.open("rb")
    start(f"{status} {HTTPStatus(status).phrase}",PRIVATE+headers+[("Content-Length",str(b-a+1))])
    if env["REQUEST_METHOD"]=="HEAD":
        f.close()
        return []
    def chunks():
        with f:
            f.seek(a)
            left=b-a+1
            while left:
                chunk=f.read(min(262144,left))
                if not chunk:
                    break
                yield chunk
                left-=len(chunk)
    return chunks()


def route(env,start):
    method,path=env["REQUEST_METHOD"],env["PATH_INFO"]
    read=method in ("GET","HEAD")
    def answer(obj,status=200,headers=None,ctype="application/json; charset=utf-8"):
        body=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
        start(f"{status} {HTTPStatus(status).phrase}",PRIVATE+(headers or [])+
              [("Content-Type",ctype),("Content-Length",str(len(body)))])
        return [] if method=="HEAD" else [body]
    if env.get("HTTP_HOST")!=urlsplit(ORIGIN).netloc:
        raise Fault("origin",403)
    if path=="/studio/v1" and method=="POST":
        return answer(bridge.handle(env))
    if read and path.startswith("/download/"):
        return binary(bridge.media(env),env,start,True)
    if not read and env.get("HTTP_ORIGIN")!=ORIGIN:
        raise Fault("origin",403)
    if os.getenv("STUDIO_SERVICE_ONLY")!="1" and read and path in ("/","/index.html","/app.js","/style.css"):
        return binary(BASE/"public"/(path[1:] or "index.html"),env,start)
    if read and path=="/health":
        healthy=worker and worker.is_alive()
        return answer({"ok":bool(healthy)},200 if healthy else 503)
    if os.getenv("STUDIO_SERVICE_ONLY")=="1":
        raise Fault("missing",404)
    key=logged_in(env)
    user=accounts.current(key)
    if read and path=="/api/session":
        return answer({"authenticated":user is not None,"accounts":bool(accounts.owner()),"role":accounts.role(user),"voices":pipeline.VOICES,"avatars":jobs.AVATAR_READY})
    if user is None and not (method=="POST" and path in ("/api/login","/api/access","/api/redeem")):
        raise Fault("login",401)
    if read and path in {f"/avatars/{a}.jpg" for a in pipeline.AVATARS}:
        return binary(BASE/"public"/path[1:],env,start)
    data={}
    if method=="POST":
        length=int(env.get("CONTENT_LENGTH") or 0)
        upload=path=="/api/extract"
        if not 0<=length<=(LIMIT if upload else 550000):
            raise Fault("document" if upload else "invalid",413)
        raw=env["wsgi.input"].read(length)
        if not upload:
            if env.get("CONTENT_TYPE","").split(";")[0]!="application/json":
                raise Fault("invalid",415)
            data=json.loads(raw)
            if not isinstance(data,dict):
                raise Fault("invalid")
        if path=="/api/access":
            accounts.issue(data.get("email"),ORIGIN)
            return answer({})
        if path=="/api/redeem":
            accounts.redeem(data)
            return answer({})
        if path=="/api/invite":
            accounts.issue(data.get("email"),ORIGIN,user)
            return answer({})
        if path=="/api/revoke":
            accounts.revoke(user,data.get("email"))
            return answer({})
        if path=="/api/login":
            return answer({},headers=[login(data)])
        if path=="/api/logout":
            with jobs.db() as db:
                db.execute("DELETE FROM sessions WHERE digest=?",(key,))
            return answer({},headers=[cookie("",0)])
        if path=="/api/jobs":
            return answer({"id":jobs.submit(data,user)},202)
        if path in ("/api/extract","/api/voice"):
            if not processing.acquire(False):
                raise Fault("busy",429)
            try:
                if upload:
                    fmt=env.get("HTTP_X_FORMAT")
                    if fmt not in ("docx","pdf","txt"):
                        raise Fault("document")
                    try:
                        value=subprocess.run([sys.executable,str(BASE/"extract.py"),fmt],
                             input=raw,timeout=85,check=True,capture_output=True,start_new_session=True)
                        return answer({"text":value.stdout.decode()})
                    except (subprocess.SubprocessError,ValueError):
                        raise Fault("document")
                voice=data.get("voice")
                if voice not in pipeline.VOICES:
                    raise Fault("unavailable")
                audio=pipeline.speaker(voice).speak("Welcome to our lesson today." if voice.startswith("en-") else "السَّلَامُ عَلَيْكُمْ، أَهْلًا بِكُمْ فِي دَرْسِنَا اليَوْمَ.")
                buf=io.BytesIO()
                with wave.open(buf,"wb") as out:
                    out.setparams((1,2,pipeline.RATE,0,"NONE","not compressed"))
                    out.writeframes((audio*32767).round().astype("<i2").tobytes())
                return answer(buf.getvalue(),ctype="audio/wav")
            finally:
                processing.release()
    if path=="/api/workspace" and (read or method=="POST"):
        with jobs.db() as db:
            if not read:
                db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT revision,data FROM workspace WHERE email=?",(user,)).fetchone()
            rev=row[0] if row else 0
            if read:
                return answer({"revision":rev,"note":json.loads(row[1]) if row else None})
            if data.get("revision")!=rev:
                raise Fault("conflict",409)
            note=data.get("note")
            if note is not None:
                note=jobs.spec_for({**note,"draft":True})
            db.execute("INSERT OR REPLACE INTO workspace VALUES(?,?,?)",
                       (user,rev+1,json.dumps(note,ensure_ascii=False)))
            return answer({"revision":rev+1})
    if read and path=="/api/jobs":
        return answer({"jobs":jobs.listing(user)})
    m=re.fullmatch("/api/jobs/([0-9a-f]{32})(?:/([a-z0-9.]+))?",path)
    if m:
        job,action=m.groups()
        if jobs.lookup(job)["owner"]!=user:
            raise Fault("missing",404)
        if method=="POST" and action=="rename":
            jobs.rename(job,data.get("title"))
            return answer({})
        if method=="DELETE" and not action:
            jobs.change(job,"delete")
            return answer({})
        if method=="POST" and action in ("cancel","retry"):
            jobs.change(job,action)
            return answer({"id":job},202)
        if read and action in jobs.EXPORTS-{"metrics.json"} and jobs.lookup(job)["status"]=="completed":
            return binary(storage.deliver(jobs.ROOT,job,action),env,start,env.get("QUERY_STRING")=="download=1")
    raise Fault("missing",404)


def app(env,start):
    try:
        return route(env,start)
    except Fault as exc:
        code,status=exc.code,exc.status
    except (ValueError,TypeError,KeyError):
        code,status="invalid",400
    except FileNotFoundError:
        code,status="missing",404
    except (OSError,sqlite3.Error):
        code,status="storage",507
    except Exception as e:
        print("API exception",type(e).__name__,flush=True)
        code,status="unavailable",503
    body=json.dumps({"error":code}).encode()
    start(f"{status} {HTTPStatus(status).phrase}",PRIVATE+[("Content-Type","application/json"),("Content-Length",str(len(body)))])
    return [body]


if __name__=="__main__":
    from waitress import serve
    os.umask(0o077)
    check_config()
    jobs.ROOT.mkdir(exist_ok=True,mode=0o700,parents=True)
    handle=jobs.lock()
    jobs.initialize()
    stop=threading.Event()
    worker=threading.Thread(target=jobs.supervise,args=(stop,),daemon=True)
    worker.start()
    def terminate(*_):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,terminate)
    try:
        serve(app,listen="*:8080",threads=6,max_request_body_size=LIMIT+1,channel_timeout=120)
    finally:
        stop.set()
        worker.join(10)
        handle.close()
