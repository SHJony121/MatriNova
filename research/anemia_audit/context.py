"""Check hue and EI numerically. Decompose pooled AUC by case/control origin without training."""

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from backend.app.anemia.feature_extraction import erythema_index, high_hue_ratio
from backend.app.anemia.white_balance import lab

from .core import DSETS, MAN, OUT, PRIMARY, TMP, A, csv, read

px = np.random.default_rng(12).integers(0, 256, (100000, 3), dtype=np.uint8)
px = np.vstack(
    [px, [[0, 0, 0], [255, 255, 255], [255, 0, 0], [0, 255, 0], [0, 0, 255]]]
).astype(np.uint8)
r, g, b = px.astype(float).T
den = np.sqrt((r - g) ** 2 + (r - b) * (g - b))
angle = np.arccos(
    np.clip(
        np.divide((2 * r - g - b) * 0.5, den, where=den > 0, out=np.ones_like(r)), -1, 1
    )
)
ref = np.where(b > g, 1 - angle / (2 * np.pi), angle / (2 * np.pi))


def reference_lab(x):
    v = x / 255.0
    v = np.where(v > 0.04045, ((v + 0.055) / 1.055) ** 2.4, v / 12.92)
    xyz = (
        v
        @ np.array(
            [
                [0.4124564, 0.3575761, 0.1804375],
                [0.2126729, 0.7151522, 0.0721750],
                [0.0193339, 0.1191920, 0.9503041],
            ]
        ).T
    ) / [0.95047, 1, 1.08883]
    d = 6 / 29
    a, fy, b = np.where(xyz > d**3, np.cbrt(xyz), xyz / (3 * d * d) + 4 / 29).T
    return np.array([116 * fy - 16, 500 * (a - fy), 200 * (fy - b)]).T


err = np.abs(reference_lab(px) - lab(px))
csv(
    "formula_check",
    [
        dict(
            n=len(px),
            hsi_acos_ratio=np.mean(ref > 0.95),
            pipeline_hhr=high_hue_ratio(px),
            ei_log_ratio_max_abs_error=abs(
                erythema_index(px) - np.log(np.maximum(r, 1) / np.maximum(g, 1))
            ).max(),
            lab_median_abs=np.median(err),
            lab_p99_abs=np.quantile(err, 0.99),
            lab_max_abs=err.max(),
        )
    ],
)
rows = []
shift = []
for d, r in DSETS.items():
    o = read(r / PRIMARY[d] / "oof.csv")
    y = o.actual_hb.to_numpy()
    p = o.predicted_hb.to_numpy()
    m = read(MAN[d]).loc[o.index]
    sites = (m.cohort if d == A else m.split_group).values
    f = read(r / "features.csv")
    branches = {"saved": f.loc[o.index].iloc[:, 3:]}
    if d == A:
        branches["auto_raw"] = pd.read_pickle(TMP / "auto_raw.pkl")[
            f.hb_g_dl.notna().to_numpy()
        ]

    def center(x):
        return x - pd.Series(x).groupby(sites).transform("mean").to_numpy()

    def rwithin(x):
        ranks = pd.Series(x).groupby(sites).rank().to_numpy()
        return center(ranks)

    for name, z in branches.items():
        for k in z:
            v = z[k].to_numpy()
            if v.std() == 0:
                continue
            within = np.corrcoef(rwithin(v), rwithin(y))[0, 1]
            shift.append(
                dict(
                    dataset=d,
                    variant=name,
                    feature=k,
                    share_variance_between_sites=1 - center(v).var() / v.var(),
                    hb_rank_pooled=spearmanr(v, y).statistic,
                    hb_rank_within_site=within,
                    india_mean=v[sites == "India"].mean() if d == A else None,
                    italy_mean=v[sites == "Italy"].mean() if d == A else None,
                )
            )
    for target, key in [
        ("country" if d == A else "hospital", sites),
        ("sex", m.sex.values),
        ("fold", o.fold.values),
    ]:
        s = key[y < 11, None] == key[None, y >= 11]
        gap = p[None, y >= 11] - p[y < 11, None]
        for tag, which in [("within", s), ("across", ~s)]:
            vals = gap[which]
            rows.append(
                dict(
                    dataset=d,
                    by=target,
                    pairs=tag,
                    count=len(vals),
                    auc=((vals > 0) + 0.5 * (vals == 0)).mean(),
                    fraction_pairs=which.mean(),
                )
            )
csv("site_signal", shift)
csv("auc_pairs", rows)
print(pd.DataFrame(rows).round(4).to_string(index=False))
print(pd.read_csv(OUT / "formula_check.csv").to_string(index=False))
print(
    pd.DataFrame(shift)
    .query(
        "feature in ['ei_mean','hhr','lab_b_median','lab_a_mean','sclera_r','red_chroma_mean']"
    )
    .round(3)
    .to_string(index=False)
)
