import json
import os
import secrets
import unittest
from unittest.mock import patch
import test_system
import accounts
import azure_voice
import jobs
import pipeline


class Family(unittest.TestCase):
    setUp=test_system.Suite.setUp
    call=test_system.Suite.call

    def test_email_family(self):
        owner="teacher@example.invalid"
        relative="family@example.invalid"
        pwd=secrets.token_urlsafe(24)
        with patch.dict(os.environ,STUDIO_OWNER_EMAIL=owner),patch("accounts.mail") as mail:
            def post(path,**body):
                return self.call("POST","/api/"+path,body)[0]
            def code():
                return mail.call_args[0][1].split("#setup=")[1]
            def enter(address):
                self.assertEqual(post("redeem",email=address,password=pwd,token=code()),200)
                self.assertEqual(post("redeem",email=address,password=pwd,token=code()),400)
                self.assertEqual(post("login",email=address,password=pwd),200)
            self.assertEqual(post("access",email=relative),200)
            mail.assert_not_called()
            self.assertEqual(post("access",email=owner),200)
            self.assertEqual(post("redeem",email=relative,password=pwd,token=code()),400)
            enter(owner)
            initial=self.cookie
            self.assertEqual(post("invite",email=relative),200)
            item=test_system.script(draft=True)
            self.assertEqual(post("jobs",**item),202)
            jid=jobs.listing(owner)[0]["id"]
            self.assertEqual(post("workspace",note=item,revision=0),200)
            self.assertEqual(post("workspace",note=None,revision=0),409)
            self.cookie=""
            enter(relative)
            family=self.cookie
            self.assertEqual(post("invite",email="other@example.invalid"),403)
            self.assertEqual(post("revoke",email=owner),403)
            self.assertEqual(post("jobs/"+jid+"/rename",title="test"),404)
            self.assertEqual(self.call("DELETE","/api/jobs/"+jid)[0],404)
            self.assertEqual(json.loads(self.call("GET","/api/jobs")[1])["jobs"],[])
            self.assertIsNone(json.loads(self.call("GET","/api/workspace")[1])["note"])
            self.assertEqual(post("access",email=relative),200)
            new=secrets.token_urlsafe(22)
            self.assertEqual(post("redeem",email=relative,password=new,token=code()),200)
            self.assertEqual(self.call("GET","/api/jobs")[0],401)
            self.assertEqual(post("login",email=relative,password=pwd),401)
            self.assertEqual(post("login",email=relative,password=new),200)
            family=self.cookie
            self.cookie=initial
            self.assertEqual(post("jobs/"+jid+"/rename",title="تجربة"),200)
            self.assertEqual(jobs.listing(owner)[0]["title"],"تجربة")
            self.assertEqual(post("revoke",email=relative),200)
            self.cookie=family
            self.assertEqual(self.call("GET","/api/jobs")[0],401)
            self.assertEqual(post("login",email=relative,password=new),401)

    def test_no_azure_by_default(self):
        with patch.dict(os.environ,{},clear=True),patch("azure_voice.http.client.HTTPSConnection") as service:
            self.assertEqual(azure_voice.cap(),0)
            with self.assertRaises(ValueError):
                azure_voice.AzureVoice(azure_voice.VOICES[0])
            service.assert_not_called()

    def test_azure_contract_mock(self):
        with patch("azure_voice.cap",return_value=400),patch("azure_voice.http.client.HTTPSConnection") as fake:
            conn=fake.return_value
            reply=conn.getresponse.return_value
            reply.status=200
            reply.read.return_value=b"\x00\x20"*24000
            voice=azure_voice.AzureVoice(azure_voice.VOICES[0])
            self.assertEqual(len(voice.speak("<test> & شيء")),24000)
            self.assertIn(b"&lt;test&gt;",conn.request.call_args[0][2])
            with self.assertRaises(jobs.Fault):
                voice.speak("تجربة "*40)
            self.assertEqual(conn.request.call_count,1)

    def test_no_proportional_timings(self):
        with self.assertRaises(ValueError):
            pipeline.cues_for("مرحبا "*25,[],24000)
        self.assertEqual(pipeline.cues_for("١٢٣ كلمة",[],34222),[(0,34222,"١٢٣ كلمة")])
