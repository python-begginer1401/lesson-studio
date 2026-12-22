"""Exercise the server-only deployment on an empty CI volume with synthetic text."""
import json,ssl,urllib.request as u,urllib.error,uuid,time,os
from pathlib import Path
ctx=ssl._create_unverified_context()  # Only Caddy's self-signed loopback CI certificate.
token=Path(os.environ['STUDIO_RENDER_TOKEN_PATH']).read_text().strip()
user=str(uuid.uuid4())
def rpc(action,**kwargs):
    body=json.dumps(dict(user=user,action=action,**kwargs)).encode()
    req=u.Request('https://localhost/studio/v1',data=body,headers={
            "Content-Type":"application/json","Authorization":"Bearer "+token})
    with u.urlopen(req,context=ctx,timeout=15) as res:
        return json.load(res)
assert rpc("list")["jobs"]==[]
data=dict(title="درس",script="السَّلَامُ عَلَيْكُمْ.",avatar="zainab",mode="slides",
          voice="jata",size="normal",background=True,captions=True,dictionary={},
          request_id=str(uuid.uuid4()))
job=rpc("submit",**data)["id"]
assert job==rpc("submit",**data)["id"]
for i in range(80):
    item=rpc("list")["jobs"][0]
    if item["status"]=="completed":
        break
    assert item["status"]!="failed"
    time.sleep(1)
assert item["status"]=="completed"
links=rpc("links",id=job)["links"]
for name,prefix in [("video.mp4",b"ftyp"),("narration.wav",b"RIFF"),("subtitles.srt",b"-->"),("subtitles.vtt",b"WEBVTT")]:
    with u.urlopen("https://localhost"+links[name],context=ctx,timeout=10) as response:
        assert prefix in response.read(64)
try:
    u.urlopen("https://localhost"+links["video.mp4"].split("?")[0],context=ctx)
    raise AssertionError("Expected unsigned download rejection")
except urllib.error.HTTPError as exc:
    assert exc.code==403
assert rpc("delete",id=job)["id"]==job
print("HTTPS worker accepted one job, produced four downloads, rejected unsigned access and deleted the fixture.")
