"""Test CoreML on a small face detector, not on the presenter UNet."""
import json,tempfile,time
from pathlib import Path
import numpy as np
import onnxruntime as ort
root=Path(__file__).resolve().parents[1]
model=root/'integration-worker/models/face_detection_yunet_2023mar.onnx'
with tempfile.TemporaryDirectory(prefix='lesson-coreml-small-',dir='/tmp') as tmp:
    opts=ort.SessionOptions()
    opts.enable_profiling=True
    opts.profile_file_prefix=str(Path(tmp)/'profile')
    t=time.monotonic()
    sess=ort.InferenceSession(str(model),sess_options=opts,
        providers=[('CoreMLExecutionProvider',{'ModelFormat':'MLProgram','MLComputeUnits':'ALL'}),'CPUExecutionProvider'])
    load=time.monotonic()-t
    feed={sess.get_inputs()[0].name:np.zeros((1,3,640,640),dtype=np.float32)}
    t=time.monotonic()
    out=sess.run(None,feed)
    elapsed=time.monotonic()-t
    profile=json.loads(Path(sess.end_profiling()).read_text())
    providers=sorted(set(e.get('args',{}).get('provider','') for e in profile if e.get('args',{}).get('provider')))
    print('requested',sess.get_providers(),'profile_node_providers',providers,'outputs',len(out),'load_seconds',round(load,3),'run_seconds',round(elapsed,3),flush=True)
