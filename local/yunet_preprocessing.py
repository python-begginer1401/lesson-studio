"""Experimental CPU face-box adapter for MuseTalk; not yet production verified.

Model: OpenCV Zoo YuNet 2023mar, MIT, copyright Shiqi Yu.
SHA-256: 8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4
"""
from pathlib import Path
import os
import cv2
import numpy as np

coord_placeholder = (0.0, 0.0, 0.0, 0.0)
_model = os.environ.get('LESSON_YUNET_MODEL', 'models/yunet/face_detection_yunet_2023mar.onnx')

def read_imgs(img_list):
    images = []
    for path in img_list:
        frame = cv2.imread(str(path))
        if frame is None:
            raise ValueError(f'Could not read input image: {path}')
        images.append(frame)
    return images

def get_landmark_and_bbox(img_list, upperbondrange=0):
    if not Path(_model).is_file():
        raise FileNotFoundError('The face-detection model is not installed')
    frames = read_imgs(img_list)
    detector = cv2.FaceDetectorYN.create(_model, '', (320, 320), score_threshold=0.8)
    boxes = []
    for frame in frames:
        h, w = frame.shape[:2]
        detector.setInputSize((w, h))
        _, faces = detector.detect(frame)
        if faces is None or len(faces) != 1:
            boxes.append(coord_placeholder)
            continue
        face = faces[0]
        x, y, width, height = (float(v) for v in face[:4])
        eyes_y = (float(face[5]) + float(face[7])) / 2
        nose_y = float(face[9])
        bridge_y = eyes_y + 0.12 * (nose_y - eyes_y) + upperbondrange
        bottom = min(h, int(round(y + height)))
        top = max(0, int(round(2 * bridge_y - bottom)))
        left, right = max(0, int(x)), min(w, int(round(x + width)))
        boxes.append((left, top, right, bottom) if right > left and bottom > top else coord_placeholder)
    return boxes, frames

def get_bbox_range(img_list, upperbondrange=0):
    boxes, _ = get_landmark_and_bbox(img_list, upperbondrange)
    return f'{len(boxes)} images; {sum(box != coord_placeholder for box in boxes)} faces found'
