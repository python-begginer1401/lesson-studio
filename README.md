> **Development snapshot — not ready for use.** The current avatar renderer depends on an external service that rejected a free test; generation is not verified. The Saudi voice preview has been tested in Chromium, but complete video generation and captions are not verified end to end. Do not upload private material or share this version as a finished studio. See [RECOVERY-STATUS.md](RECOVERY-STATUS.md) for the current findings. The instructions below describe an older prototype and may no longer apply.

# Lesson Studio | استوديو الدروس

A static, browser-rendered script-to-talking-photo studio. No Streamlit server, cloud GPU account, API keys or paid credits. **Prototype: model inference and the deployment build have not been run end-to-end in the authoring environment.**

## Deploy once (GitHub Pages)
1. Create a NEW public GitHub repository `lesson-studio` (keep your existing Streamlit repository unchanged). Initialize with a README if needed.
2. Unzip the release. Upload the files inside the `lesson_studio` folder to the repository root, retaining `scripts/` and `.github/workflows/`. The latter is a hidden directory on macOS; press Command+Shift+. in Finder to reveal it. If GitHub's uploader skips it, create a new file named `.github/workflows/deploy.yml` using the browser's Add file > Create new file and paste the contents of the provided workflow. Commit to `main`.
3. In repository Settings > Pages, set Source to **GitHub Actions**. Under Actions, run **Publish Lesson Studio** (Run workflow) if the initial deployment did not start or failed before Pages was enabled. The workflow fetches the pinned model engine, builds the app and deploys it. It does not render any videos on GitHub's servers.
4. Open the deployment URL shown by GitHub (normally `https://<username>.github.io/lesson-studio/`). Use an updated desktop Chrome or Edge supporting WebGPU, WebCodecs H.264/AAC, JSPI and origin-private file storage.

## Using the website
- Choose a clear front-facing, closed-mouth photo you have permission to animate. It is cropped to a square and stored in the current browser, along with permission. Choose Arabic or English narration. This is a one-time setup on each browser.
- Paste a script or upload TXT, DOCX, or a text-based PDF. Scanned PDFs require OCR elsewhere; verify Arabic PDF extraction order before generating. Arabic TTS is Modern Standard Arabic, not a specific Saudi dialect; adding tashkeel can improve pronunciation.
- Run the short test first. Then click Create full video. The actual duration is determined by script length and speech speed; 30 minutes needs roughly 3,500–4,000 spoken words, depending on speed. No fixed 30-minute cap in this app.
- Keep the tab open and the computer awake. The first use downloads model weights and runtime assets. Long renders can take hours, use substantial disk space, and may fail on limited hardware. Stop finishes the current clip and saves completed clips as a partial video. It does not resume a crashed render. Completed MP4 is saved in browser-private storage and offered for download; clear website storage to remove retained files.
- Captions are burned in at phrase level, not word-by-word, and a separate SRT is generated. Each phrase is synthesized and rendered separately, then remuxed into a single video without re-encoding. Transitions and pauses may be noticeable. Square video resolution is 640×640; face/head animation, not full-body motion. Arabic lip sync quality is unverified. No automatic slide creation or translation.

## Models and code
- Ampixa TalkingHead: Apache-2.0, pinned source https://github.com/Ampixa/talkinghead/tree/887c7fc0581cd58ec68ab5f3951722befa861109 . Build script copies the documented browser driver and adds an optional caption overlay hook. Upstream LICENSE and NOTICE accompany the deployed files. Model weights are downloaded from the upstream pinned Hugging Face repository at runtime.
- Nabra TTS: https://github.com/Oddadmix/nabra-tts and https://huggingface.co/oddadmix/Nabra-7M-Distill-ONNX . Arabic MSA. Apache-2.0 package; consult upstream model terms.
- Kokoro TTS: https://github.com/hexgrad/kokoro and https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX . English female voice af_heart.
- Mediabunny: https://mediabunny.dev/ (MPL-2.0). Mammoth and PDF.js provide local text extraction. Third-party components retain their own licenses.
- No script, photo or generated audio is intentionally uploaded by the app. External CDNs and Hugging Face serve dependencies/model files; their normal request metadata is visible to them. Only animate consented photos and label generated videos as AI-generated.

## Validation
`npm test` checks text segmentation, subtitle formatting past 30 minutes and PCM WAV header. `node --check src.js` checks JavaScript syntax. The workflow also runs a Vite build. Actual GPU inference, Arabic lip sync, long clip muxing, and the hosted build remain unverified; do not assume production readiness until a sample renders successfully.
