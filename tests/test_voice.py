"""Arabic speech checks. No network calls. Set JATA_MODEL_DIR for inference."""
import os
from pathlib import Path
import tempfile
import unittest
import unicodedata
import wave

import numpy as np

import jata_voice as jata
from tiny_voice import TinyVoice


class SpeechInput(unittest.TestCase):
    def test_reject_instead_of_skipping(self):
        for bad in ["", "   ", "!!!", "العلم ABC نور", "تعليم 😀", "﴿النور﴾"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                jata.speech_copy(bad)

    def test_ligatures(self):
        cases = [("ﷺ", "صلى الله عليه وسلم"), ("﷽","بسم الله الرحمن الرحيم"),
                 ("ﷻ", "جل جلاله"), ("ص", "ص"), ("ع", "ع")]
        for original, spoken in cases:
            self.assertEqual(jata.MARKS.sub("", jata.speech_copy(original)), spoken)

    def test_numerals(self):
        self.assertEqual(jata.speech_copy("١٢٫٥٪"), "اثنا عشر فاصلة خمسة في المئة")
        self.assertEqual(jata.speech_copy("٢٠٢٦-١٢-٢٢"), jata.speech_copy("2026/12/22"))
        self.assertEqual(jata.speech_copy("٥-٦"), "خمسة إلى ستة")
        self.assertEqual(jata.speech_copy("٠٣"), "صفر ثلاثة")

    def test_missing_speaker(self):
        for wrong in ("am6", "nm2", "sm3", "pm2", "", None, "default"):
            with self.assertRaises(ValueError):
                TinyVoice(wrong)


@unittest.skipUnless(os.environ.get("JATA_MODEL_DIR"), "install the model to run real synthesis")
class JataInference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.voice = jata.JataVoice()

    def test_marks(self):
        for source in ["حُبُّ العِلْمِ نُورٌ.", "السَّلَامُ عَلَيْكُمْ", "قَالَ تَعَالَى", "أَنْ يُقَرِّبَ", "أهلاً", "خالصةً"]:
            vocal = self.voice.vocalize(jata.speech_copy(source))
            letters = jata.CLUSTER.findall(unicodedata.normalize("NFC",source))
            after = jata.CLUSTER.findall(vocal)
            self.assertEqual([a for a,_ in letters], [a for a,_ in after])
            self.assertTrue(all(set(m) <= set(n) for (_,m),(_,n) in zip(letters,after)))

    def test_emphatics(self):
        for left, right in [("سَارَ","صَارَ"),("تِين","طِين"),("دَرَبَ","ضَرَبَ")]:
            self.assertNotEqual(self.voice.frontend.phonemize(left).ids, self.voice.frontend.phonemize(right).ids)

    def test_model_word_intervals(self):
        self.assertEqual(self.voice.tts["voices"][self.voice.speaker], "Female")
        sentence = "السَّلَامُ عَلَيْكُمْ، أَهْلًا بِكُمْ فِي دَرْسِنَا اليَوْمَ."
        samples, spans = self.voice.speak_timed(sentence)
        self.assertEqual(len(spans), len(sentence.split()))
        self.assertTrue(np.isfinite(samples).all())
        self.assertLessEqual(abs(samples).max(), .91)
        end = 0
        for _, left, right in spans:
            self.assertGreaterEqual(left, end)
            self.assertGreater(right, left)
            end = right
        self.assertLessEqual(end, len(samples)/self.voice.sample_rate)

    def test_wave_header(self):
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work) / "voice.wav"
            seconds = self.voice.save("العِلْمُ نُورٌ.", dest)
            with wave.open(str(dest)) as wav:
                self.assertEqual((wav.getframerate(),wav.getnchannels(),wav.getsampwidth()),(24000,1,2))
                self.assertAlmostEqual(wav.getnframes()/24000,seconds)
                self.assertEqual(len(wav.readframes(wav.getnframes())),2*wav.getnframes())


if __name__ == "__main__":
    unittest.main()
