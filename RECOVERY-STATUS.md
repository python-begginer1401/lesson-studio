# Recovery status

This checkout is based on public commit `5b4c5640ba5378b10ae9a8a394a49b5eaf6e14c8`. The newer `studio-local` branch was not available. It is not a restoration of that branch.

The public page referenced a missing `src.js`. That file has been recovered from the repository's `src 2.js`, and the unused `nabra-tts` dependency and unrelated engine-vendoring steps have been removed. PDF import now refuses files with pages from which no text can be extracted, instead of silently omitting those pages.

## Important limitations

The original recovered implementation was an unverified prototype that sent lesson data and images to third-party services. The separate local integration experiment described below replaces that route for Saudi speech and avatar generation, but remains unverified for production. It does not satisfy the requested self-hosted, private, unrestricted rendering architecture. Complete generation workflows, voice quality, model licensing, long-form rendering, resilience, accessibility, mobile operation and production deployment have not been verified. Do not use private lesson content with this prototype or treat it as production ready. The original README describes a different implementation and is retained for historical context.

The next necessary engineering milestone is a real locally hosted inference worker, with verified model weights and licensing, durable jobs, segment checkpoints, and end-to-end tests on the target Mac. Do not publish this prototype as the completed product.

## Local speech experiment

Nabra MSA 7M was exercised locally on this Mac through its Node/WASM runtime. A 5.20-second Arabic sample was generated with both FP32 and FP16 models; FP32 generation took about 0.64 seconds after model loading. This measures speech synthesis only. The sample was not a rendered avatar video, and pronunciation has not been independently assessed. At that earlier point the browser integration built but had not been tested in a browser; subsequent browser tests are recorded below. Nabra's code and model are Apache-2.0, while its embedded eSpeak NG is GPL-3.0-or-later; assess distribution obligations before release.

## Avatar engine experiments

MuseTalk's Apple Silicon port was investigated but not verified: it specifies macOS 14 or newer, whereas this environment reports macOS 13.0.1. Its 3.4 GB model download remains incomplete. A separate Wav2Lip test setup is also incomplete. Wav2Lip has a noncommercial restriction, and neither candidate has been integrated into a verified product.

## Local avatar proof of concept

A real 2.35-second sample was produced using the provided Zainab image, the local Nabra MSA speech output, and Wav2Lip GAN on CPU. The MP4 contains H.264 video at 25 fps and AAC audio. The first output had 56 frames (2.24 seconds) for 2.35 seconds of narration. The test renderer was modified to extend the final audio feature, and the repeated output contains 59 frames (2.36 seconds). The model changed the mouth region; the source photo otherwise remained static, including head, eyes and hands. There is visible softness in the face. Lip-sync quality and pronunciation have not been independently assessed. This is a standalone experiment, not an integrated application, and Wav2Lip's noncommercial restrictions remain. The downloaded model files' SHA-256 digests matched their published download metadata. PyTorch reported MPS unavailable in this execution environment; CPU was used. Long-form rendering, other presenters, captions, recovery, and deployment remain unverified.

A subsequent test rendered the same 2.35-second MSA speech for all six built-in images. Each output had 59 frames at 25 fps, and one frame from each file decoded successfully and retained the intended presenter image. This verifies short local inference for each image only. It does not verify the website, longer lessons, animation of the eyes or body, pronunciation, synchronization by human review, or production deployment.

## Saudi voice update

The Nabra Saudi 7M ONNX model was run locally through an adapted Nabra JavaScript runtime. A Saudi Arabic phrase produced 3.6 seconds of 24 kHz speech with finite audio samples. This verified generation in Node, not pronunciation or quality by listening. The development interface now selects this voice by default and can request it locally in the browser after downloading model files. At that earlier point the browser integration had not yet been exercised. Later browser and local rendering tests are recorded below. The public website has not been updated.

At the time of this voice update, the checkout still used a third-party service for avatar generation; subsequent experiments added a local renderer, but do not yet provide a complete secure public site. Do not deploy it as a completed product. The third-party Saudi ONNX export is Apache-2.0; the voice runtime includes eSpeak NG under GPL-3.0-or-later.

## Arabic caption rendering test

A short local test burned an SRT cue into a previously generated test video with FFmpeg/libass. A decoded frame showed connected Arabic letters in right-to-left order; the cue was placed below the presenter's face. This does not verify caption alignment for longer scripts or integration into the website. `local/burn_captions.py` records the tested approach and writes the output atomically.

## Existing cloud service test

A test using a publicly available presenter image and a synthetic sample was submitted to the existing LongCat service. The queue accepted the request, but generation failed because its configured GPU duration required a paid Hugging Face upgrade. The existing website therefore cannot be considered a verified free-generation solution.

## Presenter and publishing check

The existing public LongCat GPU service rejected an anonymous test because the configured GPU duration requires a paid upgrade. MuseTalk's Apple Silicon port was investigated as an alternative. Its published checkout omitted model source files, which were restored from the upstream MuseTalk repository for the experiment. Import then failed when MediaPipe could not create the graphics context in this environment. `sw_vers` reports macOS 13.0.1 here, while that port lists macOS 14 or newer; PyTorch reported MPS unavailable. The 3.4 GB model download was stopped and the incomplete file removed to avoid using the Mac's limited free disk space. At that earlier point, no MuseTalk video had been generated or evaluated; later experiments are recorded below.

The current GitHub Pages URL still serves the older application. No update has been published, no remote worker is running, and no end-to-end generation test has passed. The GitHub integration is connected; the recovery work is saved on the codex/lesson-studio-recovery branch.

## Browser voice preview

GitHub Actions run 49375889878 generated a 2.20-second Saudi voice preview in Chromium. The check also confirmed that the preview made no requests to Hugging Face Space inference endpoints. Full rendering, captions, playback on mobile, voice quality and the live site remain unverified.

## Latest presenter experiment

A 3.6-second Saudi speech sample was rendered with MuseTalk 1.5 on a GitHub Actions CPU runner, including a separate successful run using the headless YuNet face detector (run 49384961379). This is a development test only, not a production service or an end-to-end studio test. The earlier MediaPipe render kept the head and eyes fixed, with no blinking, so it does not establish natural or acceptable presenter quality. The YuNet run also does not establish that quality. Mac inference, captions integrated with rendering, longer lessons, durable jobs, and secure public access are still unverified or unbuilt. Do not publish or describe the current prototype as a completed studio.

## Apple Silicon CPU experiment

An experimental adapter ran the quantized MuseTalk 1.5 ONNX UNet (NextGenOmni export, SHA-256 02de46ed47a2863c77030af12ee874b139fab09e8a669380f601dc58122f37e6) on the Mac's CPU with YuNet and the original VAE and Whisper models. A 0.68-second Saudi speech test produced a 16-frame, 25 fps H.264/AAC MP4 after resizing the source to an even frame size. The 16 UNet/VAE iterations took about 46 seconds, excluding initialization and compositing; it is a short proof of inference, not a production benchmark. A decoded frame was inspected, but the video has not been evaluated for natural movement, lip synchronization, pronunciation, or user acceptance. The input was a still image, so blinking and head movement are absent. The experiment did not include captions, a running web service, remote access, long lessons, or end-to-end application integration. An initial encoding failure on odd image dimensions was addressed for the test by resizing, and FFmpeg commands were changed to report failure. The experimental patch is saved in local/musetalk-onnx-experiment.patch; it requires the pinned source, model files, and face detector used in earlier tests and is not a production installer.

## Local integrated experiment — 2026-12-16

A separate local-only worker and frontend were connected. A real Chrome test entered «أهلاً», synthesized Saudi speech using model files served from the Mac, rendered one Zainab scene on the Mac, burned Arabic captions using FFmpeg/libass, and assembled a 0.65-second 640×360 H.264/AAC MP4. A decoded frame showed the caption. This was one very short scene and was not assessed for natural facial movement, pronunciation, or lip synchronization. The still-image presenter does not blink or move her head. The worker reloads the models each scene; an earlier 0.68-second scene took about 60 seconds. No long lesson, mobile device, stable internet connection, or public deployment has been tested. The worker is loopback-only and must not be exposed directly.

Browser integration tests in GitHub Actions run 49842674877 used real Saudi voice synthesis but a deliberately synthetic mock renderer to test scene requests, MP4 assembly, and SRT. They are not a test of real avatar quality or live rendering. The actual 0.65-second rendering test above took place locally.

An isolated access-guard prototype has synthetic tests and a loopback smoke test, but it is not integrated into the worker or tested behind HTTPS or a real tunnel. A stable online link requires additional security, a suitable configured connection, and end-to-end verification. No complete or production-ready site has been published.

A follow-up experiment combined the access guard, actual frontend, local Saudi voice, captions, and renderer behind a loopback-only, self-signed HTTPS proxy. Chrome successfully exchanged a test link for a session cookie, submitted a one-word lesson, and obtained an approximately 0.65-second captioned H.264/AAC MP4 and SRT download. This validates one local protected path, not a real public tunnel, mobile devices, natural movement, long lessons, or production security. See the experimental guarded-worker notes for the exact test and outstanding work.

A same-permissions local benchmark rendered a 0.68-second clip in 51.670 seconds on CPU and 26.385 seconds using MPS for the VAE and Whisper (ONNX UNet remained on CPU). One frame and the output streams were checked. This is a single short sample, still far slower than real time; the acceleration experiment is not integrated into the website and is not a long-form or quality validation.

A separate eyes-only LivePortrait experiment generated one second with subtle eye movement and a stable mouth, but no full blink or head movement. It did not include speech and used a demonstration driving video whose rights for this use have not been established. It is not a production presenter. See the separate codex/presenter-motion-experiment branch for findings.

A first real two-scene browser test rendered both scenes but failed while joining them because AAC packets began before zero. The joiner was changed to account for the earliest and latest actual packet times across video and audio. A packet-level regression joined the previously generated real short clip twice and FFmpeg decoded the 1.34-second result. A subsequent local Chrome test made two real render requests and assembled a 1.543-second H.264/AAC MP4 with 36 video frames and two correctly timed SRT cues. Both caption frames were inspected. FFmpeg decoding with an appropriate output time base completed without warnings. This is a two-scene test only, not verification of long lessons, motion quality, mobile devices or online deployment.
