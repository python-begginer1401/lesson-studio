# Isolated presenter performance experiments

These scripts are experimental and are **not connected to the website**. They reuse the models and directory layout documented in `work/integration-worker/README.md`. `inference_cached.py` adapts the existing ONNX inference script so a single process retains its VAE, ONNX UNet, Whisper and face-parser objects between scenes. This cache assumes fixed test arguments and is not a production worker. `benchmark.py` renders a 0.68-second WAV with the Zainab image; `LESSON_BENCH_SCENES` sets the number of scenes and `LESSON_FORCE_CPU=1` selects CPU. No model downloads are performed.

Run from the directory containing `work`:

```sh
# Cold and warm CPU comparison (two scenes in a single process)
LESSON_FORCE_CPU=1 work/musetalk-mac/.venv/bin/python -u work/integration-accelerated/benchmark.py

# One CPU scene and one MPS scene, in separate processes
LESSON_FORCE_CPU=1 LESSON_BENCH_SCENES=1 work/musetalk-mac/.venv/bin/python -u work/integration-accelerated/benchmark.py
LESSON_BENCH_SCENES=1 work/musetalk-mac/.venv/bin/python -u work/integration-accelerated/benchmark.py

# Check CoreML execution on the small YuNet detector (not the presenter UNet)
work/musetalk-mac/.venv/bin/python -u work/integration-accelerated/coreml-small.py
```

The MPS run requires host graphics access. In the restricted execution environment MPS reported unavailable; with host access it reported available. The script prints the device actually chosen. It falls back to CPU if MPS is unavailable, so check this output. The UNet uses ONNX Runtime's CPU provider in both versions; the VAE and Whisper use MPS in the MPS run. The benchmark times one inference call including model loading, inference, face compositing, and MP4 encoding, but not the browser, caption burn, web server, or startup Python imports.

Measured on this Mac on 2026-12-16:

- Sandbox CPU, first and second scenes in one process with models retained: 53.691s and 51.568s, respectively.
- Host-access CPU, one scene: 51.670s.
- Host-access MPS, one scene: 26.385s. Its output decoded as H.264/AAC, 16 video frames at 25 fps; one frame was visually inspected.
- A small YuNet detector run reported CoreMLExecutionProvider as the execution provider in ONNX Runtime's profile; it loaded in 0.631s and ran once in 0.003s. This does not establish which Apple compute unit ran it, or whether CoreML can compile or speed up the 814 MB presenter UNet. The large UNet was not compiled because available disk space was limited.

These are single short experiments, not reliable benchmarks of long-form throughput, model quality, lip sync, or thermal behavior. The sample is a still presenter with lip movement and no natural eye, head, or body movement. The 26.385s MPS result is still much slower than real time. The running website and server were not modified by these acceleration tests.
