"""Extract 512-d PaPaGei-S (ICLR 2025) foundation embeddings for VitalDB & PPG-BP.

Also enriches:
- data/vitaldb/vitaldb_features.csv with `subjectid` (for leak-free StratifiedGroupKFold)
  and `preop_gluc` (preoperative lab glucose)
- data/ppg_bp/ppg_bp_features.csv with `preop_htn` (matching VitalDB hypertension flag)

Saves:
- data/vitaldb/vitaldb_papagei_s.npy  -> shape (1875, 512)
- data/ppg_bp/ppg_bp_papagei_s.npy    -> shape (219, 512)
"""

from __future__ import annotations

import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.papagei_embedder import (
    _preprocess_segment_125hz,
    extract_papagei_batch,
    load_papagei_s,
    signal_to_10s_segments,
)
from engines.ppg_signal import TARGET_FS


def main() -> None:
    t0 = time.time()
    model, dev = load_papagei_s()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"[PaPaGei-S] Loaded ResNet1DMoE ({n_params/1e6:.2f}M params) on {dev}", flush=True)

    # 1. Enrich VitalDB metadata with subjectid & preop_gluc
    v_csv = ROOT / "data" / "vitaldb" / "vitaldb_features.csv"
    v_npz = ROOT / "data" / "vitaldb" / "vitaldb_waveforms.npz"
    vdf = pd.read_csv(v_csv)
    if "subjectid" not in vdf.columns or "preop_gluc" not in vdf.columns:
        cases = pd.read_csv("https://api.vitaldb.net/cases", compression="gzip")
        cols_add = [c for c in ("subjectid", "preop_gluc") if c not in vdf.columns]
        vdf = vdf.merge(cases[["caseid"] + cols_add], on="caseid", how="left")
        vdf.to_csv(v_csv, index=False)
        print(f"[VitalDB] Enriched CSV with {cols_add} (unique subjectids={vdf['subjectid'].nunique()})", flush=True)

    # Extract 3 x 10s PaPaGei-S embeddings per VitalDB patient from saved 30s waveforms
    X_wave = np.load(v_npz)["X_wave"]
    assert len(X_wave) == len(vdf)
    all_segs = []
    counts = []
    for i in range(len(X_wave)):
        segs = signal_to_10s_segments(X_wave[i], orig_fs=TARGET_FS)  # (3, 1250)
        all_segs.append(segs)
        counts.append(len(segs))
    flat_segs = np.concatenate(all_segs, axis=0)  # (5625, 1250)
    print(f"[VitalDB] Extracting PaPaGei-S embeddings for {len(vdf)} patients ({len(flat_segs)} x 10s segments) ...", flush=True)
    flat_emb = extract_papagei_batch(flat_segs, batch_size=64)

    v_emb = np.zeros((len(vdf), 512), dtype=np.float32)
    idx = 0
    for i, c in enumerate(counts):
        v_emb[i] = flat_emb[idx : idx + c].mean(axis=0)
        idx += c
    v_out = ROOT / "data" / "vitaldb" / "vitaldb_papagei_s.npy"
    np.save(v_out, v_emb)
    print(f"[VitalDB] Saved {v_out} shape={v_emb.shape} in {time.time() - t0:.1f}s", flush=True)

    # 2. Enrich PPG-BP metadata with Hypertension + extract official PaPaGei-S embeddings on raw 1000 Hz segments
    p_csv = ROOT / "data" / "ppg_bp" / "ppg_bp_features.csv"
    pdf = pd.read_csv(p_csv)
    xlsx = pd.read_excel(ROOT / "data" / "ppg_bp" / "Data File" / "PPG-BP dataset.xlsx", header=1)
    if "preop_htn" not in pdf.columns:
        htn_map = {}
        for _, r in xlsx.iterrows():
            if pd.notna(r.get("subject_ID")):
                h_str = str(r.get("Hypertension", "") or "").lower()
                # Prehypertension / Stage 1 / Stage 2 -> elevated/hypertension flag
                htn_map[int(r["subject_ID"])] = 1 if ("stage" in h_str or "hypertension" in h_str) else 0
        pdf["preop_htn"] = pdf["subject_id"].map(htn_map).fillna(0).astype(int)
        pdf.to_csv(p_csv, index=False)
        print(f"[PPG-BP] Enriched CSV with preop_htn (pos={int(pdf['preop_htn'].sum())}/{len(pdf)})", flush=True)

    subj_dir = ROOT / "data" / "ppg_bp" / "Data File" / "0_subject"
    p_segs_all = []
    p_counts = []
    for sid in pdf["subject_id"].astype(int):
        segs_s = []
        for k in (1, 2, 3):
            f = subj_dir / f"{sid}_{k}.txt"
            if not f.exists():
                continue
            txt = f.read_text(encoding="utf-8", errors="ignore").replace("\t", " ")
            vals = np.fromstring(txt, sep=" ")
            if vals.size >= 500:
                # Official PaPaGei PPG-BP protocol: 1000 Hz -> 125 Hz, symmetric zero-pad to 1250
                segs_s.append(_preprocess_segment_125hz(vals, orig_fs=1000.0))
        if not segs_s:
            segs_s.append(np.zeros(1250, dtype=np.float32))
        p_segs_all.append(np.stack(segs_s, axis=0))
        p_counts.append(len(segs_s))

    p_flat = np.concatenate(p_segs_all, axis=0)
    print(f"[PPG-BP] Extracting PaPaGei-S embeddings for {len(pdf)} subjects ({len(p_flat)} segments) ...", flush=True)
    p_flat_emb = extract_papagei_batch(p_flat, batch_size=64)
    p_emb = np.zeros((len(pdf), 512), dtype=np.float32)
    idx = 0
    for i, c in enumerate(p_counts):
        p_emb[i] = p_flat_emb[idx : idx + c].mean(axis=0)
        idx += c
    p_out = ROOT / "data" / "ppg_bp" / "ppg_bp_papagei_s.npy"
    np.save(p_out, p_emb)
    print(f"[PPG-BP] Saved {p_out} shape={p_emb.shape} | Total elapsed: {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
