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

## Two-scene browser test and timing

A 2026-12-16 local Chrome test entered `أهلاً. أهلاً.`, selected the Saudi voice and enabled captions. The actual browser submitted two separate scenes to the local renderer; both requests returned MP4 data. After a timestamp-offset correction, the browser joined the two real scenes and produced `browser-two-scenes.mp4` with 36 H.264 frames and AAC audio. Its measured container duration was 1.542667 seconds. The downloaded SRT contained two `أهلاً.` cues: 0.000–0.771 seconds and 0.771–1.543 seconds. A frame extracted from each scene showed the caption. The input scenes and a persistent test-browser profile were retained for debugging.

FFmpeg could decode both streams and exited successfully. When FFmpeg decoded video to its default null output, it emitted two non-monotonic DTS warnings for the **output video stream**; decoding audio alone emitted none. Repeating full video/audio decode with video passthrough and an output encoder time base of `1:57600` emitted no warning. Direct packet-copy to null also emitted no warning. An inspection of the input MP4's demuxed packet DTS found strictly increasing decode timestamps for all 36 video and 74 audio packets. This evidence indicates that the earlier warnings arose when the default null output rounded video timestamps to a coarser time base. It does not independently verify playback across devices, perceived A/V synchronization, or long-video behavior.

This test covers two very short scenes, one presenter, and local Chrome. It does not establish natural animation, production performance, reliability over longer scripts, remote accessibility, or readiness to share publicly.
