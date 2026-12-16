"""EXPERIMENTAL guarded loopback-only Lesson Studio rendering service copy.

This is a development proof of concept, not a production server. Never expose
it directly to the internet. Input speech is produced by the client.
"""
from __future__ import annotations
import argparse
import stat
import sys
import base64
import binascii
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import threading
import wave
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import cv2
import numpy as np
import yaml

WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'private-access'))
from http_server_adapter import GuardedHTTPMixin, make_http_guard
PORT = WORK / 'musetalk-mac'
UPSTREAM = PORT / 'upstream'
PYTHON = PORT / '.venv/bin/python'
FFMPEG = PORT / 'bin/ffmpeg'
YUNET = Path(os.environ.get('LESSON_YUNET_MODEL', WORK / 'integration-worker/models/face_detection_yunet_2023mar.onnx'))
VOICE_FILES = {'/api/models/saudi/model.onnx': WORK / 'saudi-model/model.onnx',
               '/api/models/saudi/voices.bin': WORK / 'saudi-model/voices.bin'}
REQUIRED = [*VOICE_FILES.values(), PYTHON, FFMPEG, YUNET, UPSTREAM / 'scripts/inference_onnx_test.py',
            UPSTREAM / 'models/musetalkV15/unet_int8.onnx',
            UPSTREAM / 'models/sd-vae/diffusion_pytorch_model.bin',
            UPSTREAM / 'models/whisper/pytorch_model.bin',
            UPSTREAM / 'models/face-parse-bisent/79999_iter.pth',
            UPSTREAM / 'models/face-parse-bisent/resnet18-5c106cde.pth']
# A safety limit on individual scene requests; lessons may contain many scenes.
MAX_BODY = 16 * 1024 * 1024
LOCK = threading.Lock()
DEPENDENCIES_OK = False


def verify_dependencies():
    if not all(p.is_file() for p in REQUIRED):
        return False
    env = os.environ.copy()
    env.update({'LESSON_YUNET_MODEL': str(YUNET), 'HF_HOME': '/tmp/lesson-health-hf',
                'MPLCONFIGDIR': '/tmp/lesson-health-mpl'})
    try:
        check = subprocess.run([str(PYTHON), '-c', 'import scripts.inference_onnx_test'],
                               cwd=UPSTREAM, env=env, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=30)
        return check.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def ready():
    return DEPENDENCIES_OK and all(p.is_file() for p in REQUIRED)


def render(image_data: bytes, audio_data: bytes, caption: str = "") -> bytes:
    """Render exactly one still-image scene; paths are generated locally."""
    with wave.open(io.BytesIO(audio_data), 'rb') as wav:
        duration = wav.getnframes() / wav.getframerate()
        if duration <= 0 or wav.getnchannels() not in (1, 2) or wav.getsampwidth() != 2:
            raise ValueError('Expected nonempty 16-bit PCM WAV audio')
    frame = cv2.imdecode(np.frombuffer(image_data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None or frame.shape[0] < 100 or frame.shape[1] < 100:
        raise ValueError('Could not read the presenter image')
    with tempfile.TemporaryDirectory(prefix='lesson-render-', dir='/tmp') as tmp:
        root = Path(tmp)
        # Generate even dimensions and limit temporary storage; preserve aspect.
        w, h = frame.shape[1], frame.shape[0]
        scale = min(836 / w, 470 / h, 1)
        width, height = max(2, int(w * scale) // 2 * 2), max(2, int(h * scale) // 2 * 2)
        frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
        if not cv2.imwrite(str(root / 'presenter.jpg'), frame):
            raise RuntimeError('Could not prepare presenter image')
        (root / 'speech.wav').write_bytes(audio_data)
        config = {'task_0': {'video_path': str(root / 'presenter.jpg'),
                             'audio_path': str(root / 'speech.wav'),
                             'result_name': 'scene.mp4'}}
        (root / 'config.yaml').write_text(yaml.safe_dump(config), encoding='utf-8')
        env = os.environ.copy()
        env.update({'PATH': f'{PORT / "bin"}:' + env.get('PATH', ''),
                    'LESSON_YUNET_MODEL': str(YUNET), 'HF_HOME': str(root / 'hf-cache'),
                    'MPLCONFIGDIR': str(root / 'mpl-cache'), 'OMP_NUM_THREADS': '4',
                    'MKL_NUM_THREADS': '4'})
        command = [str(PYTHON), '-u', '-m', 'scripts.inference_onnx_test',
                   '--inference_config', str(root / 'config.yaml'),
                   '--result_dir', str(root / 'result'), '--whisper_dir', './models/whisper',
                   '--version', 'v15', '--batch_size', '1', '--fps', '25']
        done = subprocess.run(command, cwd=UPSTREAM, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        result = root / 'result/v15/scene.mp4'
        if done.returncode or not result.is_file() or not result.stat().st_size:
            print('Presenter inference failed', flush=True)
            raise RuntimeError('Presenter inference failed')
        # Normalize streams on the server so clients do not need AAC/H.264 encoders.
        # The subtitle file has a fixed local name: lesson text never enters a
        # shell command or an FFmpeg filter expression.
        vf = 'scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2:color=black'
        caption = ' '.join(caption.split())
        if caption:
            total_ms = max(1, round(duration * 1000))
            hours, rest = divmod(total_ms, 3600000)
            minutes, rest = divmod(rest, 60000)
            seconds, ms = divmod(rest, 1000)
            end = f'{hours:02}:{minutes:02}:{seconds:02},{ms:03}'
            (root / 'captions.srt').write_text(f'1\n00:00:00,000 --> {end}\n{caption}\n', encoding='utf-8')
            style = 'FontName=Arial,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H88000000,BorderStyle=3,Outline=1,Alignment=2,MarginV=25'
            vf += f",subtitles=captions.srt:force_style='{style}'"
        normalized = root / 'normalized.mp4'
        encoded = subprocess.run([str(FFMPEG), '-hide_banner', '-loglevel', 'error', '-y',
                                  '-i', str(result), '-map', '0:v:0', '-map', '0:a:0',
                                  '-vf', vf, '-r', '25', '-c:v', 'libx264', '-preset', 'veryfast',
                                  '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ar', '48000', '-ac', '1',
                                  '-b:a', '128k', '-movflags', '+faststart', str(normalized)],
                                 cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if encoded.returncode or not normalized.is_file() or not normalized.stat().st_size:
            print('Video normalization failed', flush=True)
            raise RuntimeError('Video normalization failed')
        result = normalized
        video = cv2.VideoCapture(str(result))
        try:
            fps = video.get(cv2.CAP_PROP_FPS)
            count = video.get(cv2.CAP_PROP_FRAME_COUNT)
            ok, _ = video.read()
        finally:
            video.release()
        if not ok or fps <= 0 or count / fps < duration - 0.13:
            raise RuntimeError('Rendered video is incomplete')
        return result.read_bytes()


class Handler(GuardedHTTPMixin, SimpleHTTPRequestHandler):
    def json(self, code: int, data: dict):
        payload = json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(payload)

    def allowed_origin(self):
        host = self.headers.get('Host', '')
        origin = self.headers.get('Origin')
        return host == self.server.public_host and (origin is None or origin == self.server.public_origin)

    def do_GET(self):
        if not self.access_guard_check():
            return
        if not self.allowed_origin():
            return self.json(403, {'error': 'Local access only'})
        route = urlsplit(self.path).path
        if route == '/api/health':
            return self.json(200 if ready() else 503, {'ready': ready()})
        if route in VOICE_FILES:
            model = VOICE_FILES[route]
            if not model.is_file():
                return self.json(503, {'error': 'Voice model is not installed'})
            with model.open('rb') as stream:
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Length', str(model.stat().st_size))
                self.send_header('Cache-Control', 'public, max-age=31536000, immutable')
                self.end_headers()
                shutil.copyfileobj(stream, self.wfile)
            return
        return super().do_GET()

    def do_HEAD(self):
        if not self.access_guard_check():
            return
        if not self.allowed_origin():
            self.send_error(403)
            return
        return super().do_HEAD()

    def do_POST(self):
        if not self.access_guard_check():
            return
        if not self.allowed_origin():
            return self.json(403, {'error': 'Local access only'})
        if urlsplit(self.path).path != '/api/render':
            return self.json(404, {'error': 'Not found'})
        if not ready():
            return self.json(503, {'error': 'Renderer is not ready'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length <= 0 or length > MAX_BODY:
                return self.json(413, {'error': 'Invalid scene request size'})
            data = json.loads(self.rfile.read(length))
            image = base64.b64decode(data['image_base64'], validate=True)
            audio = base64.b64decode(data['audio_base64'], validate=True)
            caption = data.get('caption', '')
            if not isinstance(caption, str):
                raise ValueError('Caption must be text')
        except (ValueError, TypeError, KeyError, binascii.Error, json.JSONDecodeError):
            return self.json(400, {'error': 'Invalid image or audio request'})
        if not LOCK.acquire(blocking=False):
            return self.json(409, {'error': 'Another scene is rendering'})
        try:
            result = render(image, audio, caption)
        except (ValueError, wave.Error, EOFError):
            return self.json(400, {'error': 'Image or WAV audio could not be read'})
        except Exception as exc:
            print('Render error:', type(exc).__name__, flush=True)
            return self.json(500, {'error': 'Scene rendering failed'})
        finally:
            LOCK.release()
        self.send_response(200)
        self.send_header('Content-Type', 'video/mp4')
        self.send_header('Content-Length', str(len(result)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(result)


def read_owner_secret(secret_file):
    """Read a small owner-only regular file without following symlinks."""
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(secret_file, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077 or info.st_size > 256:
            raise ValueError('Secret file must be an owner-only regular file')
        with os.fdopen(fd, 'r', encoding='ascii') as secret_stream:
            fd = -1
            return secret_stream.read(257).strip()
    finally:
        if fd >= 0:
            os.close(fd)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8766)
    parser.add_argument('--dist', type=Path, default=WORK / 'lesson-studio-public/dist')
    parser.add_argument('--public-origin', required=True, help='Exact public HTTPS origin, no trailing slash')
    parser.add_argument('--secret-file', type=Path, required=True, help='Owner-only file containing a random link key')
    args = parser.parse_args()
    dist = args.dist.resolve(strict=True)
    DEPENDENCIES_OK = verify_dependencies()
    guard = make_http_guard(origin=args.public_origin, link_secret=read_owner_secret(args.secret_file))
    server = ThreadingHTTPServer(('127.0.0.1', args.port),
        lambda *a, **kw: Handler(*a, directory=str(dist), **kw))
    server.access_guard = guard
    server.public_origin = guard.origin
    server.public_host = guard.host
    print('Experimental guarded local worker started.', flush=True)
    server.serve_forever()
