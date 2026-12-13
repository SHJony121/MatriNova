"""Re-extract VitalDB features + beat templates uniformly from saved 30s waveforms.

Guarantees every patient (old and newly downloaded) is processed by the exact same
`extract_ppg_features` code path, so no batch effect sneaks into the comparison.
No network needed.
"""

from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.ppg_signal import ALL_PPG_FEATURE_NAMES, TARGET_FS, extract_ppg_features


def main() -> None:
    csv_path = ROOT / "data" / "vitaldb" / "vitaldb_features.csv"
    npz_path = ROOT / "data" / "vitaldb" / "vitaldb_waveforms.npz"
    vdf = pd.read_csv(csv_path)
    vnpz = np.load(npz_path)
    X_wave = vnpz["X_wave"]
    assert len(vdf) == len(X_wave), "CSV / NPZ length mismatch"
    assert vdf["caseid"].is_unique, "Duplicate caseids found!"

    new_beats = np.array(vnpz["X_beat"], dtype=np.float32, copy=True)
    keep = np.ones(len(vdf), dtype=bool)
    for i in range(len(vdf)):
        res = extract_ppg_features(X_wave[i], fs=TARGET_FS, allow_short=False)
        if not res["valid"] or not np.isfinite(res["features"].get("rmssd_ms", np.nan)):
            keep[i] = False
            continue
        new_beats[i] = res["template"].astype(np.float32)
        vdf.loc[i, "sqi"] = res["sqi"]
        for k in ALL_PPG_FEATURE_NAMES:
            vdf.loc[i, k] = res["features"][k]

    vdf = vdf[keep].reset_index(drop=True)
    vdf.to_csv(csv_path, index=False)
    np.savez_compressed(
        npz_path,
        caseid=vnpz["caseid"][keep],
        y=vnpz["y"][keep],
        age=vnpz["age"][keep],
        bmi=vnpz["bmi"][keep],
        X_beat=new_beats[keep],
        X_wave=X_wave[keep],
    )
    y = vdf["preop_dm"].to_numpy()
    print(
        f"[VitalDB] Uniformly re-extracted {len(vdf)} patients "
        f"(DM={int(y.sum())}, non-DM={int((y == 0).sum())}, dropped={int((~keep).sum())}) "
        f"| npz={npz_path.stat().st_size / 1e6:.2f} MB"
    )


if __name__ == "__main__":
    main()
