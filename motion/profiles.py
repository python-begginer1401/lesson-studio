"""Offline, one-time eye profile preparation from the six approved JPEGs.
No reference performers, uploaded clips or prerecorded speech are used.
"""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

from render import PORTRAITS, verified, WIDTH, HEIGHT, DETECTOR

WEIGHTS = {
    "common/appearance_extractor.pth": "b21fb83a6c26dc6236046332f42493c3010d4ba9fa13075b71e81430faf26f77",
    "common/defaults.npz": "a3782863b8a9137b609bda20c522c836c1e8a3cdc6d5207a420849cd4e22439f",
    "common/motion_extractor.pth": "7fa353a482119139f17c23a2a671ae0a27e5e80760f2ea497e00d13f82755914",
    "realtime/renderer.pt": "1da60e74e272d136b49669bc2db0c8c42530118a9287584985db8b5426f02b4e",
}


def build(args):
    import cv2
    import numpy as np
    import torch
    from ampixa_talkinghead import renderers
    from ampixa_talkinghead.nets.motion_extractor import MotionExtractor
    from ampixa_talkinghead.nets.appearance_feature_extractor import AppearanceFeatureExtractor
    from ampixa_talkinghead.ops.motion_stitch import transform_keypoint

    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    for name, sha in WEIGHTS.items():
        verified(Path(os.environ["AMPIXA_TH_WEIGHTS"]) / name, sha)
    output = Path(os.environ["MOTION_PROFILES"])
    output.mkdir(parents=True, exist_ok=True)
    net = renderers.TorchRenderer("realtime", "cpu")
    root = Path(os.environ["AMPIXA_TH_WEIGHTS"]) / "common"
    pose, appearance = MotionExtractor(), AppearanceFeatureExtractor()
    renderers.load_state_into(pose, root / "motion_extractor.pth")
    renderers.load_state_into(appearance, root / "appearance_extractor.pth")
    pose.eval()
    appearance.eval()
    with np.load(root / "defaults.npz", allow_pickle=False) as defaults:
        blink = defaults["kw.delta_eye_arr"][7].reshape(1, 21, 3)
    model = Path(os.environ["MOTION_MODELS"]) / "yunet/face_detection_yunet_2023mar.onnx"
    detector = verified(Path(os.getenv("MOTION_YUNET", model)), DETECTOR)
    yunet = cv2.FaceDetectorYN.create(str(detector), "", (WIDTH, HEIGHT), .85)
    for avatar in args.avatars:
        # Optional higher-quality self-retarget from the prior Zainab study.
        # The digest only admits the authorized clip derived from this same JPEG.
        if avatar == "zainab" and os.getenv("MOTION_ZAINAB_EYE_REFERENCE"):
            reference = verified(Path(os.environ["MOTION_ZAINAB_EYE_REFERENCE"]),
                                 "8cbf97d255a572628084866db4345459ebd7e70e3dc55f44d33acf2d34ac2f14")
            verified(Path(os.environ["MOTION_AVATARS"]) / "zainab.jpg", PORTRAITS[avatar])
            cap = cv2.VideoCapture(str(reference))
            frames = []
            try:
                for i in range(7):
                    ok, frame = cap.read()
                    if not ok or frame.shape != (HEIGHT, WIDTH, 3):
                        raise ValueError("Incorrect reference geometry")
                    if i in (0, 3, 4, 6):
                        frames.append(frame[72:228, 512:768].copy())
            finally:
                cap.release()
            save(avatar, output, np.stack(frames))
            continue
        source = verified(Path(os.environ["MOTION_AVATARS"]) / f"{avatar}.jpg", PORTRAITS[avatar])
        # Use YuNet’s CPU landmarks throughout. Register the actual source in a
        # face-centred crop. No external performer and no desktop graphics service.
        photo = cv2.resize(cv2.imread(str(source)), (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
        _, faces = yunet.detect(photo)
        if faces is None or len(faces) != 1:
            raise ValueError(f"Ambiguous identity for {avatar}")
        x, y, w, h, ex1, ey1, ex2, ey2 = map(float, faces[0][:8])
        center = ((ex1 + ex2) * .5, (ey1 + ey2) * .5 - .075 * h)
        rotation = np.degrees(np.arctan2(ey2 - ey1, ex2 - ex1))
        transform = cv2.getRotationMatrix2D(center, rotation, 512 / (2.21 * h))
        transform[:, 2] += 256 - np.array(center)
        matrix = cv2.invertAffineTransform(transform)
        image = cv2.warpAffine(photo, transform, (512, 512), borderMode=cv2.BORDER_REPLICATE)
        rgb = cv2.resize(image, (256, 256), interpolation=cv2.INTER_AREA)[:, :, ::-1]
        tensor = torch.tensor(rgb.copy()).permute(2, 0, 1).float().unsqueeze(0) / 255
        with torch.inference_mode():
            prediction = pose(tensor)
            features = appearance(tensor).numpy()
        names = ("pitch", "yaw", "roll", "t", "exp", "scale", "kp")
        identity = {k: v.numpy() for k, v in zip(names, prediction, strict=True)}
        identity["exp"] = identity["exp"].reshape(1, -1)
        keypoints = transform_keypoint(identity).astype(np.float32)
        # Ampixa's live-portrait eye channel map. No expression, head, mouth or driver transfer.
        delta = blink
        targeted = np.zeros_like(delta)
        eye_channels = [11, 13, 15, 16, 18]
        targeted[:, eye_channels] = delta[:, eye_channels]
        layers = []
        for level in (0., .78, 1.15, 2.2):
            dest = {**identity, "exp": identity["exp"] + level * targeted.reshape(1, -1)}
            driven = transform_keypoint(dest).astype(np.float32)
            rendered = net([features], keypoints, driven)[0]
            if not np.isfinite(rendered).all():
                raise ValueError(f"Nonfinite profile for {avatar}")
            pixels = np.rint(rendered.transpose(1, 2, 0)[:, :, ::-1] * 255).astype(np.uint8)
            frame = cv2.warpAffine(pixels, matrix, (WIDTH, HEIGHT))
            layers.append(frame[72:228, 512:768].copy())
        # Fixed viewport encompassing all six pairs of eyes. Store no body, room or lesson content.
        bank = np.stack(layers)
        save(avatar, output, bank)


def save(avatar, output, bank):
    import numpy as np
    with tempfile.NamedTemporaryFile(dir=output, delete=False) as f:
        np.savez_compressed(f, version=2, avatar=np.array(PORTRAITS[avatar]), levels=bank)
        temp = Path(f.name)
    path = output / f"{avatar}.npz"
    os.replace(temp, path)
    print(avatar, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--avatars", nargs="+", choices=PORTRAITS, default=list(PORTRAITS))
    build(parser.parse_args())
