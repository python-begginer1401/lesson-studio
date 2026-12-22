"""Optional, disabled by default. No key, text, upstream error or SSML is logged."""
import http.client
import os
import time
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

VOICES = ("ar-SA-ZariyahNeural", "ar-EG-SalmaNeural", "ar-AE-FatimaNeural",
          "en-US-JennyNeural", "en-GB-SoniaNeural")
REGION = "germanywestcentral"


def setting(name):
    path = os.getenv(name+"_FILE")
    return Path(path).read_text().strip() if path else os.getenv(name, "").strip()


def cap():
    if (setting("AZURE_SPEECH_REGION") != REGION or
        os.getenv("STUDIO_AZURE_F0_CONFIRMED") != time.strftime("%Y-%m", time.gmtime()) or
        not setting("AZURE_SPEECH_KEY")):
        return 0
    return min(450000, max(0, int(os.getenv("STUDIO_AZURE_CHAR_LIMIT","0"))))


def reserve(units):
    import jobs
    period=time.strftime("%Y-%m", time.gmtime())
    with jobs.db() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT OR IGNORE INTO speech_usage VALUES(?,0)",(period,))
        if db.execute("UPDATE speech_usage SET used=used+? WHERE period=? AND used+?<=?",
                      (units,period,units,cap())).rowcount != 1:
            raise jobs.Fault("budget",429)


class AzureVoice:
    def __init__(self, name):
        if name not in VOICES or not cap():
            raise ValueError("Speech disabled")
        self.name=name

    def speak(self, text):
        import jobs
        if not 1 <= len(text) <= 500:
            raise ValueError("Length")
        locale=self.name[:5]
        body=(f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{locale}">'
              f'<voice name="{self.name}">{escape(text)}</voice></speak>').encode()
        reserve(len(body))  # Conservative even for Arabic and SSML. Charge retries up front.
        conn=http.client.HTTPSConnection(REGION+".tts.speech.microsoft.com",timeout=35)
        try:
            conn.request("POST","/cognitiveservices/v1",body,headers={
                "Content-Type":"application/ssml+xml","User-Agent":"LessonStudio",
                "Ocp-Apim-Subscription-Key":setting("AZURE_SPEECH_KEY"),
                "X-Microsoft-OutputFormat":"raw-24khz-16bit-mono-pcm"})
            res=conn.getresponse()
            if res.status!=200:
                if res.status>=500:
                    raise OSError("Speech temporarily unavailable")
                raise jobs.Fault("budget" if res.status==429 else "unavailable",503)
            raw=res.read(2880001)
            if len(raw)>2880000 or len(raw)<2000 or len(raw)%2 or raw.startswith(b"RIFF"):
                raise ValueError("PCM length")
            pcm=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
            if abs(pcm).max()<.001:
                raise ValueError("Silent speech")
            return pcm
        finally:
            conn.close()

    def speak_timed(self,text):
        # REST returns no reliable word events. Each request is one displayable cue.
        return self.speak(text), []
