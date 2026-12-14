#!/usr/bin/env bash
set -euo pipefail
# One short, non-production quality experiment. Never use as a generation service.
workspace_root="$PWD"
test_root="${RUNNER_TEMP:-/tmp}/lesson-presenter-test"
mkdir -p "$test_root"
node scripts/saudi-smoke.mjs "$test_root/saudi.wav"
git clone -q https://github.com/barnent1/musetalk-mac.git "$test_root/port"
git -C "$test_root/port" checkout -q 7fd019315127d7f31e2e7f9853547ddceabbeb6e
git clone -q https://github.com/TMElyralab/MuseTalk.git "$test_root/upstream-source"
git -C "$test_root/upstream-source" checkout -q c7513c27150a86d8c11222a5058940269fd06196
cd "$test_root/port/upstream"
cp -R "$test_root/upstream-source/musetalk/models" musetalk/models
# Experimental CPU face detector avoids the unavailable Mac graphics context.
cp "$workspace_root/local/yunet_preprocessing.py" musetalk/utils/preprocessing.py
curl -fsSL --retry 3 -o "$test_root/yunet.onnx" 'https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/face_detection_yunet_2023mar.onnx'
printf '%s  %s\n' '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4' "$test_root/yunet.onnx" | sha256sum -c -
export LESSON_YUNET_MODEL="$test_root/yunet.onnx"
# The published port suppresses failures and assumes every input is video.
python - <<'PY'
from pathlib import Path
p=Path('scripts/inference.py')
s=p.read_text().replace('            shutil.rmtree(save_dir_full)\n', '            if get_file_type(video_path) == "video":\n                shutil.rmtree(save_dir_full)\n')
s=s.replace('        except Exception as e:\n            print("Error occurred during processing:", e)\n', '        except Exception as e:\n            print("Error occurred during processing:", e)\n            raise\n')
p.write_text(s)
PY
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 LIBGL_ALWAYS_SOFTWARE=1
export HF_HOME="$test_root/huggingface" MPLCONFIGDIR="$test_root/matplotlib"
# Test the graphics context and Python imports before downloading large model files.
python -c "import scripts.inference; print('Presenter imports without graphics context: OK')"
mkdir -p models/musetalkV15 models/sd-vae models/whisper models/face-parse-bisent
curl -fsSL --retry 3 -o models/musetalkV15/unet.pth 'https://huggingface.co/TMElyralab/MuseTalk/resolve/b32b9e5e6dcb70f4c9206ca35d094a6e9eec5975/musetalkV15/unet.pth'
curl -fsSL --retry 3 -o models/musetalkV15/musetalk.json 'https://huggingface.co/TMElyralab/MuseTalk/resolve/b32b9e5e6dcb70f4c9206ca35d094a6e9eec5975/musetalkV15/musetalk.json'
curl -fsSL --retry 3 -o models/sd-vae/config.json 'https://huggingface.co/stabilityai/sd-vae-ft-mse/resolve/31f26fdeee1355a5c34592e401dd41e45d25a493/config.json'
curl -fsSL --retry 3 -o models/sd-vae/diffusion_pytorch_model.bin 'https://huggingface.co/stabilityai/sd-vae-ft-mse/resolve/31f26fdeee1355a5c34592e401dd41e45d25a493/diffusion_pytorch_model.bin'
for name in config.json pytorch_model.bin preprocessor_config.json; do curl -fsSL --retry 3 -o "models/whisper/$name" "https://huggingface.co/openai/whisper-tiny/resolve/169d4a4341b33bc18d8881c4b69c2e104e1cc0af/$name"; done
curl -fsSL --retry 3 -o models/face-parse-bisent/79999_iter.pth 'https://huggingface.co/camenduru/MuseTalk/resolve/5cfe77e50e1dc10ac599e5340d610d69a5086af2/face-parse-bisent/79999_iter.pth'
curl -fsSL --retry 3 -o models/face-parse-bisent/resnet18-5c106cde.pth 'https://download.pytorch.org/models/resnet18-5c106cde.pth'
printf '%s\n' \
 '7ebf6c98c181e20838e4c0054e96e944ac60d5d692cc01db42839fe11b787007  models/musetalkV15/unet.pth' \
 '1b4889b6b1d4ce7ae320a02dedaeff1780ad77d415ea0d744b476155c6377ddc  models/sd-vae/diffusion_pytorch_model.bin' \
 '9607f98a2b22d9e229ae43c52ecea79dcede9e0c5cfae67e8da6eda86d8aac1d  models/whisper/pytorch_model.bin' \
 '468e13ca13a9b43cc0881a9f99083a430e9c0a38abd935431d1c28ee94b26567  models/face-parse-bisent/79999_iter.pth' \
 '5c106cde386e87d4033832f2996f5493238eda96ccf559d1d62760c4de0613f8  models/face-parse-bisent/resnet18-5c106cde.pth' | sha256sum -c -
ffmpeg -hide_banner -loglevel error -y -i "$workspace_root/public/avatars/zainab.jpg" -vf scale=836:470 -frames:v 1 "$test_root/zainab.jpg"
cat > "$test_root/config.yaml" <<YAML
task_0:
  video_path: "$test_root/zainab.jpg"
  audio_path: "$test_root/saudi.wav"
  result_name: "zainab-saudi.mp4"
YAML
python -u -m scripts.inference --inference_config "$test_root/config.yaml" --result_dir "$test_root/results" --unet_model_path ./models/musetalkV15/unet.pth --unet_config ./models/musetalkV15/musetalk.json --whisper_dir ./models/whisper --version v15 --batch_size 1 --fps 25
video="$test_root/results/v15/zainab-saudi.mp4"
test -s "$video"
python - "$video" <<'PYVIDEO'
import cv2,sys
v=cv2.VideoCapture(sys.argv[1])
count, fps = v.get(cv2.CAP_PROP_FRAME_COUNT), v.get(cv2.CAP_PROP_FPS)
print('frames', count, 'fps', fps)
if count < 1 or fps <= 0: raise SystemExit('Output video is invalid')
PYVIDEO
ffmpeg -hide_banner -i "$video" 2>&1 | head -20 || true
mkdir -p "$workspace_root/presenter-test-output"
cp "$video" "$workspace_root/presenter-test-output/"
ffmpeg -hide_banner -loglevel error -y -ss 0.3 -i "$video" -frames:v 1 "$workspace_root/presenter-test-output/frame.png"
