"""P39: photo quality check on the pack's three test images and edge cases."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "images" / "quality_tests"


def _quality():
    spec = importlib.util.spec_from_file_location("kv_quality", ROOT / "services" / "vision-service" / "app" / "quality.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


quality = _quality()


def _jpeg(image) -> bytes:
    return cv2.imencode(".jpg", image)[1].tobytes()


@pytest.mark.parametrize(
    ("name", "status", "reason"),
    [
        ("leaf_clear_synthetic.jpg", "ok", None),
        ("leaf_too_dark.jpg", "retake", "too_dark"),
        ("leaf_blurry.jpg", "retake", "too_blurry"),
    ],
)
def test_pack_images(name, status, reason):
    result = quality.assess((IMAGES / name).read_bytes())
    assert (result["status"], result["reason"]) == (status, reason)


def test_dark_is_reported_before_blur():
    # The dark sample is also flat; "add light" is the useful advice.
    result = quality.assess((IMAGES / "leaf_too_dark.jpg").read_bytes())
    assert result["sharpness"] < quality.MIN_SHARPNESS and result["reason"] == "too_dark"


def test_margins_around_the_thresholds():
    clear = quality.assess((IMAGES / "leaf_clear_synthetic.jpg").read_bytes())
    blurry = quality.assess((IMAGES / "leaf_blurry.jpg").read_bytes())
    assert clear["sharpness"] > 5 * quality.MIN_SHARPNESS
    assert blurry["sharpness"] < quality.MIN_SHARPNESS / 5


def test_sharpness_does_not_depend_on_photo_size():
    image = cv2.imread(str(IMAGES / "leaf_clear_synthetic.jpg"))
    small = quality.assess(_jpeg(image))["sharpness"]
    large = quality.assess(_jpeg(cv2.resize(image, (1600, 1200), interpolation=cv2.INTER_NEAREST)))["sharpness"]
    assert abs(small - large) / small < 0.5


def test_overexposed_tiny_and_broken_photos():
    assert quality.assess(_jpeg(np.full((600, 800, 3), 252, np.uint8)))["reason"] == "too_bright"
    assert quality.assess(_jpeg(np.full((100, 120, 3), 128, np.uint8)))["reason"] == "too_small"
    assert quality.assess(b"not an image")["reason"] == "unreadable"
    assert quality.assess(b"")["reason"] == "unreadable"
