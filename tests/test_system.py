"""The tests use an isolated volume. No real family content is required."""
import contextlib
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
import unittest
import uuid
import zipfile
from unittest import mock

import extract
import jobs
import pipeline
import server


def script(**kwargs):
    return dict(dict(title="درس",script="السَّلَامُ عَلَيْكُمْ، أَهْلًا بِكُمْ فِي دَرْسِنَا اليَوْمَ.",
                     avatar="fatima",mode="slides",voice="jata",background=True,size="normal",
                     dictionary={},captions=True,request_id=str(uuid.uuid4())),**kwargs)


class Suite(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.original=jobs.ROOT
        jobs.ROOT=Path(self.directory.name)
        self.addCleanup(setattr,jobs,"ROOT",self.original)
        jobs.initialize()
        server.ORIGIN="https://test.invalid"
        server.password=secrets.token_hex(17).encode()
        self.cookie=""

    def call(self,method,path,body=None,origin=None,extra=None):
        raw=json.dumps(body or {}).encode()
        env=dict(HTTP_HOST="test.invalid",HTTP_ORIGIN=origin or server.ORIGIN,HTTP_COOKIE=self.cookie,
                 CONTENT_TYPE="application/json",CONTENT_LENGTH=str(len(raw)),
                 REQUEST_METHOD=method,PATH_INFO=path,**{"wsgi.input":io.BytesIO(raw)})
        env.update(extra or {})
        headers=[]
        b=b"".join(server.app(env,lambda status,h:headers.extend([status,dict(h)])))
        if "Set-Cookie" in headers[1]:
            self.cookie=headers[1]["Set-Cookie"].split(";")[0]
        return int(headers[0][:3]),b

    def test_auth(self):
        self.assertEqual(self.call("GET","/api/jobs")[0],401)
        self.assertEqual(self.call("GET","/avatars/fatima.jpg")[0],401)
        self.assertEqual(self.call("POST","/api/login",{"password":server.password.decode()},"https://bad.invalid")[0],403)
        self.assertEqual(self.call("POST","/api/login",{"password":"wrong"})[0],401)
        self.assertEqual(self.call("POST","/api/login",{"password":server.password.decode()})[0],200)
        self.assertEqual(self.call("GET","/api/jobs")[0],200)
        self.assertEqual(self.call("GET","/../server.py")[0],404)
        self.assertEqual(self.call("POST","/api/logout")[0],200)
        self.assertEqual(self.call("GET","/api/jobs")[0],401)

    def test_failure_modes(self):
        with self.assertRaises(jobs.Fault):
            jobs.submit(script(script=" "))
        with self.assertRaises(jobs.Fault):
            jobs.submit(script(avatar="../../etc"))
        # Simulate a full volume, a model timeout and loss of process.
        with mock.patch("jobs.LIMIT",0),self.assertRaises(jobs.Fault):
            jobs.submit(script())
        a=jobs.submit(script())
        self.assertEqual(a,jobs.claim())
        with mock.patch("pipeline.render",side_effect=subprocess.TimeoutExpired("model",30)):
            jobs.work(a)
        self.assertEqual(jobs.lookup(a)["error"],"timeout")
        self.assertIsNone(jobs.claim())
        jobs.change(a,"cancel")
        jobs.change(a,"retry")
        jobs.claim()
        with mock.patch("pipeline.render",side_effect=RuntimeError("simulated inference failure")):
            jobs.work(a)
        self.assertEqual(jobs.lookup(a)["status"],"waiting")
        self.assertEqual(jobs.lookup(a)["attempts"],1)
        jobs.change(a,"cancel")
        self.assertEqual(jobs.lookup(a)["status"],"cancelled")
        jobs.change(a,"delete")
        self.assertEqual(jobs.listing(),[])

    def test_lost_response_and_recovery(self):
        # Lost response: same request ID, same payload. A second active ID also deduplicates.
        v=script()
        first=jobs.submit(v)
        self.assertEqual(jobs.submit(v),first)
        self.assertEqual(jobs.submit(script()),first)
        self.assertEqual(jobs.claim(),first)
        self.assertIsNone(jobs.claim())
        jobs.set_state(first,"animation",2,8)
        jobs.initialize()
        jobs.recover()
        self.assertEqual(jobs.claim(),first)
        self.assertEqual(len(jobs.listing()),1)

    def test_docs(self):
        value="بِسْمِ اللَّهِ\nدرس"
        self.assertEqual(extract.extract("txt",value.encode()),value)
        stream=io.BytesIO()
        xml='''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{}</w:body></w:document>'''
        with zipfile.ZipFile(stream,"w") as archive:
            archive.writestr("word/document.xml",xml.format("".join(f"<w:p><w:r><w:t>{s}</w:t></w:r></w:p>" for s in value.splitlines())))
        self.assertEqual(extract.extract("docx",stream.getvalue()),value)
        with self.assertRaises(ValueError):
            extract.extract("pdf",b"bad")
        with self.assertRaises(zipfile.BadZipFile):
            extract.extract("docx",b"bad")
        with self.assertRaises(ValueError):
            extract.extract("txt",b"\0binary")

    def test_preserve(self):
        text="أَهْلًا بِكُمْ. الآيةُ الأولى،\nثم الثانيةُ! "*800
        self.assertEqual(" ".join(pipeline.split(text))," ".join(text.split()))
        self.assertEqual(pipeline.spoken("علم وعلم",{"علم":"عِلْم"}),"عِلْم وعلم")
        self.assertEqual(pipeline.stamp(3600*24000),"01:00:00,000")
        self.assertEqual(pipeline.stamp(1800*24000,True),"00:30:00.00")

    @unittest.skipUnless(os.getenv("JATA_MODEL_DIR"),"requires a real installed speaker")
    def test_resume_real_media(self):
        spec=script(script=script()["script"]+"\n"+script()["script"])
        jid=jobs.submit(spec)
        self.assertEqual(jobs.claim(),jid)
        folder=jobs.ROOT/jid
        class Interrupted(Exception):
            pass
        def cut(status,done,total):
            jobs.set_state(jid,status,done,total)
            if status=="narration" and done==1:
                raise Interrupted
        with self.assertRaises(Interrupted):
            pipeline.render(folder,spec,cut)
        checkpoint=folder/"a000000.wav"
        then=checkpoint.stat().st_mtime_ns
        jobs.recover()
        jobs.work(jobs.claim())
        self.assertEqual(jobs.lookup(jid)["status"],"completed")
        self.assertEqual(then,checkpoint.stat().st_mtime_ns)
        self.assertGreater((folder/"video.mp4").stat().st_size,9000)
        self.call("POST","/api/login",{"password":server.password.decode()})
        url="/api/jobs/"+jid+"/video.mp4"
        self.assertEqual(self.call("GET",url,extra={"HTTP_RANGE":"bytes=0-19"}),
                         (206,(folder/"video.mp4").read_bytes()[:20]))
        self.assertEqual(self.call("GET",url,extra={"HTTP_RANGE":"bytes=-0"})[0],416)
        jobs.cleanup()
        self.assertFalse(checkpoint.exists())
        self.assertTrue((folder/"video.mp4").exists())
        jobs.change(jid,"delete")
        self.assertEqual(self.call("GET",url)[0],404)
        jobs.cleanup()
        self.assertFalse(folder.exists())


class MountedStorage(unittest.TestCase):
    def test_ephemeral_disk_loss(self):
        import storage
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with mock.patch.object(storage,"MOUNT",str(root)),mock.patch.object(jobs,"ROOT",root/"disk"):
                jobs.initialize()
                job=jobs.submit(script())
                jobs.claim()
                piece=jobs.ROOT/job/"a000000.wav"
                piece.parent.mkdir()
                piece.write_bytes(b"fixture")
                storage.persist(piece)
                shutil.rmtree(jobs.ROOT)
                jobs.initialize()
                jobs.recover()
                self.assertEqual(jobs.claim(),job)
                self.assertEqual(piece.read_bytes(),b"fixture")
                jobs.change(job,"cancel")
                jobs.change(job,"delete")
                jobs.cleanup()
                self.assertFalse((root/job/piece.name).exists())
                shutil.rmtree(jobs.ROOT)
                jobs.initialize()
                self.assertEqual(jobs.listing(),[])
