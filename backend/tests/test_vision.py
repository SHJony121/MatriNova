from dataclasses import replace
from io import BytesIO

import cv2
import numpy as np
import pytest
from PIL import Image

from backend.app.anemia import roi_extraction as roi
from backend.app.anemia.feature_extraction import (
    erythema_index,
    extract,
    high_hue_ratio,
)
from backend.app.anemia.image_quality import (
    ScreeningError,
    check_quality,
    read_image,
    validate_masks,
)
from backend.app.anemia.preprocessing import pediatric_roi
from backend.app.anemia.white_balance import balance
from backend.app.config import QUALITY


@pytest.mark.parametrize("value,code", [(10, "dark"), (248, "bright"), (142, "blur")])
def test_quality_retake(value, code):
    with pytest.raises(ScreeningError) as error:
        check_quality(np.full((270, 360, 3), value, np.uint8))
    assert error.value.code == code


def test_decode():
    with pytest.raises(ScreeningError, match="JPEG"):
        read_image(b"garbage")
    data = BytesIO()
    Image.new("RGB", (180, 200)).save(data, format="PNG")
    with pytest.raises(ScreeningError) as err:
        read_image(data.getvalue())
    assert err.value.code == "resolution"
    with pytest.raises(ScreeningError) as err:
        read_image(data.getvalue(), "image/jpeg")
    assert err.value.status == 415
    hidden = BytesIO()
    Image.new("RGBA", (400, 300), (80, 93, 100, 0)).save(hidden, format="PNG")
    with pytest.raises(ScreeningError) as err:
        read_image(hidden.getvalue())
    assert err.value.code == "transparent"


def test_no_eye_or_tiny_masks(monkeypatch):
    monkeypatch.setattr(roi, "eye_boxes", lambda rgb: [])
    stripes = np.indices((480, 640))[0] % 20 < 10
    rgb = np.repeat(np.where(stripes, 200, 58)[:, :, None], 3, axis=2).astype(np.uint8)
    check_quality(rgb)
    with pytest.raises(ScreeningError):
        roi.segment(rgb, lambda eye: np.zeros(eye.shape[:2], bool))
    mask = np.zeros((200, 200), bool)
    with pytest.raises(ScreeningError):
        validate_masks(mask, mask)
    mask[:60] = True
    with pytest.raises(ScreeningError):
        validate_masks(mask, mask)


def test_face_mesh_crop_and_glare(monkeypatch):
    # Geometric unit fixture, never a training image or Hb label.
    eye = np.full((400, 500, 3), [126, 88, 50], dtype=np.uint8)
    cv2.ellipse(eye, (250, 177), (210, 145), 0, 0, 360, (175, 72, 100), -1)
    cv2.ellipse(eye, (250, 140), (205, 98), 0, 0, 360, (205, 212, 217), -1)
    cv2.circle(eye, (250, 97), 74, (30, 38, 44), -1)
    cv2.circle(eye, (150, 124), 12, (255, 255, 255), -1)
    rgb = np.pad(eye, ((40, 40), (20, 20), (0, 0)))
    monkeypatch.setattr(roi, "eye_boxes", lambda _: [(20, 40, 520, 440)])

    def outline(crop):
        assert crop.shape == eye.shape
        return (crop == [175, 72, 100]).all(2) & (np.indices(crop.shape[:2])[0] > 250)

    sclera, lid, method = roi.segment(rgb, outline)
    assert method == "face_mesh" and sclera.any() and lid.any()
    assert not sclera[164, 170] and not (lid & sclera).any()
    assert (rgb[lid] == [175, 72, 100]).all()
    # An empty outline, or one above the sclera, asks for another photo.
    for wrong in (np.zeros((400, 500), bool), np.indices((400, 500))[0] < 60):
        with pytest.raises(ScreeningError):
            roi.segment(rgb, lambda _, wrong=wrong: wrong)


def test_balance_and_icterus():
    im = np.array([[[192, 185, 181], [140, 92, 91]]], np.uint8)
    mask = np.array([[True, False]])
    balanced, ref = balance(im, mask)
    assert np.ptp(balanced[0, 0]) == 0
    assert not ref["possible_icterus"]
    im[0, 0] = [220, 200, 100]
    original = im.copy()
    yellow, ref = balance(im, mask)
    assert ref["possible_icterus"] and np.array_equal(yellow, original)
    limited, _ = balance(im, mask, replace(QUALITY, yellow_b=120, max_gain=1.1))
    assert limited[0, 0, 2] <= 110
    im[0, 0] = [0, 0, 0]
    with pytest.raises(ScreeningError):
        balance(im, mask)


def test_index_and_hsi_hue():
    pixels = np.array(
        [[200, 100, 105], [200, 100, 100], [100, 100, 100], [0, 0, 0]], np.uint8
    )
    np.testing.assert_allclose(erythema_index(pixels), [np.log(2), np.log(2), 0, 0])
    assert high_hue_ratio(pixels) == 0.25
    assert high_hue_ratio(np.array([[255, 0, 0], [0, 0, 255]]), 2 / 3) == 0
    with pytest.raises(ValueError):
        high_hue_ratio(np.empty((0, 3)))
    values = extract(
        pixels.reshape(2, 2, 3), np.array([[True, True], [False, False]]), {}
    )
    assert values["ei_median"] == pytest.approx(np.log(2))
    assert values["red_chroma_p75"] > values["red_chroma_p25"]
    assert values["hhr"] == 0.5 and np.isfinite(list(values.values())).all()


def test_alpha_excludes_background():
    rgba = np.zeros((32, 32, 4), np.uint8)
    rgba[10:25, 10:25] = [180, 90, 105, 255]
    sample = pediatric_roi(rgba)
    assert sample.features["ei_mean"] == pytest.approx(np.log(2))
    assert not sample.sclera.any()
    assert sample.crop().shape == (15, 15, 3)
