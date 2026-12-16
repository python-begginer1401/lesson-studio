"""Download the pinned YuNet face detector for the local experiment."""
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen

URL = 'https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/face_detection_yunet_2023mar.onnx'
EXPECTED = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
DEST = Path(__file__).resolve().parent / 'models' / 'face_detection_yunet_2023mar.onnx'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(1024 * 1024), b''):
            h.update(data)
    return h.hexdigest()

def main():
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.is_file() and digest(DEST) == EXPECTED:
        print('Verified face detector is already present.')
        return
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=DEST.parent, prefix='.yunet-', delete=False) as out:
            tmp = Path(out.name)
            with urlopen(URL, timeout=60) as response:
                total = 0
                for data in iter(lambda: response.read(1024 * 1024), b''):
                    total += len(data)
                    if total > 1024 * 1024:
                        raise ValueError('Face detector exceeds expected maximum size')
                    out.write(data)
        if digest(tmp) != EXPECTED:
            raise ValueError('Face detector checksum mismatch')
        os.replace(tmp, DEST)
        print('Face detector downloaded and verified.')
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)

if __name__ == '__main__':
    main()
