"""Private, offline MuseTalk 1.5 ONNX worker. All paths must be owned by the service.
The output is a research clip with a limited motion profile, not full body animation.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import subprocess
import tempfile
import time
import wave

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("MKL_NUM_THREADS", "3")

FPS = 25
WIDTH, HEIGHT = 1280, 720
PORTRAITS = {
    "zainab": "d0d5e6484c021961d5fbeeeb211657c55ffc9f05f3181e94b302c48eff222b3f",
    "fatima": "f5ef112ae819355f0329dafefe6d4d1eac61f914bacca208ea8050804242916f",
    "ruqayya": "62ac9b49c26a61a7b31d1779b573376dcd1e86ba809bda894938c843fed1ed59",
    "sakina": "96541aa48bdc5a5c08d5d5e95bf0500273a874a93bae3d9b002ada938391b310",
    "masouma": "34850c632c6a1de4fa8774a0d9b149a76817cede9372311e3f425193b7ed9c5e",
    "narjis": "0372c9799616400cb08438ac738d6adae5ac9b24373335e07dece8f73bb58b5a",
}
MODELS = {
    "musetalkV15/unet_int8.onnx": "02de46ed47a2863c77030af12ee874b139fab09e8a669380f601dc58122f37e6",
    "sd-vae/config.json": "92d3dfb746fca211a2c9e019e285f8597412211728dce3c5bcf4eda0f2d62e7e",
    "sd-vae/diffusion_pytorch_model.bin": "1b4889b6b1d4ce7ae320a02dedaeff1780ad77d415ea0d744b476155c6377ddc",
    "whisper/config.json": "ffdccec4f3211f4c63310f2b7098f309fe70f3952cedc5e4d11e43f5b2379b98",
    "whisper/preprocessor_config.json": "9b5cd03a36fbb8a627c64d98a5b5b126ead95a77720723944487311f0110b666",
    "whisper/pytorch_model.bin": "9607f98a2b22d9e229ae43c52ecea79dcede9e0c5cfae67e8da6eda86d8aac1d",
}
DETECTOR = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"


def verified(path, sha):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha:
            raise ValueError(f"Unexpected content for {path.name}")
    return path


def schedule(start, count, seed):
    """Non-periodic blinks keyed to the whole lesson, including resumed chunks."""
    if not seed or min(start, count) < 0 or start > FPS * 86400:
        raise ValueError("Invalid lesson time or seed")
    out = [0] * count
    rng = random.Random(seed)
    pos = round(rng.uniform(1.7, 2.4) * FPS)
    while pos < start + count:
        # Sample 7 to 9 frames of a neutral → closed → neutral neural profile.
        blink = rng.choice(([2, 4, 6, 8, 9, 10, 12], [2, 3, 5, 7, 8, 9, 10, 12],
                            [1, 3, 4, 6, 7, 8, 9, 10, 12]))
        for i, frame in enumerate(blink):
            if start <= pos + i < start + count:
                out[pos + i - start] = frame
        pos += round(rng.uniform(2.7, 6.8) * FPS)
    return out


def read_audio(audio):
    import numpy as np
    with wave.open(str(audio), "rb") as f:
        n, rate = f.getnframes(), f.getframerate()
        if (f.getnchannels(), f.getsampwidth()) != (1, 2) or not 16000 <= rate <= 48000:
            raise ValueError("Expected 16-bit mono PCM WAV at 16–48 kHz")
        if not 0 < n <= 120 * rate:
            raise ValueError("Supply a nonempty worker segment up to 120 seconds")
        samples = np.frombuffer(f.readframes(n), dtype="<i2")
        if samples.size != n:
            raise ValueError("Truncated audio")
    return samples.astype(np.float32) / 32768, rate, (n * FPS + rate - 1) // rate


def conditioning(root, samples, rate, count, device):
    import numpy as np
    import torch
    from scipy.signal import resample_poly
    from transformers import WhisperFeatureExtractor, WhisperModel
    common = math.gcd(rate, 16000)
    guide = resample_poly(samples, 16000 // common, rate // common)
    extractor = WhisperFeatureExtractor.from_pretrained(str(root), local_files_only=True)
    model = WhisperModel.from_pretrained(str(root), local_files_only=True).encoder.eval().to(device)
    chunks = []
    for i in range(0, len(guide), 480000):
        data = extractor(guide[i:i + 480000], sampling_rate=16000, return_tensors="pt")
        hidden = model(data.input_features.to(device), output_hidden_states=True).hidden_states
        chunks.append(torch.stack(hidden, dim=2)[0].cpu().numpy())
    # Five layers sampled at 50 Hz. Two audio ticks per 25 fps video frame.
    features = np.concatenate(chunks)[:math.ceil(len(guide) / 320)]
    features = np.pad(features, ((4, 10), (0, 0), (0, 0)))
    positions = torch.arange(50)[:, None] * torch.exp(torch.arange(0, 384, 2) * (-math.log(10000) / 384))
    enc = torch.stack((positions.sin(), positions.cos()), dim=-1).reshape(50, 384).numpy()
    for i in range(count):
        yield features[i * 2:i * 2 + 10].reshape(50, 384) + enc


def face_regions(picture, detector_path):
    import numpy as np
    import cv2
    detector = cv2.FaceDetectorYN.create(str(detector_path), "", (WIDTH, HEIGHT), .85)
    _, faces = detector.detect(picture)
    if faces is None or len(faces) != 1:
        raise ValueError("Expected one built-in presenter")
    x, y, w, h, ex1, ey1, ex2, ey2, _, ny, lx, ly, rx, ry, _ = map(float, faces[0])
    ey = (ey1 + ey2) / 2
    bridge = ey + .12 * (ny - ey)
    a, b, c, d = round(x), round(2 * bridge - y - h), round(x + w), round(y + h + .04 * h)
    if min(a, b) < 0 or c > WIDTH or d > HEIGHT or not (a < lx < rx < c and ey < ny < ly < d):
        raise ValueError("Invalid face geometry")
    # A bounded mouth matte avoids re-synthesizing the eyes, chin, veil or clothing.
    yy, xx = np.mgrid[b:d, a:c]
    def matte(cx, cy, sx, sy):
        radius = np.sqrt(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2)
        t = np.clip((1 - radius) / .31, 0, 1)
        return (t * t * (3 - 2 * t)).astype(np.float32)[..., None]
    lips = matte((lx + rx) / 2, (ly + ry) / 2 + .02 * h, .419 * w, .211 * h)
    eyes = np.maximum(matte(ex1, ey1, .208 * w, .106 * h), matte(ex2, ey2, .208 * w, .106 * h))
    return (slice(b, d), slice(a, c)), lips, eyes


def eye_patches(avatar, picture, region, eyes, profiles):
    if not profiles:
        return []
    import numpy as np
    profile = Path(profiles) / f"{avatar}.npz"
    if not profile.exists():
        return []
    if profile.stat().st_size > 1_000_000:
        raise ValueError("Unexpected motion profile size")
    with np.load(profile, allow_pickle=False) as archive:
        if archive["avatar"].item() != PORTRAITS[avatar]:
            raise ValueError("Motion profile identity mismatch")
        if "version" not in archive or archive["version"].item() != 2:
            raise ValueError("Unexpected eye profile revision")
        levels = archive["levels"]
    if levels.shape != (4, 156, 256, 3) or levels.dtype != np.uint8:
        raise ValueError("Invalid motion profile shape")
    base = picture[region].astype("float32")
    renderings = []
    for frame in levels:
        candidate = picture.copy()
        candidate[72:228, 512:768] = frame
        renderings.append(candidate[region].astype("float32"))
    if np.mean(np.abs(renderings[3] - renderings[0]) * eyes) < .15:
        raise ValueError("Motion profile contains no measurable blink")
    blends = []
    for index in (0, 0, 0, 1, 2, 2, 3, 3, 2, 2, 1, 1, 0):
        # Reintroduce detail as eyes reopen, never superimpose open pupils
        # on closed eyes.
        detail = (base - renderings[0]) * (1., .35, .10, 0.)[index]
        blends.append((renderings[index] + detail - base) * eyes)
    return blends


def provider(device, available):
    if device == "cpu":
        return "CPUExecutionProvider"
    if device != "cuda" or "CUDAExecutionProvider" not in available:
        raise RuntimeError("CUDA requested but ONNX Runtime GPU support is missing")
    return "CUDAExecutionProvider"


def predictions(models, face, samples, rate, count, device, batch):
    import numpy as np
    import cv2
    import torch
    from diffusers import AutoencoderKL
    import onnxruntime as ort
    execution = provider(device, ort.get_available_providers())
    with torch.inference_mode():
        prompts = list(conditioning(models / "whisper", samples, rate, count, device))
        vae = AutoencoderKL.from_pretrained(str(models / "sd-vae"), local_files_only=True,
                                           use_safetensors=False).eval().to(device)
        crop = cv2.resize(face, (256, 256), interpolation=cv2.INTER_LANCZOS4)
        ref = torch.tensor(crop[:, :, ::-1].copy(), dtype=torch.float32, device=device).permute(2, 0, 1) / 127.5 - 1
        masked = ref.clone()
        masked[:, 128:, :] = -1
        scale = vae.config.scaling_factor
        # Deterministic posterior mode prevents a new random identity draw on resume.
        latent = vae.encode(torch.stack((masked, ref))).latent_dist.mode() * scale
        latent = latent.reshape(1, 8, 32, 32).cpu().numpy()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        opts.inter_op_num_threads = 1
        session = ort.InferenceSession(str(models / "musetalkV15/unet_int8.onnx"), sess_options=opts,
                                       providers=[execution])
        if session.get_providers()[0] != execution:
            raise RuntimeError("Requested inference provider did not initialize")
        for i in range(0, count, batch):
            audio = np.stack(prompts[i:i + batch])
            values = {"sample": np.repeat(latent, len(audio), axis=0), "audio": audio}
            pred = session.run(None, values)[0]
            decoded = vae.decode(torch.from_numpy(pred).to(device) / scale).sample
            pixels = decoded.permute(0, 2, 3, 1).cpu().numpy()
            if not np.isfinite(pixels).all():
                raise ValueError("Nonfinite face prediction")
            for frame in pixels:
                yield cv2.resize(((frame[..., ::-1] + 1) * 127.5).clip(0, 255),
                                 (face.shape[1], face.shape[0]), interpolation=cv2.INTER_AREA)
            if (i + len(audio)) % FPS < batch or i + len(audio) == count:
                print(json.dumps({"frames": i + len(audio), "total": count}), flush=True)


def render(args):
    import cv2
    import numpy as np
    import torch
    torch.set_num_threads(3)
    cv2.setNumThreads(1)
    start = time.monotonic()
    models = Path(os.environ["MOTION_MODELS"])
    assets = Path(os.environ["MOTION_AVATARS"])
    detector = Path(os.getenv("MOTION_YUNET", models / "yunet/face_detection_yunet_2023mar.onnx"))
    path = verified(assets / f"{args.avatar}.jpg", PORTRAITS[args.avatar])
    samples, rate, count = read_audio(args.audio)
    schedule_frames = schedule(args.offset_frames, count, args.seed)
    picture = cv2.resize(cv2.imread(str(path)), (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
    region, lips, eyes = face_regions(picture, verified(detector, DETECTOR))
    patches = eye_patches(args.avatar, picture, region, eyes, os.getenv("MOTION_PROFILES"))
    if not patches and not args.allow_lips_only:
        raise ValueError("Missing verified motion profile. Use --allow-lips-only only for a limited test")
    for name, sha in MODELS.items():
        verified(models / name, sha)
    if args.output.suffix.lower() != ".mp4":
        raise ValueError("Expected an MP4 output path")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = os.getenv("FFMPEG", "ffmpeg")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        output = Path(tmp) / "scene.mp4"
        cmd = [ffmpeg, "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
               "-s", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", "pipe:0", "-i", str(args.audio.resolve()),
               "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-threads", "2", "-crf", "16",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            source = picture[region].copy()
            base = source.astype(np.float32)
            generator = predictions(models, source, samples, rate, count, args.device, args.batch)
            for frame, index in zip(generator, schedule_frames, strict=True):
                patch = base + (frame - base) * lips
                if patches and index:
                    patch += patches[index]
                picture[region] = np.rint(patch).clip(0, 255).astype(np.uint8)
                proc.stdin.write(picture.tobytes())
            proc.stdin.close()
            if proc.wait(timeout=90):
                raise RuntimeError("Video encoder failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        decoded = cv2.VideoCapture(str(output))
        n = 0
        try:
            if abs(decoded.get(cv2.CAP_PROP_FPS) - FPS) > .001:
                raise ValueError("Incorrect frame rate")
            while decoded.grab():
                n += 1
        finally:
            decoded.release()
        if n != count:
            raise ValueError("Incomplete video")
        pcm = subprocess.check_output([ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(output),
                                       "-map", "0:a", "-ar", str(rate), "-f", "s16le", "pipe:1"])
        if not len(samples) <= len(pcm) // 2 <= len(samples) + 1024:
            raise ValueError("Unexpected decoded narration length")
        os.replace(output, args.output)
    print(json.dumps({"avatar": args.avatar, "seconds": round(time.monotonic() - start, 2),
                      "audio_samples": len(samples), "rate": rate, "fps": FPS, "frames": n,
                      "eye_motion_frames": sum(bool(i) for i in schedule_frames) if patches else 0,
                      "bytes": args.output.stat().st_size}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--avatar", choices=PORTRAITS, required=True)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offset-frames", type=int, default=0)
    parser.add_argument("--seed", default="lesson-studio")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--batch", type=int, choices=(1, 2, 4), default=2)
    parser.add_argument("--allow-lips-only", action="store_true")
    render(parser.parse_args())
