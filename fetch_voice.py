"""Build-time only. Reject mismatched files before model import."""
import hashlib
import sys
from pathlib import Path
from urllib.request import urlopen

ROOT = 'https://huggingface.co/Jata-AI/Jata-Talk-Mini/resolve/f346ef1e12cb15e53949d0597e01227cb506e3ba/'
FILES = {
    'models/jata-talk-mini.onnx': 'd86195db9c08517e8173a5df7713140f94e22ff656b031a2b3aa37c015831f49',
    'jata_talk_mini/__init__.py': '0baea8c6631c363b3353d0d0a88dcf2de644529b1df8239e3109a676c8da5947',
    'jata_talk_mini/arabic.py': '3deef09242034cc7744c7559bbfa4c80ea7c910e0a60d9365f7f2b0cd54ff8a7',
    'jata_talk_mini/text.py': '4ec75a6268b816eea57e25072af54ce892016f7d135ed93625aa9a006f326841',
}

if __name__ == '__main__':
    for key, digest in FILES.items():
        out = Path(sys.argv[1]) / key
        out.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(ROOT + key, timeout=90) as response:
            data = response.read(50000000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(key + ' checksum mismatch')
        out.write_bytes(data)
        print(key, len(data), 'verified')
