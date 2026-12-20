"""Read-only replay. Temporary contact sheets and arrays remain outside public audit output."""

import hashlib
from collections import Counter

import cv2
import numpy as np
import pandas as pd
from PIL import Image
from scipy.spatial.distance import pdist

from backend.app.anemia.embeddings import Encoder
from backend.app.anemia.feature_extraction import extract
from backend.app.anemia.image_quality import ScreeningError, read_image
from backend.app.anemia.preprocessing import pediatric_roi, prepare
from backend.app.anemia.roi_extraction import close_mesh
from backend.app.training.prepare_dataset import load_rgba

from .core import BANDS, DSETS, MAN, TMP, A, binned, csv, obj, read
from .vision_helpers import reference_mask


def tile(rgb, w=224, h=114):
    scale = min(w / rgb.shape[1], h / rgb.shape[0])
    z = cv2.resize(
        rgb,
        None,
        fx=scale,
        fy=scale,
        interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR,
    )
    t = np.full((h, w, 3), 18, np.uint8)
    y = (h - z.shape[0]) // 2
    x = (w - z.shape[1]) // 2
    t[y : y + z.shape[0], x : x + z.shape[1]] = z
    return t


def sheet(rgb, t, p, key):
    ob = rgb.copy()
    if p is not None:
        for region, c in [(p.lid, [255, 140, 0]), (p.sclera, [0, 230, 255])]:
            ob[region] = 0.42 * ob[region] + 0.58 * np.array(c)
    if t is not None:
        contours, _ = cv2.findContours(
            t.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        cv2.drawContours(ob, contours, -1, (80, 255, 60), 4)
    tiles = [tile(rgb), tile(ob)]
    if t is not None:
        tiles.append(tile(p.corrected if p else np.zeros_like(rgb)))
    tiles.append(tile(p.crop() if p else np.where(t[..., None], rgb, 0)))
    bar = np.zeros((114, 53, 3), dtype=np.uint8)
    cv2.putText(
        bar,
        key,
        (2, 58),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
    return np.hstack([bar, *tiles])


def choose(d, frame):
    q = frame[frame.hb_g_dl.notna()].copy()
    rng = np.random.default_rng(981)
    keys = []
    if d == A:
        keys += list(q[q.precision < 0.5].sort_values("precision").index)
        for name, num in [("roi_missing", 3), ("roi_small", 2)]:
            keys += rng.choice(q[q.status == name].index, num, replace=False).tolist()
        q = q[(q.status == "accepted") & (q.precision >= 0.5)]
    for band in BANDS:
        for cohort in q.cohort.unique():
            f = q[(binned(q.hb_g_dl) == band) & (q.cohort == cohort)]
            keys += rng.choice(
                f.index, min(3 if d == A else 2, len(f)), replace=False
            ).tolist()
    return {k: d[0] + str(i + 1).zfill(2) for i, k in enumerate(keys)}


audit = []
review = []
for d, root in DSETS.items():
    m = read(MAN[d]).join(read(root / "quality.csv"))
    m = m[m.dataset_name == obj(root / "preprocessing.json")["dataset"]]
    f = read(root / "features.csv")
    reviewids = choose(d, m)
    views = {}
    enc = Encoder(root / "encoder.pt")
    cache = np.load(root / "embeddings.npy")
    thumbs = []
    byarm = {n: [] for n in ["auto_raw", "auto_wb", "manual_raw", "manual_wb"]}
    stats = []
    jpeg = []
    names = []
    crops = []
    emb = []
    fd = 0
    fingerprints = []
    for i, (idx, r) in enumerate(m.iterrows()):
        p = None
        t = None
        if d == A:
            rgb = read_image(r.image_path)
            t, _ = reference_mask(r.mask_path, rgb)
            assert 0 < t.mean() < 0.5
            with Image.open(r.image_path) as im:
                jpeg.append(
                    (
                        im.format,
                        im.mode,
                        im.getexif().get(274, 1),
                        bool(im.info.get("icc_profile")),
                    )
                )
            thumbs.append(
                cv2.resize(rgb, (32, 32), interpolation=cv2.INTER_AREA).flatten()
            )
            fingerprints.append(hashlib.sha256(rgb.tobytes()).digest())
            try:
                p = prepare(rgb)
            except ScreeningError as e:
                assert r.status == e.code
        else:
            p = pediatric_roi(load_rgba(r.image_path))
            rgb = p.image
        if idx in reviewids:
            code = reviewids[idx]
            views[code] = sheet(rgb, t, p, code)
            review.append(
                dict(
                    code=code,
                    cohort=r.cohort,
                    hb_band=str(binned([r.hb_g_dl])[0]),
                    status=r.status,
                    precision=r.precision,
                    iou=r.iou,
                )
            )
        if p is None:
            continue
        assert r.method == p.method and r.status == (
            "accepted" if np.isfinite(r.hb_g_dl) else "missing_hb"
        )
        assert list(p.features) == list(f.columns[3:])
        fd = max(
            fd,
            np.abs(
                f.loc[idx].values[3:].astype(float)
                - np.array(list(p.features.values()))
            ).max(),
        )
        crops.append(p.crop())
        names.append(idx)
        if len(crops) == 12:
            emb.extend(enc.embed(crops))
            crops = []
        lid = p.lid
        info = dict(
            area=lid.mean(),
            pixels=lid.sum(),
            clipped_raw=(rgb[lid].max(1) == 255).mean(),
            bright_neutral=(rgb[lid].min(1) > 235).mean(),
        )
        if d == A:
            overlap = (lid & t).sum()
            assert np.isclose(r.precision, overlap / lid.sum()) and np.isclose(
                r.iou, overlap / (lid | t).sum()
            )
            ref = rgb[p.sclera]
            med = np.median(ref, axis=0)
            g = (med @ [0.2126, 0.7152, 0.0722]) / med
            info.update(
                recall=overlap / t.sum(),
                sclera_in_manual=(p.sclera & t).sum() / p.sclera.sum(),
                skip=float(p.features["possible_icterus"]),
                cap=float((np.maximum(g, 1 / g) > 1.45).any()),
                max_gain_change=max(abs(np.clip(g, 1 / 1.45, 1.45) - 1)),
                new_clip=(
                    (rgb[lid].max(1) < 255) & (p.corrected[lid].max(1) == 255)
                ).mean(),
                clip_wb=(p.corrected[lid].max(1) == 255).mean(),
                rgb_change=np.abs(p.corrected[lid].astype(float) - rgb[lid]).mean(),
                **p.quality,
            )
            for key, arm in byarm.items():
                arm.append(
                    extract(
                        rgb if key.endswith("raw") else p.corrected,
                        lid if key.startswith("auto") else t,
                        {},
                    )
                )
        stats.append(info)
        if len(names) % 50 == 0:
            print(d, len(names), flush=True)
    if crops:
        emb.extend(enc.embed(crops))
    close_mesh()
    assert names == list(f.index)
    ed = np.abs(np.array(emb) - cache).max()
    audit.append(
        dict(
            dataset=d,
            presented=len(m),
            rows=len(f),
            feature_max_abs_diff=fd,
            embedding_max_abs_diff=ed,
            embedding_columns=cache.shape[1],
            matched_statuses=len(m),
            matched_methods=len(f),
            matched_overlap=len(f) if d == A else 0,
            unique_resized=len(set(fingerprints)) if thumbs else None,
            min_pair_thumbnail_mad=pdist(thumbs, "cityblock").min() / len(thumbs[0])
            if thumbs
            else None,
            jpeg_format_mode_orientation_icc=str(Counter(jpeg)) if jpeg else None,
        )
    )
    print(audit[-1], flush=True)
    for n, arm in byarm.items():
        if arm:
            pd.DataFrame(arm).to_pickle(TMP / (n + ".pkl"))
    pd.DataFrame(stats).to_pickle(TMP / (d + ".pkl"))
    for i in range(0, len(views), 10):
        panel = np.vstack([views[k] for k in sorted(views)[i : i + 10]])
        Image.fromarray(panel).save(TMP / (d + str(i // 10) + ".png"))
    csv("replay", audit)
    csv("review_sample", sorted(review, key=lambda r: r["code"]))
