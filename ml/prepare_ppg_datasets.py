"""Download and prepare VitalDB (30s finger PPG) & PPG-BP (external validation) datasets.

Outputs (compact, <5 MB total on disk):
- data/ppg_bp/ppg_bp_features.csv & data/ppg_bp/ppg_bp_templates.npz
- data/vitaldb/vitaldb_features.csv & data/vitaldb/vitaldb_waveforms.npz

Usage:
    python ml/prepare_ppg_datasets.py --target-per-class 250 --workers 8
"""

from __future__ import annotations

import argparse
import concurrent.futures
import pathlib
import sys
import time
import urllib.request
import zipfile
import zlib
from typing import Any

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.ppg_signal import (
    ALL_PPG_FEATURE_NAMES,
    BEAT_LEN,
    MORPH_FEATURE_NAMES,
    TARGET_FS,
    extract_ppg_features,
    resample_signal,
)

PPGBP_ZIP_URL = "https://ndownloader.figshare.com/files/9441097"
VITALDB_CASES_URL = "https://api.vitaldb.net/cases"
VITALDB_TRKS_URL = "https://api.vitaldb.net/trks"

WINDOW_SEC = 30
WINDOW_LEN = int(WINDOW_SEC * TARGET_FS)  # 900 samples at 30 Hz


def prepare_ppg_bp(data_dir: pathlib.Path) -> pd.DataFrame:
    """Download (if needed) and extract 30 Hz morphology features for all PPG-BP subjects."""
    out_dir = data_dir / "ppg_bp"
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / "PPG-BP Database.zip"
    xlsx_path = out_dir / "Data File" / "PPG-BP dataset.xlsx"
    subj_dir = out_dir / "Data File" / "0_subject"

    if not xlsx_path.exists():
        if not zip_path.exists():
            print(f"[PPG-BP] Downloading {PPGBP_ZIP_URL} ...")
            req = urllib.request.Request(PPGBP_ZIP_URL, headers={"User-Agent": "MatriNova/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(zip_path, "wb") as f:
                f.write(resp.read())
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(out_dir)

    meta = pd.read_excel(xlsx_path, header=1)
    rows: list[dict[str, Any]] = []
    templates: list[np.ndarray] = []

    for _, r in meta.iterrows():
        sid_raw = r.get("subject_ID")
        if pd.isna(sid_raw):
            continue
        sid = int(sid_raw)
        dm_str = str(r.get("Diabetes", "") or "").strip().lower()
        is_dm = 1 if ("diabet" in dm_str) else 0
        age = float(r.get("Age(year)", np.nan))
        bmi = float(r.get("BMI(kg/m^2)", np.nan))
        sex = str(r.get("Sex(M/F)", "")).strip()
        hr_ref = float(r.get("Heart Rate(b/m)", np.nan))

        seg_results = []
        for seg_idx in (1, 2, 3):
            seg_file = subj_dir / f"{sid}_{seg_idx}.txt"
            if not seg_file.exists():
                continue
            vals = np.fromstring(seg_file.read_text(encoding="utf-8", errors="ignore"), sep="\t")
            if vals.size < 500:
                vals = np.fromstring(
                    seg_file.read_text(encoding="utf-8", errors="ignore").replace("\t", " "),
                    sep=" ",
                )
            if vals.size < 500:
                continue
            # PPG-BP raw recordings are 1000 Hz, 2.1s -> downsample to 30 Hz to match smartphone PPG
            sig_30 = resample_signal(vals, orig_fs=1000.0, target_fs=TARGET_FS)
            res = extract_ppg_features(sig_30, fs=TARGET_FS, allow_short=True)
            if res["valid"]:
                seg_results.append(res)

        if not seg_results:
            continue

        # Sort by SQI and aggregate across top clean segments (up to all 3)
        seg_results.sort(key=lambda x: x["sqi"], reverse=True)
        top_segs = [s for s in seg_results if s["sqi"] >= 45] or seg_results[:1]

        agg: dict[str, Any] = {
            "subject_id": sid,
            "diabetes": is_dm,
            "age": age,
            "sex": sex,
            "bmi": bmi,
            "hr_ref": hr_ref,
            "n_valid_segs": len(top_segs),
            "sqi": int(round(float(np.mean([s["sqi"] for s in top_segs])))),
        }
        for fname in MORPH_FEATURE_NAMES:
            vals_f = [s["features"][fname] for s in top_segs if np.isfinite(s["features"].get(fname, np.nan))]
            agg[fname] = float(np.median(vals_f)) if vals_f else np.nan
        # Use reference HR only if 2.1s window couldn't get a clean IBI
        if not np.isfinite(agg["hr_bpm"]) and np.isfinite(hr_ref):
            agg["hr_bpm"] = hr_ref

        tmpl = np.mean([s["template"] for s in top_segs], axis=0).astype(np.float32)
        t_min, t_max = float(tmpl.min()), float(tmpl.max())
        if t_max - t_min > 1e-6:
            tmpl = (tmpl - t_min) / (t_max - t_min)

        rows.append(agg)
        templates.append(tmpl)

    df = pd.DataFrame(rows)
    csv_out = out_dir / "ppg_bp_features.csv"
    npz_out = out_dir / "ppg_bp_templates.npz"
    df.to_csv(csv_out, index=False)
    np.savez_compressed(
        npz_out,
        subject_id=df["subject_id"].to_numpy(dtype=np.int32),
        y=df["diabetes"].to_numpy(dtype=np.int32),
        age=df["age"].to_numpy(dtype=np.float32),
        bmi=df["bmi"].to_numpy(dtype=np.float32),
        X_beat=np.asarray(templates, dtype=np.float32),
    )
    print(
        f"[PPG-BP] Saved {len(df)} subjects ({int(df['diabetes'].sum())} DM, "
        f"{int((df['diabetes'] == 0).sum())} non-DM) -> {csv_out}"
    )
    return df


def _stream_vitaldb_pleth_30hz(tid: str, max_gz_bytes: int = 550_000) -> np.ndarray | None:
    """Stream the first ~550 KB gzip (~20 min of 500 Hz PLETH) and downsample to 30 Hz."""
    url = f"https://api.vitaldb.net/{tid}"
    req = urllib.request.Request(url, headers={"User-Agent": "MatriNova/1.0"})
    decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
    chunks: list[bytes] = []
    raw_bytes = 0
    with urllib.request.urlopen(req, timeout=25) as resp:
        while raw_bytes < max_gz_bytes:
            buf = resp.read(65536)
            if not buf:
                break
            raw_bytes += len(buf)
            chunks.append(decomp.decompress(buf))
    text = b"".join(chunks).decode("utf-8", errors="ignore")
    lines = text.splitlines()
    if len(lines) < 30_000:
        return None
    # Drop header and possibly truncated last line
    lines = lines[1:-1]

    # Infer sampling rate from first two timestamps (normally 0 and 0.002 -> 500 Hz)
    orig_fs = 500.0
    try:
        t0 = float(lines[0].split(",", 1)[0])
        t1 = float(lines[1].split(",", 1)[0])
        dt = t1 - t0
        if 1e-4 <= dt <= 0.1:
            orig_fs = round(1.0 / dt)
    except Exception:
        orig_fs = 500.0

    # Fast parsing of 2nd CSV column (value after comma)
    vals = np.full(len(lines), np.nan, dtype=np.float64)
    for i, ln in enumerate(lines):
        comma = ln.find(",")
        if comma >= 0:
            v_str = ln[comma + 1 :]
            if v_str:
                try:
                    vals[i] = float(v_str)
                except ValueError:
                    pass

    # Anti-aliased downsample to 30 Hz via clean block/linear resampling on finite spans
    # Find longest contiguous valid region or interpolate small gaps, then resample to 30 Hz
    finite = np.isfinite(vals)
    if int(finite.sum()) < int(60 * orig_fs):
        return None
    # Subsample cleanly to 30 Hz using linear interpolation over finite samples
    # First mask out large NaN stretches (>1s) so we never interpolate across missing sensor periods
    step = max(1, int(round(orig_fs / TARGET_FS)))
    # Simple moving average anti-alias filter before decimation when orig_fs >> 30 Hz
    if step >= 4:
        # Reshape into blocks of `step` and take nanmean (ignores brief missing samples, keeps NaN blocks as NaN)
        n_blocks = len(vals) // step
        blocks = vals[: n_blocks * step].reshape(n_blocks, step)
        with np.errstate(all="ignore"):
            ds = np.nanmean(blocks, axis=1)
        eff_fs = orig_fs / step
        if abs(eff_fs - TARGET_FS) > 0.25:
            # Resample only finite mask carefully
            valid_mask = np.isfinite(ds)
            idx = np.arange(len(ds))
            ds_filled = np.interp(idx, idx[valid_mask], ds[valid_mask])
            ds_30 = resample_signal(ds_filled, orig_fs=eff_fs, target_fs=TARGET_FS)
            mask_30 = resample_signal(valid_mask.astype(np.float64), orig_fs=eff_fs, target_fs=TARGET_FS)
            ds_30[mask_30 < 0.8] = np.nan
            return ds_30
        return ds
    return resample_signal(vals, orig_fs=orig_fs, target_fs=TARGET_FS)


def _fetch_one_vitaldb_case(row: dict[str, Any], min_sqi: int = 65) -> dict[str, Any] | None:
    """Stream 30 Hz SNUADC/PLETH for one VitalDB case and extract best clean 30s window."""
    cid = int(row["caseid"])
    tid = str(row["tid"])
    try:
        sig = _stream_vitaldb_pleth_30hz(tid)
    except Exception:
        return None

    if sig is None or len(sig) < WINDOW_LEN + int(30 * TARGET_FS):
        return None

    # Locate finite span
    finite_idx = np.where(np.isfinite(sig))[0]
    if len(finite_idx) < WINDOW_LEN * 2:
        return None
    start_valid = int(finite_idx[0]) + int(60 * TARGET_FS)  # skip first 1 min sensor setup
    end_valid = int(finite_idx[-1]) - WINDOW_LEN
    if end_valid <= start_valid + WINDOW_LEN:
        start_valid = int(finite_idx[0])
        end_valid = int(finite_idx[-1]) - WINDOW_LEN
    if end_valid <= start_valid:
        return None

    # Scan up to 10 evenly spaced 30s windows across streamed span
    fracs = [0.05, 0.14, 0.24, 0.34, 0.44, 0.54, 0.64, 0.74, 0.84, 0.94]
    best_res: dict[str, Any] | None = None
    best_wave: np.ndarray | None = None
    best_sqi = -1

    span = end_valid - start_valid
    for frac in fracs:
        s0 = start_valid + int(frac * span)
        win = sig[s0 : s0 + WINDOW_LEN]
        if len(win) != WINDOW_LEN:
            continue
        if float(np.mean(~np.isfinite(win))) > 0.05:
            continue
        fin_win = win[np.isfinite(win)]
        if len(fin_win) < WINDOW_LEN * 0.95 or float(np.std(fin_win)) < 1e-4:
            continue

        res = extract_ppg_features(win, fs=TARGET_FS, allow_short=False)
        if not res["valid"]:
            continue
        hrv_ok = np.isfinite(res["features"].get("rmssd_ms", np.nan))
        if not hrv_ok:
            continue
        if res["sqi"] > best_sqi:
            best_sqi = res["sqi"]
            best_res = res
            filt = res["filtered"]
            f_std = float(np.std(filt))
            best_wave = ((filt - float(np.mean(filt))) / max(f_std, 1e-6)).astype(np.float32)
            if best_sqi >= 92:
                break

    if best_res is None or best_wave is None or best_sqi < min_sqi:
        return None

    rec: dict[str, Any] = {
        "caseid": cid,
        "preop_dm": int(row["preop_dm"]),
        "age": float(row["age"]),
        "sex": str(row["sex"]),
        "bmi": float(row["bmi"]),
        "preop_htn": int(row["preop_htn"]) if pd.notna(row["preop_htn"]) else 0,
        "sqi": int(best_res["sqi"]),
        "mean_beat_corr": float(best_res["mean_beat_corr"]),
        "cardiac_snr": float(best_res["cardiac_snr"]),
        "n_beats": int(best_res["n_beats"]),
    }
    for fname in ALL_PPG_FEATURE_NAMES:
        rec[fname] = float(best_res["features"].get(fname, np.nan))

    return {
        "record": rec,
        "template": np.asarray(best_res["template"], dtype=np.float32),
        "wave": best_wave,
    }


def prepare_vitaldb(
    data_dir: pathlib.Path,
    target_per_class: int = 250,
    workers: int = 8,
    min_sqi: int = 65,
    seed: int = 42,
    target_dm: int | None = None,
    target_ctrl: int | None = None,
    resume: bool = False,
) -> pd.DataFrame:
    """Pull VitalDB 30s finger PPG cohort and save features + compact waveforms.

    target_dm / target_ctrl override target_per_class for unbalanced cohorts.
    resume=True keeps already-saved patients and only downloads new caseids.
    """
    out_dir = data_dir / "vitaldb"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_out = out_dir / "vitaldb_features.csv"
    npz_out = out_dir / "vitaldb_waveforms.npz"
    tgt_dm = int(target_dm) if target_dm is not None else int(target_per_class)
    tgt_ctrl = int(target_ctrl) if target_ctrl is not None else int(target_per_class)

    records: list[dict[str, Any]] = []
    templates: list[np.ndarray] = []
    waves: list[np.ndarray] = []
    done_ids: set[int] = set()
    if resume and csv_out.exists() and npz_out.exists():
        old_df = pd.read_csv(csv_out)
        old_npz = np.load(npz_out)
        records = old_df.to_dict("records")
        templates = [row.astype(np.float32) for row in old_npz["X_beat"]]
        waves = [row.astype(np.float32) for row in old_npz["X_wave"]]
        done_ids = set(int(c) for c in old_df["caseid"])
        print(f"[VitalDB] Resuming with {len(records)} already-saved patients", flush=True)

    print("[VitalDB] Fetching clinical metadata and track index ...", flush=True)
    cases = pd.read_csv(VITALDB_CASES_URL, compression="gzip")
    trks = pd.read_csv(VITALDB_TRKS_URL, compression="gzip")
    pleth_trks = trks.loc[trks["tname"] == "SNUADC/PLETH", ["caseid", "tid"]].drop_duplicates("caseid")

    valid = cases.merge(pleth_trks, on="caseid", how="inner")
    valid["age"] = pd.to_numeric(valid["age"], errors="coerce")
    valid["bmi"] = pd.to_numeric(valid["bmi"], errors="coerce")
    valid["preop_dm"] = pd.to_numeric(valid["preop_dm"], errors="coerce")
    valid = valid.dropna(subset=["age", "bmi", "preop_dm", "tid"])
    valid = valid[(valid["age"] >= 18) & (valid["age"] <= 95) & (valid["bmi"] >= 14) & (valid["bmi"] <= 55)]
    valid["preop_dm"] = valid["preop_dm"].astype(int)

    dm_pool = valid[valid["preop_dm"] == 1].sample(frac=1.0, random_state=seed)
    ctrl_pool = valid[valid["preop_dm"] == 0].sample(frac=1.0, random_state=seed)
    print(
        f"[VitalDB] Eligible pool with SNUADC/PLETH + age/bmi: "
        f"{len(dm_pool)} DM, {len(ctrl_pool)} non-DM",
        flush=True,
    )

    n_dm = sum(1 for r in records if int(r["preop_dm"]) == 1)
    n_ctrl = sum(1 for r in records if int(r["preop_dm"]) == 0)

    # Skip already-saved caseids; pull extra candidates (~1.45x) to cover noisy/short recordings
    dm_pool = dm_pool[~dm_pool["caseid"].isin(done_ids)]
    ctrl_pool = ctrl_pool[~ctrl_pool["caseid"].isin(done_ids)]
    need_dm = max(0, tgt_dm - n_dm)
    need_ctrl = max(0, tgt_ctrl - n_ctrl)
    dm_cands = dm_pool.head(min(len(dm_pool), int(round(need_dm * 1.45)) + 10)).to_dict("records") if need_dm else []
    ctrl_cands = ctrl_pool.head(min(len(ctrl_pool), int(round(need_ctrl * 1.45)) + 10)).to_dict("records") if need_ctrl else []
    print(
        f"[VitalDB] Need {need_dm} more DM (candidates {len(dm_cands)}) and "
        f"{need_ctrl} more non-DM (candidates {len(ctrl_cands)})",
        flush=True,
    )

    # Interleave proportionally so both classes progress together
    candidates: list[dict[str, Any]] = []
    i_d = i_c = 0
    while i_d < len(dm_cands) or i_c < len(ctrl_cands):
        if i_d < len(dm_cands):
            candidates.append(dm_cands[i_d])
            i_d += 1
        for _ in range(2):
            if i_c < len(ctrl_cands):
                candidates.append(ctrl_cands[i_c])
                i_c += 1

    t0 = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        idx = 0
        in_flight: dict[concurrent.futures.Future, dict[str, Any]] = {}

        def submit_next() -> bool:
            nonlocal idx
            while idx < len(candidates):
                cand = candidates[idx]
                idx += 1
                cls = int(cand["preop_dm"])
                if cls == 1 and n_dm >= tgt_dm:
                    continue
                if cls == 0 and n_ctrl >= tgt_ctrl:
                    continue
                fut = ex.submit(_fetch_one_vitaldb_case, cand, min_sqi)
                in_flight[fut] = cand
                return True
            return False

        # Prime pool
        for _ in range(workers * 2):
            if not submit_next():
                break

        while in_flight:
            done, _ = concurrent.futures.wait(
                in_flight.keys(), return_when=concurrent.futures.FIRST_COMPLETED
            )
            for fut in done:
                cand = in_flight.pop(fut)
                res = None
                try:
                    res = fut.result()
                except Exception:
                    res = None
                if res is not None:
                    cls = res["record"]["preop_dm"]
                    if (cls == 1 and n_dm < tgt_dm) or (cls == 0 and n_ctrl < tgt_ctrl):
                        records.append(res["record"])
                        templates.append(res["template"])
                        waves.append(res["wave"])
                        if cls == 1:
                            n_dm += 1
                        else:
                            n_ctrl += 1
                        tot = n_dm + n_ctrl
                        if tot % 50 == 0 or (n_dm >= tgt_dm and n_ctrl >= tgt_ctrl):
                            print(
                                f"[VitalDB] Collected {tot}/{tgt_dm + tgt_ctrl} "
                                f"(DM={n_dm}, non-DM={n_ctrl}) in {time.time() - t0:.1f}s",
                                flush=True,
                            )
                if n_dm >= tgt_dm and n_ctrl >= tgt_ctrl:
                    # Cancel any unstarted futures
                    for rem in list(in_flight.keys()):
                        rem.cancel()
                    in_flight.clear()
                    break
                submit_next()

    df = pd.DataFrame(records)
    df.to_csv(csv_out, index=False)
    np.savez_compressed(
        npz_out,
        caseid=df["caseid"].to_numpy(dtype=np.int32),
        y=df["preop_dm"].to_numpy(dtype=np.int32),
        age=df["age"].to_numpy(dtype=np.float32),
        bmi=df["bmi"].to_numpy(dtype=np.float32),
        X_beat=np.asarray(templates, dtype=np.float32),
        X_wave=np.asarray(waves, dtype=np.float32),
    )
    print(
        f"[VitalDB] DONE! Saved {len(df)} unique patients "
        f"(DM={n_dm}, non-DM={n_ctrl}) in {time.time() - t0:.1f}s -> {csv_out} "
        f"(npz={npz_out.stat().st_size / 1e6:.2f} MB)"
    )
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare VitalDB & PPG-BP datasets for MatriNova Engine 2")
    parser.add_argument("--data-dir", default=str(ROOT / "data"))
    parser.add_argument("--target-per-class", type=int, default=250)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--min-sqi", type=int, default=65)
    parser.add_argument("--skip-ppgbp", action="store_true")
    parser.add_argument("--skip-vitaldb", action="store_true")
    parser.add_argument("--target-dm", type=int, default=None)
    parser.add_argument("--target-ctrl", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data_dir)
    if not args.skip_ppgbp:
        prepare_ppg_bp(data_dir)
    if not args.skip_vitaldb:
        prepare_vitaldb(
            data_dir,
            target_per_class=args.target_per_class,
            workers=args.workers,
            min_sqi=args.min_sqi,
            target_dm=args.target_dm,
            target_ctrl=args.target_ctrl,
            resume=args.resume,
        )


if __name__ == "__main__":
    main()
