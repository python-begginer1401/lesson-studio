# Experimental local rendering bridge

This is a local-only development experiment, not a production deployment. It takes a presenter JPEG and a browser-generated WAV at `POST /api/render`, and returns a real MP4 with optional burned captions. The front end is responsible for scene splitting and assembly. It does not generate lifelike blinking or body motion, it does not provide online access, and it does not authenticate remote users. Do not expose it to the internet.

## Layout used for the test

The server expects these paths relative to its parent `work` directory:

- `musetalk-mac/.venv/bin/python` with the MuseTalk port's Python dependencies, OpenCV, PyYAML, ONNX Runtime 1.20.1, and imageio-ffmpeg.
- `musetalk-mac/bin/ffmpeg` pointing to an FFmpeg binary with libx264 and AAC.
- `musetalk-mac/upstream/` with MuseTalk model code restored from upstream, local model files, and `scripts/inference_onnx_test.py` from this directory.
- The original preprocessing adapter in this directory copied into `musetalk-mac/upstream/musetalk/utils/preprocessing.py` (for this experiment only).
- `models/face_detection_yunet_2023mar.onnx` in this folder (run `python3 install_yunet.py` from this folder to download and verify it), or set `LESSON_YUNET_MODEL` to another copy. SHA-256 `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`.
- `models/musetalkV15/unet_int8.onnx`: NextGenOmni's quantized MuseTalk 1.5 UNet (SHA-256 `02de46ed47a2863c77030af12ee874b139fab09e8a669380f601dc58122f37e6`) plus original VAE, Whisper tiny and face-parser files listed in `server.py`. The adapter uses these alongside the original MuseTalk inference code. Model availability, integrity and license obligations need a proper installer for deployment.
- `saudi-model/model.onnx` and `saudi-model/voices.bin`, served locally to the browser for Saudi speech generation.
- An integrated frontend build, supplied with `--dist`.

Example from the common parent of `work`:

```sh
work/musetalk-mac/.venv/bin/python -u work/integration-worker/server.py --dist work/lesson-studio-integrated/dist
```

The listener is intentionally bound to 127.0.0.1. `/api/health` reports readiness based on required files and imports, not on an end-to-end render. Requests are handled serially, and each scene reloads all models: a 0.68-second, 16-frame test took 59.6 seconds in this environment. This is not a long-form performance benchmark. The UI cannot currently be shared remotely through this server. A production setup needs secure access, job handling, recovery, capacity limits, and end-to-end tests.

The inherited ONNX inference script was adapted from MuseTalk; preserve upstream notices and review the model and dependency licenses before distribution.

## Local browser result

On 2026-12-16, a local Chrome test entered `أهلاً`, selected the Saudi voice, chose Zainab, enabled captions, and used the integrated short-preview button. The browser loaded the Saudi model from the local server, synthesized speech, sent its WAV and image to `/api/render`, received a captioned scene, and produced a 0.65-second 640×360 H.264/AAC MP4. A decoded frame showed the Arabic caption. This test exercises one short scene only and says nothing about natural movement, other presenters, longer scripts, phone compatibility, reliable public access, or deployment readiness. Synthesis/voice quality and lip sync have not been independently judged.
