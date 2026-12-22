"""Private server-to-server boundary for authenticated TanStack Start requests."""
import hashlib
import hmac
import json
import os
import re
import time
from urllib.parse import parse_qs
import uuid

import accounts
import jobs
from jobs import Fault
import pipeline
import storage

FILES=("video.mp4","narration.wav","subtitles.srt","subtitles.vtt")
EXPIRY=900


def secret():
    value=accounts.setting("STUDIO_RENDER_TOKEN")
    if len(value)<40:
        raise Fault("unavailable",503)
    return value.encode()


def sign(path,until):
    return hmac.new(secret(),f"{path}\n{until}".encode(),hashlib.sha256).hexdigest()


def media(env):
    path=env["PATH_INFO"]
    m=re.fullmatch(r"/download/([0-9a-f]{32})/([a-z0-9.]+)",path)
    if not m or m[2] not in FILES:
        raise Fault("missing",404)
    args=parse_qs(env.get("QUERY_STRING",""),max_num_fields=3)
    until=int(args.get("until",["0"])[0])
    if not time.time()<until<=time.time()+EXPIRY or not hmac.compare_digest(
            sign(path,until),args.get("signature",[""])[0]):
        raise Fault("expired",403)
    if jobs.lookup(m[1])["status"]!="completed":
        raise Fault("missing",404)
    return storage.deliver(jobs.ROOT,m[1],m[2])


def handle(env):
    if not hmac.compare_digest(env.get("HTTP_AUTHORIZATION","").encode(),b"Bearer "+secret()):
        raise Fault("denied",403)
    if env.get("CONTENT_TYPE","").split(";")[0]!="application/json":
        raise Fault("invalid",415)
    length=int(env.get("CONTENT_LENGTH") or 0)
    if not 0<length<=550000:
        raise Fault("invalid",413)
    data=json.loads(env["wsgi.input"].read(length))
    if not isinstance(data,dict):
        raise Fault("invalid")
    account="cloud:"+str(uuid.UUID(str(data.get("user"))))
    action=data.get("action")
    if action=="list":
        return {"avatars":jobs.AVATAR_READY,"voices":[v for v in pipeline.VOICES if v in ("jata","nf2","sf1")],
                "jobs":[{k:j[k] for k in ("title","status","id","done","total","mode","duration","error")}
                        for j in jobs.listing(account)]}
    if action=="submit":
        if data.get("voice") not in ("jata","nf2","sf1") or data.get("draft"):
            raise Fault("invalid")
        return {"id":jobs.submit(data,account)}
    jid=data.get("id")
    if not isinstance(jid,str) or not re.fullmatch("[a-f0-9]{32}",jid):
        raise Fault("invalid")
    job=jobs.lookup(jid)
    if job["owner"]!=account:
        raise Fault("missing",404)
    if action in ("cancel","retry","delete"):
        jobs.change(jid,action)
        return {"id":jid}
    if action=="links" and job["status"]=="completed":
        expiry=int(time.time())+EXPIRY
        links={}
        for name in FILES:
            path="/download/"+jid+"/"+name
            links[name]=f"{path}?until={expiry}&signature={sign(path,expiry)}"
        return {"links":links}
    raise Fault("invalid")
