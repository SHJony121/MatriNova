from pathlib import Path

import cv2
import numpy as np

from .preprocessing import Prepared


def _tile(image: np.ndarray, title: str) -> np.ndarray:
    h, w = image.shape[:2]
    scale = min(318 / w, 232 / h)
    resized = cv2.resize(
        image,
        (max(1, round(w * scale)), max(1, round(h * scale))),
        interpolation=cv2.INTER_AREA,
    )
    panel = np.full((266, 320, 3), [20, 29, 44], np.uint8)
    h, w = resized.shape[:2]
    x, y = (320 - w) // 2, 30 + (232 - h) // 2
    panel[y : y + h, x : x + w] = resized
    cv2.putText(
        panel,
        title,
        (10, 21),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (250, 250, 250),
        1,
        cv2.LINE_AA,
    )
    return panel


def render(p: Prepared, directory: Path | None = None) -> bytes:
    def tint(mask, color):
        view = p.image.copy()
        view[mask] = 0.35 * view[mask] + 0.65 * np.array(color)
        return view

    x, y, w, h = cv2.boundingRect((p.sclera | p.lid).astype(np.uint8))
    eye = np.s_[y : y + h, x : x + w]
    before = _tile(p.image[eye], "Before balance")
    label = (
        "Balance skipped (yellow)"
        if p.features["possible_icterus"]
        else "After balance"
    )
    after = _tile(p.corrected[eye], label)
    panels = [
        [_tile(p.image, "Original"), _tile(tint(p.sclera, [0, 245, 200]), "Sclera")],
        [
            _tile(tint(p.lid, [255, 136, 35]), "Lower conjunctiva"),
            _tile(p.crop(), "Model input region"),
        ],
        [before, after],
    ]
    combined = np.vstack([np.hstack(pair) for pair in panels])
    jpeg = cv2.imencode(
        ".jpg",
        cv2.cvtColor(combined, cv2.COLOR_RGB2BGR),
        [cv2.IMWRITE_JPEG_QUALITY, 85],
    )[1].tobytes()
    if directory:
        for name, mask in (("sclera", p.sclera), ("conjunctiva", p.lid)):
            (directory / f"{name}.png").write_bytes(
                cv2.imencode(".png", mask.astype(np.uint8) * 255)[1].tobytes()
            )
        (directory / "overlay.jpg").write_bytes(jpeg)
        (directory / "balance.png").write_bytes(
            cv2.imencode(
                ".png", cv2.cvtColor(np.hstack([before, after]), cv2.COLOR_RGB2BGR)
            )[1].tobytes()
        )
    return jpeg
