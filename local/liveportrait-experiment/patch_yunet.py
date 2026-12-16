"""Patch a pinned LivePortrait checkout for a short YuNet-only experiment."""
from pathlib import Path

p = Path('src/utils/cropper.py')
s = p.read_text()
a = 'from .face_analysis_diy import FaceAnalysisDIY'
b = 'from .yunet_analysis import FaceAnalysisDIY'
if s.count(a) != 1:
    raise RuntimeError('Unsupported cropper: face detector import not found')
s = s.replace(a, b)
a = '            lmk = src_face.landmark_2d_106  # this is the 106 landmarks from insightface'
b = '''            # Refine YuNet five points into LivePortrait's 203-point landmarks
            # before computing the source crop. This path has not been validated.
            lmk = self.human_landmark_runner.run(img_rgb, src_face.landmark_2d_106)'''
if s.count(a) != 1:
    raise RuntimeError('Unsupported cropper: source landmark code not found')
s = s.replace(a, b)
p.write_text(s)
