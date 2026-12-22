"""Optional formal/story MSA speech for Lesson Studio.

Use the trained nf2 and sf1 female identities from oddadmix's Tiny Voca Arabic
v2.1 (Apache-2.0). Phonetic rules come from the pinned upstream source.
Use the checked Jata vowel model instead of CATT, so this combined configuration
is for credited, noncommercial use only (Jata-AI, CC BY-NC 4.0).
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import types
from urllib.request import urlopen

import numpy as np
import onnxruntime as ort

import jata_voice as jata

REPO = "oddadmix/tiny-voca-arabic-v2.1"
REVISION = "8562a4eabc31f6d01f3c65ac96df4ad9f6af254b"
FILES = {
    "onnx/model.onnx": "5e4d26c9188345142080dd84f1382678e8ec066798bdf36607a42ad23ab2d1ca",
    "onnx/model.json": "ed687eadf3724801cb8baa32ae07cc3119977241708a0c4bfcbb7d1bbdb8dadd",
    "code/arabic_frontend.py": "969299c2b2e3ff157beb281b4ee73c0e476f6bf4b0055facfb9e4b41345f108e",
}
SPEAKERS = {"nf2": 2, "sf1": 4}


def _verify(name, data, digest):
    # Only the reviewed source is eligible for import. Accept blank-line and
    # end-of-line formatting variations, retaining comments and indentation.
    canonical = data
    if name == "code/arabic_frontend.py":
        canonical = b"\n".join(line.rstrip() for line in data.splitlines() if line.strip())
    elif name == "onnx/model.json":
        canonical = json.dumps(json.loads(data), sort_keys=True).encode()
    if hashlib.sha256(canonical).hexdigest() != digest:
        raise RuntimeError("Invalid model resource: " + name)


def install(root, repo, revision, files):
    """Build-time only. No lesson text, environment tokens, or runtime downloads."""
    for name, digest in files.items():
        path = root / name
        if path.is_file():
            _verify(name, path.read_bytes(), digest)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(f"https://huggingface.co/{repo}/resolve/{revision}/{name}", timeout=120) as response:
            data = response.read(45_000_000)
        _verify(name, data, digest)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            out.write(data)
        os.chmod(out.name, 0o644)
        os.replace(out.name, path)


class MsaFrontend:
    def __init__(self, root):
        source = (root / "code/arabic_frontend.py").read_bytes()
        config = (root / "onnx/model.json").read_bytes()
        _verify("code/arabic_frontend.py", source, FILES["code/arabic_frontend.py"])
        _verify("onnx/model.json", config, FILES["onnx/model.json"])
        self.meta = json.loads(config)
        self.ids = {s: i for i, s in enumerate(self.meta["symbols"])}
        self.PHONE_SET = frozenset(self.meta["symbols"][12:])
        # Load verified bytes directly. This avoids stale bytecode and loading
        # arbitrary modules from the model folder.
        module = types.ModuleType("_lesson_msa_" + REVISION)
        sys.modules[module.__name__] = module
        exec(compile(source.decode("utf-8"), "arabic_frontend.py", "exec"), module.__dict__)
        self.rules = module

    def phonemize(self, text):
        if "پ" in text:
            raise ValueError("Unsupported letter in the MSA voice")
        text = text.translate(str.maketrans("–—‘’", ",,  "))
        parts = self.rules.split_phrases(text)
        # Use Jata's vocalized copy directly. Supplying all phrases prevents
        # the upstream routine from loading CATT or calling a network service.
        result = self.rules.phonemize(text, [p for p, _ in parts])
        controls = {"^": "<bos>", "$": "<eos>", " ": "<sp>", "؟": "?", "،": ",", "؛": ";"}
        symbols, stress = [], []
        for phone in result.phones:
            symbol = controls.get(phone.p, phone.p)
            if symbol not in self.ids:
                raise ValueError("Invalid MSA phoneme")
            symbols.append(symbol)
            stress.append(phone.stress)
        if sum(s == "<sp>" for s in symbols) + len(parts) != len(jata.WORD.findall(text)):
            raise ValueError("Incomplete MSA tokenization")
        return types.SimpleNamespace(symbols=symbols, ids=[self.ids[s] for s in symbols], stress=stress)


class TinyVoice(jata.JataVoice):
    def __init__(self, speaker, model_dir=None, jata_dir=None, threads=2):
        if speaker not in SPEAKERS:
            raise ValueError("Unknown female voice")
        super().__init__(jata_dir, threads)
        root = Path(model_dir or os.environ.get("TINY_MODEL_DIR", "/opt/tiny")).expanduser()
        self.frontend = MsaFrontend(root)
        self.tts = self.frontend.meta
        self.speaker = SPEAKERS[speaker]
        if self.tts["voices"][self.speaker] != speaker or self.tts["sample_rate"] != self.sample_rate:
            raise RuntimeError("Incorrect MSA voice or sample rate")
        model = (root / "onnx/model.onnx").read_bytes()
        _verify("onnx/model.onnx", model, FILES["onnx/model.onnx"])
        options = ort.SessionOptions()
        options.intra_op_num_threads = max(1, min(int(threads), 4))
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        self.session = ort.InferenceSession(model, options, providers=["CPUExecutionProvider"])


def smoke(dest):
    dest.mkdir(exist_ok=True, parents=True)
    hashes = set()
    for speaker in SPEAKERS:
        voice = TinyVoice(speaker)
        path = dest / (speaker + ".wav")
        seconds = voice.save("السَّلَامُ عَلَيْكُمْ، أَهْلًا بِكُمْ فِي دَرْسِنَا اليَوْمَ.", path)
        if not 1.0 < seconds < 20:
            raise RuntimeError("Unexpected preview length")
        hashes.add(hashlib.sha256(path.read_bytes()).hexdigest())
        print(speaker, round(seconds, 3), "seconds", voice.sample_rate, "Hz")
    if len(hashes) != len(SPEAKERS):
        raise RuntimeError("Unexpected identical MSA outputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--smoke-test", type=Path)
    parser.add_argument("--speaker", choices=SPEAKERS)
    parser.add_argument("--output")
    args = parser.parse_args()
    if args.install:
        install(Path(os.environ.get("JATA_MODEL_DIR", "/opt/jata")), jata.REPO, jata.REVISION, jata.FILES)
        install(Path(os.environ.get("TINY_MODEL_DIR", "/opt/tiny")), REPO, REVISION, FILES)
    if args.smoke_test:
        smoke(args.smoke_test)
    if args.output:
        if not args.speaker:
            parser.error("--speaker required for narration")
        TinyVoice(args.speaker).save(sys.stdin.buffer.read().decode("utf-8-sig"), args.output)
    elif not args.install and not args.smoke_test:
        parser.error("Choose --install, --smoke-test, or --speaker with --output")
