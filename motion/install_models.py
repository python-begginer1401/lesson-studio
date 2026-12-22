"""Build-time, digest-pinned public model fetcher. --check always operates offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen

from profiles import WEIGHTS
from render import (DETECTOR, MODELS, PORTRAITS, WIDTH, HEIGHT, verified, face_regions,
                    eye_patches)

PACK = "https://huggingface.co/nextgenomni/ngo-media-assets/resolve/main/ngo-media-assets-v2.tar"
PACK_SHA = "335d732630c86afc2ebf8ce0c9ffd85ff194a32c345ba4f45fb9b06e12d81e0a"
NETWORK = "musetalkV15/unet_int8.onnx"
NOTICES = {
    "LICENSE-Apache-2.0": "43070e2d4e532684de521b885f385d0841030efa2b1a20bafb76133a5e1379c1",
    "LICENSE-MIT": "c1412a7f3da8bd026cc51ba0f8fa5044e7e0868f661c7abb6c7f190f964469a4",
    "NOTICE": "9aa22d92791311c5ae417692fc771b924271d4f921c229e009ab6bb30063305e",
}
YUNET = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/"
         "48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/"
         "face_detection_yunet_2023mar.onnx")
AMPIXA = "https://huggingface.co/ampixa/talkinghead/resolve/4b65dd2b5df7c69264302a086d09dd999f26a185/"
BASE = {"sd-vae": "stabilityai/sd-vae-ft-mse", "whisper": "openai/whisper-tiny"}


def store(stream, path, expected, limit):
    """No archive paths are used. Commit only bytes passing the manifest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    digest = hashlib.sha256()
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            temp = Path(out.name)
            while block := stream.read(1024 * 1024):
                limit -= len(block)
                if limit < 0:
                    raise ValueError("Unexpected asset size")
                digest.update(block)
                out.write(block)
        if digest.hexdigest() != expected:
            raise ValueError(f"Refusing unexpected model bytes for {path.name}")
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def download(url, path, sha, limit=400_000_000):
    if path.exists():
        verified(path, sha)
        return
    with urlopen(url, timeout=90) as stream:
        if not stream.url.startswith("https://"):
            raise ValueError("Insecure model redirect")
        store(stream, path, sha, limit)


def install(models, detector):
    models.mkdir(parents=True, exist_ok=True)
    if not (models / NETWORK).exists() or not all((models / "musetalkV15" / p).exists() for p in NOTICES):
        with tempfile.TemporaryDirectory(dir=models) as d:
            archive = Path(d) / "assets.tar"
            download(PACK, archive, PACK_SHA, limit=1_042_657_280)
            with tarfile.open(archive, "r:") as tar:
                for name, sha in {**NOTICES, "unet_int8.onnx": MODELS[NETWORK]}.items():
                    member = tar.getmember(name)
                    if not member.isfile():
                        raise ValueError("Pack member is not a regular file")
                    with tar.extractfile(member) as stream:
                        store(stream, models / "musetalkV15" / name, sha, 854_000_000)
    verified(models / NETWORK, MODELS[NETWORK])
    for name, sha in NOTICES.items():
        verified(models / "musetalkV15" / name, sha)
    download(YUNET, detector, DETECTOR)
    for path, sha in MODELS.items():
        if path != NETWORK:
            repo, filename = path.split("/")
            download(f"https://huggingface.co/{BASE[repo]}/resolve/main/{filename}", models / path, sha)
    for name, sha in WEIGHTS.items():
        download(AMPIXA + name, Path(os.environ["AMPIXA_TH_WEIGHTS"]) / name, sha)


def check(models, detector):
    import cv2
    import torch
    import onnxruntime
    import transformers
    import diffusers
    from scipy.signal import resample_poly

    for path, sha in MODELS.items():
        verified(models / path, sha)
    verified(detector, DETECTOR)
    encoder_list = subprocess.check_output([os.getenv("FFMPEG", "ffmpeg"), "-hide_banner", "-encoders"],
                                           timeout=15, text=True)
    if " libx264 " not in encoder_list or " aac " not in encoder_list:
        raise ValueError("FFmpeg missing an encoder")
    ready = []
    for avatar, sha in PORTRAITS.items():
        path = verified(Path(os.environ["MOTION_AVATARS"]) / f"{avatar}.jpg", sha)
        picture = cv2.resize(cv2.imread(str(path)), (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
        region, _, eyes = face_regions(picture, detector)
        if not eye_patches(avatar, picture, region, eyes, os.environ["MOTION_PROFILES"]):
            raise ValueError(f"Missing profile for {avatar}")
        ready.append(avatar)
    print(json.dumps({"preflight": ready, "inference_run": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(os.environ["MOTION_MODELS"])
    detector_path = Path(os.getenv("MOTION_YUNET", root / "yunet/face_detection_yunet_2023mar.onnx"))
    (check if args.check else install)(root, detector_path)
