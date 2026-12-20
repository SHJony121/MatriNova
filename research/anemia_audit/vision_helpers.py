import cv2
import numpy as np

from backend.app.training.prepare_dataset import read_mask


def reference_mask(path, rgb):
    m = read_mask(path)
    if m.dtype == np.uint16:
        m = m // 257
    t = m[:, :, :3].min(2) < 245
    if m.shape[2] == 4:
        t &= m[:, :, 3] > 127
    return cv2.resize(
        t.astype("uint8"), rgb.shape[1::-1], interpolation=cv2.INTER_NEAREST
    ) > 0, t.shape
