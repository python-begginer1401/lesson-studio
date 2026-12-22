"""Public synthetic fixture, executed only inside an isolated acceptance container."""
import json
import uuid
import jobs

assert jobs.AVATAR_READY
jobs.initialize()
job=jobs.submit(dict(request_id=str(uuid.uuid4()),avatar="zainab",voice="jata",
                     title="درس تجريبي",script="السَّلَامُ عَلَيْكُمْ.",
                     mode="avatar",size="large",captions=True,background=True,dictionary={}))
assert jobs.claim()==job
jobs.work(job)
row=jobs.lookup(job)
print("Avatar fixture",row["status"],row["duration"],row["error"])
assert row["status"]=="completed"
root=jobs.ROOT/job
print((root/"metrics.json").read_text())
assert "السَّلَامُ عَلَيْكُمْ." in (root/"subtitles.srt").read_text()
