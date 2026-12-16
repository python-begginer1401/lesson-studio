"""Experimental YuNet replacement for LivePortrait's source face detector.

OpenCV's YuNet (2023mar) is MIT-licensed. This adapter is not quality or
production verified. It returns five facial landmarks for refinement by
LivePortrait's 203-point landmark model.
"""
import os
from types import SimpleNamespace

import cv2
import numpy as np


class FaceAnalysisDIY:
    def __init__(self, **kwargs):
        model_path = os.environ.get("LESSON_YUNET_MODEL")
        if not model_path or not os.path.isfile(model_path):
            raise FileNotFoundError("YuNet face detector is missing")
        self.detector = cv2.FaceDetectorYN.create(model_path, "", (320, 320),
                                                  score_threshold=0.8)

    def prepare(self, **kwargs):
        return None

    def warmup(self):
        return None

    def get(self, image, **kwargs):
        h, w = image.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(image)
        if faces is None:
            return []
        # Fail closed on ambiguous images: a presenter must contain one face.
        if len(faces) != 1:
            raise ValueError(f"Expected one face; found {len(faces)}")
        points = np.asarray(faces[0, 4:14], dtype=np.float32).reshape(5, 2)
        return [SimpleNamespace(landmark_2d_106=points)]
