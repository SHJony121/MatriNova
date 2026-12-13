"""Extract up to 4 clean non-overlapping 30s windows per VitalDB patient (training-only data boost).

Prioritizes earliest pre-anesthesia/early-case minutes first (`+15s` after finite start),
keeps strictly separate `vitaldb_multi_*` output files, and falls back to the verified
single-window record for any case that yields 0 fresh windows so all 1,875 cases stay 1:1.
"""

from __future__ import annotations

import concurrent.futures
import pathlib
import sys
import time
from typing import Any

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.ppg_signal import ALL_PPG_FEATURE_NAMES, TARGET_FS, extract_ppg_features
from ml.prepare_ppg_datasets import VITALDB_TRKS_URL, WINDOW_LEN, _stream_vitaldb_pleth_30hz

CANDIDATE_FRACS = [0.02, 0.06, 0.11, 0.16, 0.22, 0.28, 0.35, 0.43, 0.51, 0.59, 0.67, 0.75, 0.83, 0.91]


def _extract_case_windows(
    row: dict[str, Any],
    fallback_rec: dict[str, Any],
    fallback_wave: np.ndarray,
    max_windows: int = 4,
) -> tuple[list[dict[str, Any]], list[np.ndarray], bool]:
    """Stream VitalDB case and return up to `max_windows` non-overlapping 30s windows."""
    tid = str(row["tid"])
    sig: np.ndarray | None = None
    try:
        sig = _stream_vitaldb_pleth_30hz(tid, max_gz_bytes=650_000)
    except Exception:
        sig = None

    tier70: list[tuple[int, dict[str, Any], np.ndarray]] = []
    tier65: list[tuple[int, dict[str, Any], np.ndarray]] = []

    if sig is not None and len(sig) >= WINDOW_LEN + int(15 * TARGET_FS):
        finite_idx = np.where(np.isfinite(sig))[0]
        if len(finite_idx) >= WINDOW_LEN:
            start_valid = int(finite_idx[0]) + int(15 * TARGET_FS)
            end_valid = int(finite_idx[-1]) - WINDOW_LEN
            if end_valid <= start_valid:
                start_valid = int(finite_idx[0])
                end_valid = int(finite_idx[-1]) - WINDOW_LEN

            if end_valid >= start_valid:
                span = end_valid - start_valid
                taken_starts: list[int] = []
                for frac in CANDIDATE_FRACS:
                    s0 = start_valid + int(frac * span)
                    if any(abs(s0 - ts) < WINDOW_LEN for ts in taken_starts):
                        continue
                    win = sig[s0 : s0 + WINDOW_LEN]
                    if len(win) != WINDOW_LEN:
                        continue
                    if float(np.mean(~np.isfinite(win))) > 0.05:
                        continue
                    fin_win = win[np.isfinite(win)]
                    if len(fin_win) < WINDOW_LEN * 0.95 or float(np.std(fin_win)) < 1e-4:
                        continue

                    res = extract_ppg_features(win, fs=TARGET_FS, allow_short=False)
                    if not res["valid"] or not np.isfinite(res["features"].get("rmssd_ms", np.nan)):
                        continue

                    sqi = int(res["sqi"])
                    if sqi < 65:
                        continue

                    filt = res["filtered"]
                    wave = ((filt - float(np.mean(filt))) / max(float(np.std(filt)), 1e-6)).astype(np.float32)
                    rec: dict[str, Any] = {
                        "caseid": int(row["caseid"]),
                        "subjectid": int(row["subjectid"]),
                        "preop_dm": int(row["preop_dm"]),
                        "age": float(row["age"]),
                        "sex": str(row["sex"]),
                        "bmi": float(row["bmi"]),
                        "preop_htn": int(row["preop_htn"]) if pd.notna(row["preop_htn"]) else 0,
                        "preop_gluc": float(row["preop_gluc"]) if pd.notna(row["preop_gluc"]) else np.nan,
                        "sqi": sqi,
                        "mean_beat_corr": float(res["mean_beat_corr"]),
                        "cardiac_snr": float(res["cardiac_snr"]),
                        "n_beats": int(res["n_beats"]),
                    }
                    for fname in ALL_PPG_FEATURE_NAMES:
                        rec[fname] = float(res["features"].get(fname, np.nan))

                    taken_starts.append(s0)
                    if sqi >= 70:
                        tier70.append((s0, rec, wave))
                        if len(tier70) >= max_windows:
                            break
                    else:
                        tier65.append((s0, rec, wave))

    chosen = tier70[:max_windows]
    if len(chosen) < max_windows and tier65:
        chosen = chosen + tier65[: max_windows - len(chosen)]

    if not chosen:
        fb = dict(fallback_rec)
        fb["win_idx"] = 0
        return [fb], [fallback_wave.astype(np.float32)], True

    # Sort earliest-first so win_idx == 0 is always the earliest pre-anesthesia clean window
    chosen.sort(key=lambda x: x[0])
    recs_out: list[dict[str, Any]] = []
    waves_out: list[np.ndarray] = []
    for w_i, (_, rec, wave) in enumerate(chosen):
        rec["win_idx"] = w_i
        recs_out.append(rec)
        waves_out.append(wave)
    return recs_out, waves_out, False


def main() -> None:
    t0 = time.time()
    v_dir = ROOT / "data" / "vitaldb"
    vdf = pd.read_csv(v_dir / "vitaldb_features.csv")
    vnpz = np.load(v_dir / "vitaldb_waveforms.npz")
    X_wave_fb = vnpz["X_wave"]
    assert len(vdf) == len(X_wave_fb) == 1875

    print("[MultiWin] Fetching track IDs from VitalDB ...", flush=True)
    trks = pd.read_csv(VITALDB_TRKS_URL, compression="gzip")
    pleth = trks.loc[trks["tname"] == "SNUADC/PLETH", ["caseid", "tid"]].drop_duplicates("caseid")
    merged = vdf[["caseid", "subjectid", "preop_dm", "age", "sex", "bmi", "preop_htn", "preop_gluc"]].merge(
        pleth, on="caseid", how="left"
    )
    rows_meta = merged.to_dict("records")
    fb_recs = vdf[
        [
            "caseid", "subjectid", "preop_dm", "age", "sex", "bmi", "preop_htn", "preop_gluc",
            "sqi", "mean_beat_corr", "cardiac_snr", "n_beats",
        ] + ALL_PPG_FEATURE_NAMES
    ].to_dict("records")

    print(f"[MultiWin] Streaming 1,875 cases (up to 4 clean 30s windows each, workers=10) ...", flush=True)
    results_per_case: list[tuple[list[dict[str, Any]], list[np.ndarray], bool] | None] = [None] * len(rows_meta)

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        fut_to_i = {
            ex.submit(_extract_case_windows, rows_meta[i], fb_recs[i], X_wave_fb[i], 4): i
            for i in range(len(rows_meta))
        }
        done_cnt = 0
        fb_cnt = 0
        win_cnt = 0
        for fut in concurrent.futures.as_completed(fut_to_i):
            i = fut_to_i[fut]
            try:
                recs, waves, used_fb = fut.result()
            except Exception:
                fb = dict(fb_recs[i])
                fb["win_idx"] = 0
                recs, waves, used_fb = [fb], [X_wave_fb[i].astype(np.float32)], True
            results_per_case[i] = (recs, waves, used_fb)
            done_cnt += 1
            win_cnt += len(recs)
            if used_fb:
                fb_cnt += 1
            if done_cnt % 200 == 0 or done_cnt == len(rows_meta):
                print(
                    f"[MultiWin] {done_cnt}/1875 cases | windows={win_cnt} | fallbacks={fb_cnt} | {time.time() - t0:.1f}s",
                    flush=True,
                )

    all_recs: list[dict[str, Any]] = []
    all_waves: list[np.ndarray] = []
    for item in results_per_case:
        assert item is not None
        recs, waves, _ = item
        all_recs.extend(recs)
        all_waves.extend(waves)

    mdf = pd.DataFrame(all_recs)
    csv_out = v_dir / "vitaldb_multi_features.csv"
    npz_out = v_dir / "vitaldb_multi_waveforms.npz"
    mdf.to_csv(csv_out, index=False)
    np.savez_compressed(
        npz_out,
        caseid=mdf["caseid"].to_numpy(dtype=np.int32),
        win_idx=mdf["win_idx"].to_numpy(dtype=np.int32),
        X_wave=np.asarray(all_waves, dtype=np.float32),
    )
    print(
        f"[MultiWin] DONE in {time.time() - t0:.1f}s -> {len(mdf)} windows across {mdf['caseid'].nunique()} cases "
        f"(avg {len(mdf)/1875:.2f} win/case) | npz={npz_out.stat().st_size / 1e6:.2f} MB",
        flush=True,
    )


if __name__ == "__main__":
    main()
