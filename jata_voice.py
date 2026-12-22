"""Lesson Studio server adapter for Jata-AI/Jata-Talk-Mini (CC BY-NC 4.0).

Install the pinned ONNX and its three phonemizer files at image build time.
Uses the Female preset only. Words returned by speak_timed refer to the speech
copy, so captions should always take their text from the original script.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unicodedata
import wave

import numpy as np
import onnxruntime as ort

REPO = "Jata-AI/Jata-Talk-Mini"
REVISION = "f346ef1e12cb15e53949d0597e01227cb506e3ba"
FILES = {
    "models/jata-talk-mini.onnx": "d86195db9c08517e8173a5df7713140f94e22ff656b031a2b3aa37c015831f49",
    "jata_talk_mini/__init__.py": "0baea8c6631c363b3353d0d0a88dcf2de644529b1df8239e3109a676c8da5947",
    "jata_talk_mini/arabic.py": "3deef09242034cc7744c7559bbfa4c80ea7c910e0a60d9365f7f2b0cd54ff8a7",
    "jata_talk_mini/text.py": "4ec75a6268b816eea57e25072af54ce892016f7d135ed93625aa9a006f326841",
}
MARKS = re.compile("[ً-ْٰ]")
LETTER = r"[ء-غف-يپٱ]"
WORD = re.compile(rf"(?:{LETTER}[ً-ْٰ]*)+")
CLUSTER = re.compile(rf"({LETTER})([ً-ْٰ]*)")
DIGITS = "صفر واحد اثنان ثلاثة أربعة خمسة ستة سبعة ثمانية تسعة".split()
TENS = "صفر عشرة عشرون ثلاثون أربعون خمسون ستون سبعون ثمانون تسعون".split()
HUNDREDS = "صفر مئة مئتان ثلاثمئة أربعمئة خمسمئة ستمئة سبعمئة ثمانمئة تسعمئة".split()
# Fixed readings of common words and phrases. These add vowels ONLY, never
# letters, and apply to unmarked text. Longest phrase wins at word boundaries.
READINGS = (
    "بِسْمِ اللّٰهِ الرَّحْمَٰنِ الرَّحِيمِ", "جَلَّ جَلَالُهُ",
    "صَلَّى اللّٰهُ عَلَيْهِ وَسَلَّمَ", "صَلَّى اللّٰهُ عَلَيْهِ وَآلِهِ وَسَلَّمَ",
    "صَلَّى اللّٰهُ عَلَيْهِ وَآلِهِ", "رَضِيَ اللّٰهُ عَنْهُ", "رَضِيَ اللّٰهُ عَنْهَا",
    "السَّلَامُ عَلَيْكُمْ", "وَرَحْمَةُ اللّٰهِ وَبَرَكَاتُهُ", "وَبَرَكَاتُهُ",
    "بِكُمْ", "فِي دَرْسِنَا", "خِتَامِ دَرْسِنَا", "لِهَذَا", "نَبْدَأُ حَدِيثَنَا", "بِالصَّلَاةِ",
    "اللّٰهُمَّ صَلِّ", "صَلِّ عَلَى", "عَلَى مُحَمَّدٍ وَآلِ مُحَمَّدٍ", "وَآلِ مُحَمَّدٍ",
    "مُحَمَّد", "اللّٰهُمَّ", "سُبْحَانَهُ وَتَعَالَى", "سَنْتَحَدَّثُ",
    "الإِخْلَاصِ فِي العِبَادَةِ", "عَنِ الإِمَامِ عَلِيِّ بْنِ أَبِي طَالِبٍ",
    "عَلِيِّ بْنِ أَبِي طَالِبٍ", "عَلَيْهِ السَّلَامُ", "عَلَيْهَا السَّلَامُ",
    "عَلَيْهِمُ السَّلَامُ", "عَلَيْهِمَا السَّلَامُ", "أَهْلِ الْبَيْتِ",
    "وَفِي خِتَامِ دَرْسِنَا", "نَسْأَلُ اللّٰهَ", "يُوَفِّقَنَا", "وَإِيَّاكُمْ",
    "لِمَا يُحِبُّ وَيَرْضَى", "وَأَنْ يَجْعَلَ", "إِلَى التَّفَكُّرِ", "سُبْحَانَهُ",
    "إِلَى اللّٰهِ", "وَحُسْنِ تَعَامُلِهِ", "أَعْمَالِهِ اليَوْمِيَّةِ",
    "الحُسَيْن", "زَيْنَب", "فَاطِمَة", "رُقَيَّة", "مَعْصُومَة", "نَرْجِس",
)
READING_MAP = {MARKS.sub("", s): s for s in READINGS}
BOUND = r"[\wً-ْٰ]"
PHRASES = re.compile(rf"(?<!{BOUND})(?:" + "|".join(map(re.escape, sorted(READING_MAP, key=len, reverse=True))) + rf")(?!{BOUND})")


def _number(value):
    if value < 10:
        return DIGITS[value]
    if value < 20:
        return ["عشرة", "أحد عشر", "اثنا عشر"][value-10] if value <= 12 else DIGITS[value-10] + " عشر"
    if value < 100:
        ten, unit = divmod(value, 10)
        return (DIGITS[unit] + " و" if unit else "") + TENS[ten]
    if value < 1000:
        count, rest = divmod(value, 100)
        first = HUNDREDS[count]
    else:
        count, rest = divmod(value, 1000)
        first = ("ألف" if count == 1 else "ألفان" if count == 2 else
                 _number(count) + (" آلاف" if count <= 10 else " ألف"))
    return first + (" و" + _number(rest) if rest else "")


def _digits(match):
    digits = match[0]
    if len(digits) > 6 or (len(digits) > 1 and digits[0] == "0"):
        return " " + " ".join(DIGITS[int(n)] for n in digits) + " "
    return " " + _number(int(digits)) + " "


def speech_copy(source):
    """Normalize an internal copy. Reject unsupported writing instead of omitting it."""
    # The honorific ligatures stand for fixed phrases. Never infer a
    # salutation from standalone letters such as ص or ع.
    text = unicodedata.normalize("NFC", source)
    text = re.sub("[ﷺﷻﷲﷴ]", lambda m: " " + unicodedata.normalize("NFKC", m[0]) + " ", text)
    text = text.replace("﷽", " بسم الله الرحمن الرحيم ")
    text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹،؛؟", "01234567890123456789,;?"))
    text = re.sub(r"[ـ\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", text)
    text = re.sub(r"(?<=\d)[٫.](?=\d)", " فاصلة ", text)
    text = re.sub(r"(?<=\d)٬(?=\d{3}\b)", "", text)
    text = re.sub(r"(?<=\d)\s*[%٪]", " في المئة ", text)
    text = re.sub(r"(?<=\d)\s*\+\s*(?=\d)", " زائد ", text)
    # Read numeric dates in the supplied order without guessing the calendar.
    text = re.sub(r"(?<![0-9])([0-9]{1,4})-([0-9]{1,2})-([0-9]{1,4})(?![0-9])", r"\1 على \2 على \3", text)
    text = re.sub(r"(?<=\d)/(?=\d)", " على ", text)
    text = re.sub(r"(?<=\d)-(?=\d)", " إلى ", text)
    text = re.sub(r"(?<!\S)[−-](?=\d)", " سالب ", text)
    text = re.sub(r"[0-9]+", _digits, text)
    text = re.sub(r"[ \t\r]+", " ", text.strip())
    text = re.sub(r"\s+([,;?.!:])", r"\1", text)
    text = re.sub(r"(?<=\s)-(?=\s)", "—", text)
    residue = WORD.sub("", text)
    if re.search(r"""[^\s.,:;?!…«»"'“”‘’()\[\]{}—–]""", residue):
        raise ValueError("Unsupported writing in Arabic narration. Spell it out in Arabic.")
    if not WORD.search(text):
        raise ValueError("No Arabic words to narrate")
    # A few frequent *partially* marked forms need special care. The same
    # letter sequence and every supplied mark must survive the transformation.
    text = re.sub(rf"(?<!{BOUND})(و?)أهلاً(?!{BOUND})", r"\1أَهْلاً", text)
    text = re.sub(rf"(?<!{BOUND})وسهلاً(?!{BOUND})", "وَسَهْلاً", text)
    text = re.sub(rf"(?<!{BOUND})أن يقرّب(?!{BOUND})", "أَنْ يُقَرِّبَ", text)
    return PHRASES.sub(lambda m: READING_MAP[m[0]], text)


def _load_frontend(root):
    # The fixed package is installed separately from this application.
    for rel, expected in FILES.items():
        if hashlib.sha256((root / rel).read_bytes()).hexdigest() != expected:
            raise RuntimeError("Jata model or frontend failed its integrity check")
    package = root / "jata_talk_mini"
    name = "_lesson_jata_" + REVISION
    if name + ".text" not in sys.modules:
        for suffix, source in [("", "__init__.py"), (".arabic", "arabic.py"), (".text", "text.py")]:
            spec = importlib.util.spec_from_file_location(name + suffix, package / source)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
    return sys.modules[name + ".text"]


class JataVoice:
    def __init__(self, model_dir=None, threads=2):
        root = Path(model_dir or os.environ.get("JATA_MODEL_DIR", "/opt/jata")).expanduser()
        self.frontend = _load_frontend(root)
        options = ort.SessionOptions()
        options.intra_op_num_threads = max(1, min(4, int(threads)))
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        self.session = ort.InferenceSession(str(root / "models/jata-talk-mini.onnx"),
                                            options, providers=["CPUExecutionProvider"])
        meta = json.loads(self.session.get_modelmeta().custom_metadata_map["jata_talk_mini"])
        self.vowel_session = self.session
        self.tts = meta["tts"]
        self.vowels = meta["vowels"]
        self.speaker = self.tts["voices"].index("Female")
        self.sample_rate = self.tts["sample_rate"]
        if self.sample_rate != 24000 or self.frontend.frontend_fingerprint() != self.tts["frontend_fingerprint"]:
            raise RuntimeError("Incompatible Jata runtime")

    def vocalize(self, text):
        """Infer missing vowels at letter positions. Keep supplied vowels and shadda."""
        plain = MARKS.sub("", text)
        if len(plain) > 512:
            raise ValueError("Text too long for vowel prediction")
        ids = [self.vowels["char_ids"].get(c, self.vowels["unknown"]) for c in plain]
        logits = self.vowel_session.run(["vowel_logits"], {"chars": np.array([ids], np.int64)})[0][0]
        labels = [self.vowels["labels"][i] for i in logits.argmax(-1)]
        output = []
        offset = 0
        for word in WORD.finditer(text):
            gap = text[offset:word.start()]
            output.append(gap)
            pos = len(MARKS.sub("", text[:word.start()]))
            clusters = CLUSTER.findall(word[0])
            supplied = sum(bool(m) for _, m in clusters)
            # A fully marked word already carries a deliberate reading. Long
            # vowels and the initial article often have unmarked letters.
            complete = supplied >= max(2, (len(clusters)+1)//2)
            for i, (letter, marks) in enumerate(clusters):
                inferred = labels[pos+i]
                if not complete:
                    if not marks:
                        marks = inferred
                    elif marks == "ّ":
                        marks += inferred.replace("ّ", "")
                output.append(letter + marks)
            offset = word.end()
        output.append(text[offset:])
        spoken = "".join(output)
        if MARKS.sub("", spoken) != plain:
            raise RuntimeError("Pronunciation altered the text")
        return spoken

    def _split(self, text):
        # Stay well below the 512-token and 3000-frame limits. Very long
        # clauses are divided at punctuation, then at a word boundary.
        if len(text) <= 220:
            vocal = self.vocalize(text)
            phones = self.frontend.phonemize(vocal)
            if len(phones.ids) <= min(300, self.tts["max_tokens"]):
                yield vocal, phones
                return
        positions = [m.start() for m in WORD.finditer(text)]
        if len(positions) < 2:
            raise ValueError("One word exceeds the speech model limit")
        cuts = [m.start() for m in re.finditer(r"\s+", text) if positions[0] < m.start() < positions[-1]]
        if not cuts:
            raise ValueError("One word exceeds the speech model limit")
        pivot = min(cuts, key=lambda i: abs(i - len(text)/2) - (len(text)/5 if text[i-1] in ",;:" else 0))
        yield from self._split(text[:pivot].strip())
        yield from self._split(text[pivot:].strip())

    def _infer(self, vocal, phones):
        audio, durations = self.session.run(["audio", "durations"], {
            "tokens": np.asarray([phones.ids], np.int64),
            "stress": np.asarray([phones.stress], np.int64),
            "voice": np.asarray([self.speaker], np.int64),
            "speed": np.ones(1, np.float32),
            "pitch_shift": np.zeros(1, np.float32),
            "pitch_range": np.ones(1, np.float32),
        })
        audio = audio[0]
        duration = durations[0]
        hop = self.tts["hop"]
        if (len(duration) != len(phones.ids) or duration.sum() >= self.tts["max_frames"]
                or duration.sum() * hop != len(audio) or not np.isfinite(audio).all()
                or not len(audio) or np.abs(audio).max() < 1e-4):
            raise RuntimeError("Incomplete or invalid model audio")
        spans = []
        start, elapsed = None, 0
        for token, count in zip(phones.symbols, duration):
            if token in self.frontend.PHONE_SET:
                if start is None:
                    start = elapsed
            elif start is not None:
                spans.append((start, elapsed))
                start = None
            elapsed += int(count) * hop
        words = WORD.findall(vocal)
        if len(words) != len(spans) or any(b <= a for a,b in spans):
            raise ValueError("Could not account for every spoken word")
        return audio, [(word, *span) for word, span in zip(words, spans)]

    def speak_timed(self, text):
        """Return float32 PCM and (vocalized word, start, end) times in seconds."""
        parts, timings, cursor = [], [], 0
        rate = self.sample_rate
        body = speech_copy(text)
        for paragraph in re.split(r"\n+", body):
            if not WORD.search(paragraph):
                continue
            for sentence in re.split(r"(?<=[.!?…])\s+", paragraph):
                if not WORD.search(sentence):
                    continue
                for vocal, phones in self._split(sentence.strip()):
                    audio, spans = self._infer(vocal, phones)
                    timings.extend((w, (cursor+a)/rate, (cursor+b)/rate) for w,a,b in spans)
                    parts.append(audio)
                    cursor += len(audio)
                parts.append(np.zeros(round(rate * 0.12), np.float32))
                cursor += len(parts[-1])
            parts.append(np.zeros(round(rate * 0.17), np.float32))
            cursor += len(parts[-1])
        if len(timings) != len(WORD.findall(body)):
            raise RuntimeError("Narration coverage mismatch")
        pcm = np.concatenate(parts)
        peak = float(np.abs(pcm).max())
        if peak > 0.90:
            pcm *= 0.90 / peak
        return pcm, timings

    def speak(self, text):
        return self.speak_timed(text)[0]

    def save(self, text, path):
        pcm = self.speak(text)
        path = Path(path)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            tmp = Path(temp.name)
        try:
            with wave.open(str(tmp), "wb") as out:
                out.setparams((1, 2, self.sample_rate, len(pcm), "NONE", ""))
                out.writeframes(np.rint(pcm * 32767).astype("<i2").tobytes())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        return len(pcm) / self.sample_rate


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    JataVoice(args.model_dir).save(sys.stdin.buffer.read().decode("utf-8-sig"), args.output)
