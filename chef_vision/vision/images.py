"""Turns camera frames into images suitable for AI analysis."""

from __future__ import annotations

import cv2
import numpy as np

# Larger images are downscaled by the API anyway; sending less is faster.
MAX_SIDE = 1568


def frame_to_jpeg(frame_bgr: np.ndarray, max_side: int = MAX_SIDE, quality: int = 85) -> bytes:
    if frame_bgr is None or frame_bgr.size == 0:
        raise ValueError("Empty camera frame")
    height, width = frame_bgr.shape[:2]
    scale = min(1.0, max_side / float(max(height, width)))
    if scale < 1.0:
        frame_bgr = cv2.resize(
            frame_bgr, (int(width * scale), int(height * scale)), interpolation=cv2.INTER_AREA
        )
    ok, buffer = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise ValueError("Could not encode camera frame as JPEG")
    return buffer.tobytes()
