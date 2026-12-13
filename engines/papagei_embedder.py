"""PaPaGei-S (ICLR 2025, Nokia Bell Labs) Foundation PPG Embedding Extractor.

Pre-trained on 57,000+ hours (~20M PPG segments) from VitalDB, MIMIC-III, and MESA.
Produces 512-d morphology-aware vascular embeddings from 10s (125 Hz -> 1250-sample)
PPG segments, matching the official `example_papagei.ipynb` preprocessing protocol.
"""

from __future__ import annotations

import pathlib
from typing import Any

import numpy as np
import torch
from scipy import signal

from engines.papagei_resnet import ResNet1DMoE

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_WEIGHTS = ROOT / "backend" / "models" / "papagei_s.pt"

PAPAGEI_FS = 125
PAPAGEI_LEN = 1250  # 10 seconds at 125 Hz

_MODEL_SINGLETON: dict[str, Any] = {}


def load_papagei_s(weights_path: str | pathlib.Path | None = None, device: str | None = None) -> tuple[ResNet1DMoE, torch.device]:
    """Load and cache PaPaGei-S (ResNet1DMoE, 512-d embeddings)."""
    path = pathlib.Path(weights_path) if weights_path else DEFAULT_WEIGHTS
    dev = torch.device(device if device else ("cuda" if torch.cuda.is_available() else "cpu"))
    key = f"{path.resolve()}::{dev}"
    if key not in _MODEL_SINGLETON:
        if not path.exists():
            raise FileNotFoundError(f"PaPaGei-S weights not found at {path}")
        model = ResNet1DMoE(
            in_channels=1,
            base_filters=32,
            kernel_size=3,
            stride=2,
            groups=1,
            n_block=18,
            n_classes=512,
            n_experts=3,
        )
        ckpt = torch.load(str(path), map_location="cpu", weights_only=False)
        if isinstance(ckpt, dict) and "state_dict" in ckpt:
            ckpt = ckpt["state_dict"]
        clean_state = {}
        for k, v in ckpt.items():
            nk = k[7:] if k.startswith("module.") else k
            clean_state[nk] = v
        model.load_state_dict(clean_state, strict=False)
        model.to(dev)
        model.eval()
        _MODEL_SINGLETON[key] = (model, dev)
    return _MODEL_SINGLETON[key]


def _preprocess_segment_125hz(seg: np.ndarray, orig_fs: float) -> np.ndarray:
    """Z-score, bandpass (0.5-8 Hz), resample to 125 Hz, and fit to 1250 samples."""
    arr = np.asarray(seg, dtype=np.float64)
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    if len(arr) < 16:
        return np.zeros(PAPAGEI_LEN, dtype=np.float32)

    # Z-score first (as in PaPaGei's official pipeline)
    std = float(np.std(arr))
    if std > 1e-8:
        arr = (arr - float(np.mean(arr))) / std

    # Chebyshev II 4th-order bandpass 0.5-8 Hz (official PaPaGei / Liang 2018 optimal PPG filter)
    high_hz = min(8.0, 0.45 * orig_fs)
    if high_hz > 1.0 and len(arr) > 30:
        sos = signal.cheby2(4, 20, [0.5, high_hz], btype="bandpass", fs=orig_fs, output="sos")
        padlen = min(len(arr) - 1, 3 * (2 * sos.shape[0] + 1))
        if padlen >= 3:
            arr = signal.sosfiltfilt(sos, arr, padlen=padlen)

    # Resample to 125 Hz via Fourier/polyphase clean resampling
    n_target = max(16, int(round(len(arr) * PAPAGEI_FS / orig_fs)))
    if n_target != len(arr):
        arr = signal.resample(arr, n_target)

    # Re-normalize after filtering
    std2 = float(np.std(arr))
    if std2 > 1e-8:
        arr = (arr - float(np.mean(arr))) / std2

    # Center-crop or symmetric zero-pad to 1250 samples (official PPG-BP padding convention)
    if len(arr) > PAPAGEI_LEN:
        start = (len(arr) - PAPAGEI_LEN) // 2
        arr = arr[start : start + PAPAGEI_LEN]
    elif len(arr) < PAPAGEI_LEN:
        pad_tot = PAPAGEI_LEN - len(arr)
        pad_l = pad_tot // 2
        pad_r = pad_tot - pad_l
        arr = np.pad(arr, (pad_l, pad_r), mode="constant", constant_values=0.0)

    return arr.astype(np.float32)


def signal_to_10s_segments(sig: np.ndarray, orig_fs: float) -> np.ndarray:
    """Split a PPG waveform into non-overlapping 10s segments at 125 Hz -> (K, 1250)."""
    arr = np.asarray(sig, dtype=np.float64)
    seg_len_orig = int(round(10.0 * orig_fs))
    if len(arr) < seg_len_orig:
        return _preprocess_segment_125hz(arr, orig_fs)[None, :]

    segs = []
    n_segs = max(1, len(arr) // seg_len_orig)
    for i in range(n_segs):
        s0 = i * seg_len_orig
        segs.append(_preprocess_segment_125hz(arr[s0 : s0 + seg_len_orig], orig_fs))
    return np.stack(segs, axis=0)


def extract_papagei_embedding(
    sig: np.ndarray,
    orig_fs: float = 30.0,
    weights_path: str | pathlib.Path | None = None,
) -> np.ndarray:
    """Extract a single averaged 512-d PaPaGei-S embedding for one PPG recording."""
    model, dev = load_papagei_s(weights_path)
    segs = signal_to_10s_segments(sig, orig_fs=orig_fs)  # (K, 1250)
    x = torch.from_numpy(segs).unsqueeze(1).to(dev)  # (K, 1, 1250)
    with torch.inference_mode():
        emb = model(x)[0].cpu().numpy()  # (K, 512)
    return emb.mean(axis=0).astype(np.float32)


def extract_papagei_batch(
    segments_1250: np.ndarray,
    batch_size: int = 64,
    weights_path: str | pathlib.Path | None = None,
) -> np.ndarray:
    """Batch-extract 512-d embeddings for an array of shape (N, 1250)."""
    model, dev = load_papagei_s(weights_path)
    n = len(segments_1250)
    out = np.zeros((n, 512), dtype=np.float32)
    with torch.inference_mode():
        for i in range(0, n, batch_size):
            batch = torch.from_numpy(segments_1250[i : i + batch_size]).unsqueeze(1).to(dev)
            emb = model(batch)[0].cpu().numpy()
            out[i : i + batch_size] = emb
    return out
