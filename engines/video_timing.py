"""True frame rate of a capture, measured from frame timestamps.

Browser MediaRecorder WebM files often report a nominal 1000 fps. Guessing a rate
instead scales heart and breathing rates by the same error, so never guess.
"""

from __future__ import annotations

import cv2


def measured_fps(video_path: str, low: float, high: float) -> float:
    """Return the capture's fps, or raise ValueError if it cannot be established."""
    cap = cv2.VideoCapture(str(video_path))
    try:
        nominal = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        first = last = 0.0
        n = 0
        while cap.grab():
            last = float(cap.get(cv2.CAP_PROP_POS_MSEC))
            if n == 0:
                first = last
            n += 1
    finally:
        cap.release()

    span_ms = last - first
    if n >= 2 and span_ms > 0:
        fps = 1000.0 * (n - 1) / span_ms
        # Keep the exact container rate when the timestamps confirm it.
        if abs(fps - nominal) <= 0.01 * fps:
            fps = nominal
    else:
        fps = nominal
    if not low <= fps <= high:
        raise ValueError(f"Unusable video frame rate ({fps:.1f} fps).")
    return fps
