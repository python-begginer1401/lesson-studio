"""Isolated two-scene CPU experiment; not used by the web server."""
import os,sys,time,shutil,tempfile,types
from pathlib import Path
root=Path(__file__).resolve().parents[1]
port=root/'musetalk-mac'
upstream=port/'upstream'
os.environ.update({'PATH':str(port/'bin')+':'+os.environ.get('PATH',''),
                   'LESSON_YUNET_MODEL':str(root/'integration-worker/models/face_detection_yunet_2023mar.onnx'),
                   'HF_HOME':'/tmp/lesson-benchmark-hf','MPLCONFIGDIR':'/tmp/lesson-benchmark-mpl',
                   'OMP_NUM_THREADS':'4','MKL_NUM_THREADS':'4','PYTORCH_ENABLE_MPS_FALLBACK':'1'})
os.chdir(upstream)
sys.path.insert(0,str(upstream))
sys.path.insert(0,str(root/'integration-accelerated'))
import cv2
import yaml
import inference_cached
with tempfile.TemporaryDirectory(prefix='lesson-perf-',dir='/tmp') as tmp:
    tmp=Path(tmp)
    image=cv2.imread(str(root/'lesson-studio-public/public/avatars/zainab.jpg'))
    cv2.imwrite(str(tmp/'presenter.jpg'),cv2.resize(image,(836,470),interpolation=cv2.INTER_AREA))
    shutil.copyfile(root/'saudi-short.wav',tmp/'speech.wav')
    for i in range(int(os.getenv('LESSON_BENCH_SCENES','2'))):
        cfg=tmp/f'config{i}.yaml'
        cfg.write_text(yaml.safe_dump({'task_0':{'video_path':str(tmp/'presenter.jpg'),'audio_path':str(tmp/'speech.wav'),'result_name':f'scene{i}.mp4'}}))
        args=types.SimpleNamespace(ffmpeg_path=str(port/'bin'),gpu_id=0,vae_type='sd-vae',unet_config='',unet_model_path='',whisper_dir='./models/whisper',inference_config=str(cfg),bbox_shift=0,result_dir=str(tmp/f'result{i}'),extra_margin=10,fps=25,audio_padding_length_left=2,audio_padding_length_right=2,batch_size=int(os.getenv('LESSON_BENCH_BATCH','1')),output_vid_name=None,use_saved_coord=False,saved_coord=False,use_float16=False,parsing_mode='jaw',left_cheek_width=90,right_cheek_width=90,version='v15')
        t=time.monotonic()
        inference_cached.main(args)
        result=tmp/f'result{i}/v15/scene{i}.mp4'
        if not result.is_file() or not result.stat().st_size: raise RuntimeError('No output')
        print(f'BENCHMARK scene={i+1} seconds={time.monotonic()-t:.3f} bytes={result.stat().st_size}',flush=True)
        if os.getenv('LESSON_BENCH_CAPTURE'): shutil.copyfile(result,os.environ['LESSON_BENCH_CAPTURE'])
