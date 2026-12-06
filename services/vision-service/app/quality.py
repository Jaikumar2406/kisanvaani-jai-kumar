"""Photo quality check (P39): is the photo good enough to judge a leaf from?

Brightness is the mean grey level; sharpness is the variance of the Laplacian on
the photo resized to 512 px wide, so phone resolution does not change the
score. Thresholds were set on the three pack images (6 Dec 2026):

    leaf_clear_synthetic  brightness 162.5  sharpness 59.5   -> ok
    leaf_too_dark         brightness  19.3  sharpness  0.7   -> too_dark
    leaf_blurry           brightness 162.6  sharpness  0.6   -> too_blurry

Darkness is checked first: a dark photo is also flat, but "add light" is the
right advice for it. The clear pack image is synthetic with flat colours, so
real photos usually score far higher than 59.5; the blur limit sits well
between the two pack cases.
"""

from __future__ import annotations

import cv2
import numpy as np

MIN_BRIGHTNESS = 50.0
MAX_BRIGHTNESS = 240.0
MIN_SHARPNESS = 8.0
MIN_SIDE_PX = 200
WORK_WIDTH = 512


def assess(data: bytes) -> dict:
    """``{"status": "ok"|"retake", "reason", "brightness", "sharpness", "width", "height"}``."""

    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        return {"status": "retake", "reason": "unreadable", "brightness": None, "sharpness": None}

    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    brightness = float(gray.mean())
    resized = cv2.resize(gray, (WORK_WIDTH, max(1, round(height * WORK_WIDTH / width))))
    sharpness = float(cv2.Laplacian(resized, cv2.CV_64F).var())

    reason = None
    if min(width, height) < MIN_SIDE_PX:
        reason = "too_small"
    elif brightness < MIN_BRIGHTNESS:
        reason = "too_dark"
    elif brightness > MAX_BRIGHTNESS:
        reason = "too_bright"
    elif sharpness < MIN_SHARPNESS:
        reason = "too_blurry"

    return {
        "status": "retake" if reason else "ok",
        "reason": reason,
        "brightness": round(brightness, 1),
        "sharpness": round(sharpness, 1),
        "width": width,
        "height": height,
    }
