"""Decode a private render and report timing and preservation metrics.
These measurements do not estimate perceived lip sync or realism.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import cv2
import numpy as np
from render import read_audio, verified, PORTRAITS, WIDTH, HEIGHT, FPS


def inspect(avatar, wav, video):
    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    source = verified(Path(os.environ["MOTION_AVATARS"]) / (avatar + ".jpg"), PORTRAITS[avatar])
    base = cv2.resize(cv2.imread(str(source)), (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
    samples, rate, expected = read_audio(wav)
    raw = subprocess.check_output([ffmpeg, "-v", "error", "-xerror", "-i", str(video), "-map", "0:a:0",
                                   "-ac", "1", "-ar", str(rate), "-f", "f32le", "pipe:1"])
    audio = np.frombuffer(raw, dtype="<f4")
    count = min(len(samples), len(audio))
    correlation = float(np.corrcoef(samples[:count], audio[:count])[0, 1])
    cap = cv2.VideoCapture(str(video))
    motion = {key: [] for key in ("eyes", "lips", "lower_body", "background")}
    fps = cap.get(cv2.CAP_PROP_FPS)
    previous = None
    frames = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape != base.shape:
                raise ValueError("Frame size mismatch")
            if previous is not None:
                difference = cv2.absdiff(frame, previous)
                motion["eyes"].append(difference[135:184, 560:714].mean())
                motion["lips"].append(difference[204:263, 584:703].mean())
                motion["lower_body"].append(difference[330:700, 420:860].mean())
                motion["background"].append(difference[0:450, 0:300].mean())
            previous = frame
            frames += 1
    finally:
        cap.release()
    if frames != expected or abs(fps - FPS) > .01 or count < len(samples):
        raise ValueError("Stream duration or rate mismatch")
    return {
        "avatar": avatar,
        "bytes": video.stat().st_size,
        "audio_samples": len(samples),
        "decoded_samples": len(audio),
        "audio_rate": rate,
        "audio_duration": len(samples) / rate,
        "video_duration": frames / fps,
        "frames": frames,
        "fps": fps,
        "audio_correlation_zero_lag": round(correlation, 6),
        "decoded_peak": round(float(np.max(np.abs(audio))), 6),
        "frame_difference_mean_peak_of_spatial_mean": {
            k: [round(float(np.mean(values)), 4), round(float(np.max(values)), 4)]
            for k, values in motion.items() if values
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--avatar", choices=PORTRAITS, required=True)
    parser.add_argument("--video", type=Path, required=True)
    opt = parser.parse_args()
    print(json.dumps(inspect(opt.avatar, opt.audio, opt.video)))
