"""Read stored OOF predictions. Fit only explicitly requested diagnostic baselines."""

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from backend.app.training.models import ABLATIONS, CANDIDATES

from .core import BANDS, DSETS, MAN, PRIMARY, TMP, A, P, binned, csv, read
from .measures import associations, binary, ci, div, fitdiag, paired, regress, weights

threadpool_limits(1)
reg = []
cls = []
byband = []
folds = []
sub = []
paired_rows = []
cal = []
feat = []
proc = []
condition = []
agreement = []


def clinical(d, name, y, p, w, scope):
    for cut in [7, 9, 10.5, 11] if d == A else [7, 9, 11]:
        op = np.less_equal if cut == 10.5 else np.less
        cls.append(
            dict(
                dataset=d,
                model=name,
                threshold=cut,
                rule="le" if cut == 10.5 else "lt",
                source=scope,
                **binary(op(y, cut), op(p, cut), -p, w),
            )
        )


def grouped(d, m, key, labels, y, p):
    for k in pd.unique(labels):
        sel = labels == k
        t = binary(y[sel] < 11, p[sel] < 11, -p[sel])
        sub.append(
            dict(
                dataset=d,
                model=m,
                group=key,
                value=k,
                **regress(y[sel], p[sel]),
                **{
                    "lt11_" + s: t[s]
                    for s in [
                        "pos",
                        "tp",
                        "fn",
                        "fp",
                        "tn",
                        "auc",
                        "sensitivity",
                        "specificity",
                    ]
                },
            )
        )


def featuredata(d, c, arm, x, y):
    for a in associations(x, y):
        feat.append(dict(dataset=d, cohort=c, variant=arm, **a))


def grouped_errors(d, m, y, p):
    for label in BANDS + ["all <9", "all <11"]:
        idx = (
            (y < 9 if label == "all <9" else y < 11)
            if label.startswith("all")
            else binned(y) == label
        )
        if idx.sum():
            byband.append(
                dict(
                    dataset=d,
                    model=m,
                    lab_range=label,
                    **regress(y[idx], p[idx]),
                    below7=sum(p[idx] < 7),
                    below9=sum(p[idx] < 9),
                    below11=sum(p[idx] < 11),
                )
            )


def lab_bins(d, name, y, p, prob=False):
    bins = (
        np.arange(0, 1.01, 0.2)
        if prob
        else np.array([-np.inf, 7, 9, 10, 11, 12, 13, 14, np.inf])
    )
    for i, (lo, hi) in enumerate(zip(bins, bins[1:])):
        u = (p >= lo) & ((p <= hi) if hi == bins[-1] else (p < hi))
        if u.any():
            cal.append(
                dict(
                    dataset=d,
                    model=name,
                    score="probability_lt11" if prob else "g_dl",
                    left_closed=lo,
                    right_open=hi,
                    n=sum(u),
                    mean_score=p[u].mean(),
                    mean_lab=y[u].mean(),
                    fraction_lt11=(y[u] < 11).mean(),
                    mean_error=(p[u] - (y[u] < 11).astype(int)).mean()
                    if prob
                    else (p[u] - y[u]).mean(),
                )
            )


def comparepair(d, label, q, p, y, w):
    paired_rows.append(
        dict(dataset=d, first=label, second=q, **paired(w, y, p, preds[q]))
    )


for d, r in DSETS.items():
    src = read(r / "features.csv")
    keep = src.hb_g_dl.notna().to_numpy()
    frame = src[keep]
    manifest = read(MAN[d]).loc[frame.index]
    features = frame.iloc[:, 3:]
    x = features.to_numpy(float)
    y = frame.hb_g_dl.to_numpy()
    groups = frame.split_group.to_numpy()
    cohort = frame.cohort.to_numpy()
    emb = np.load(r / "embeddings.npy")[keep]
    main = PRIMARY[d]
    fold = read(r / main / "oof.csv").fold.to_numpy()
    w = weights(groups)
    preds = {
        n: read(r / n / "oof.csv").predicted_hb.to_numpy()
        for n in [*ABLATIONS, *CANDIDATES]
    }
    for key in ["mean", "median"]:
        preds[key] = fitdiag(None, y, fold, key)
    for key, p in preds.items():
        v = regress(y, p)
        v["mae_lo"], v["mae_hi"] = ci(w @ abs(p - y) / w.sum(1))
        v["r2_lo"], v["r2_hi"] = ci(
            1 - div(w @ ((p - y) ** 2), w @ (y**2) - (w @ y) ** 2 / w.sum(1))
        )
        reg.append(dict(dataset=d, model=key, **v))
        clinical(
            d,
            key,
            y,
            p,
            w,
            "training-fold constant" if key in ["mean", "median"] else "original OOF",
        )
        grouped_errors(d, key, y, p)
        if key != main:
            comparepair(d, main, key, preds[main], y, w)
    p = preds[main]
    lab_bins(d, main, y, p)
    display = np.array([round(float(t), 1) for t in p])
    mae = abs(p - y).mean()
    inband = np.array(
        [
            round(max(0, z - mae), 1) <= a <= round(z + mae, 1)
            for z, a in zip(display, y)
        ]
    )
    if d == A:
        clinical(d, "rounded_" + main, y, display, w, "one decimal")
    for lbl, sel in [
        ("overall", y > 0),
        ("below9", y < 9),
        ("below11", y < 11),
        ("11plus", y >= 11),
    ]:
        agreement.append(
            dict(
                dataset=d,
                lab_range=lbl,
                n=sel.sum(),
                within_mae=(abs(p[sel] - y[sel]) <= mae).sum(),
                in_display_band=inband[sel].sum() if d == A else None,
                rounded_decision_changes11=((p[sel] < 11) != (display[sel] < 11)).sum()
                if d == A
                else None,
            )
        )
    for j in range(1, 6):
        mask = fold == j
        row = dict(
            dataset=d,
            fold=j,
            train_n=sum(~mask),
            test_n=sum(mask),
            test_groups=len(set(groups[mask])),
            **regress(y[mask], p[mask]),
        )
        for k in [7, 9, 11]:
            z = binary(y[mask] < k, p[mask] < k, -p[mask])
            row["train_pos" + str(k)] = sum(y[~mask] < k)
            for s in [
                "pos",
                "tp",
                "fn",
                "fp",
                "tn",
                "auc",
                "sensitivity",
                "specificity",
            ]:
                row["test_" + s + str(k)] = z[s]
        folds.append(row)
    for m in [main, "ridge", "lightgbm", "ei"]:
        if (
            m == main
            and m == "lightgbm"
            and any(a["dataset"] == d and a["model"] == m for a in sub)
        ):
            continue
        grouped(d, m, "sex", manifest.sex.to_numpy(), y, preds[m])
        grouped(
            d,
            m,
            "country" if d == A else "hospital",
            cohort if d == A else groups,
            y,
            preds[m],
        )
    if d == P:
        grouped(
            d,
            main,
            "age_months",
            np.where(
                manifest.age == 60, "60", np.where(manifest.age < 24, "6-23", "24-59")
            ),
            y,
            p,
        )
        grouped(
            d, main, "age_eligibility", np.where(manifest.age == 60, "60", "6-59"), y, p
        )
    # Direct classifiers get the same folds, no search, no post-hoc cutoff.
    classifiers = [("logistic_color", x, "logistic")]
    classifiers += (
        [("tree_color", x, "tree")]
        if d == A
        else [("logistic_hybrid", np.column_stack((x, emb)), "logistic")]
    )
    for key, xx, alg in classifiers:
        for k in [7, 9, 11]:
            t = y < k
            if not t.any():
                continue
            score = fitdiag(xx, t, fold, alg)
            assert np.isfinite(score).all()
            cls.append(
                dict(
                    dataset=d,
                    model=key,
                    threshold=k,
                    rule="lt",
                    source="diagnostic direct at 0.50",
                    **binary(t, score >= 0.5, score, w),
                    brier=((score - t) ** 2).mean(),
                    mean_score=score.mean(),
                    brier_train_prevalence=(
                        (fitdiag(None, t.astype(float), fold, "mean") - t) ** 2
                    ).mean(),
                )
            )
            if k == 11:
                lab_bins(d, key, y, score, True)
    vis = pd.read_pickle(TMP / (d + ".pkl"))
    q = read(r / "quality.csv").loc[src.index]
    if d == A:
        for k in ["precision", "iou"]:
            vis[k] = q[k].values
        grouped(
            d,
            main,
            "precision",
            np.select(
                [vis.precision[keep] < 0.5, vis.precision[keep] < 0.8],
                ["under .5", ".5 to under .8"],
                default=".8 plus",
            ),
            y,
            p,
        )
        grouped(
            d,
            main,
            "precision_lt9",
            np.where(vis.precision[keep][y < 9] < 0.5, "under .5", ".5 plus"),
            y[y < 9],
            p[y < 9],
        )
    for cohort_name, sel in [
        ("processed", np.ones(len(src), bool)),
        ("eligible", keep),
        ("lt9", (src.hb_g_dl < 9).values),
        ("lt11", (src.hb_g_dl < 11).values),
        ("11plus", (src.hb_g_dl >= 11).values),
    ] + (
        [(c, (src.cohort == c).values & keep) for c in ["India", "Italy"]]
        if d == A
        else []
    ):
        for k, u in vis[sel].items():
            proc.append(
                dict(
                    dataset=d,
                    subset=cohort_name,
                    measure=k,
                    n=len(u),
                    mean=u.mean(),
                    median=u.median(),
                    minimum=u.min(),
                    p25=u.quantile(0.25),
                    p75=u.quantile(0.75),
                    p95=u.quantile(0.95),
                    maximum=u.max(),
                    nonzero=sum(u != 0),
                )
            )
    featuredata(d, "all", "saved", features, y)
    if d == A:
        for c in ["India", "Italy"]:
            featuredata(d, c, "saved", features[cohort == c], y[cohort == c])
        arms = ["auto_raw", "auto_wb", "manual_raw", "manual_wb"]
        for arm in arms:
            a = pd.read_pickle(TMP / (arm + ".pkl"))[keep]
            featuredata(d, "all", arm, a, y)
            if arm == "auto_wb":
                np.testing.assert_allclose(a, x[:, :31])
            for width in [31, 36]:
                mat = a.to_numpy() if width == 31 else np.column_stack([a, x[:, 31:]])
                n = arm + str(width)
                preds[n] = (
                    preds["ridge"]
                    if n == "auto_wb36"
                    else fitdiag(mat, y, fold, "ridge")
                )
        preds["reference5"] = fitdiag(x[:, 31:], y, fold, "ridge")
        for n in ["reference5"] + [a + str(width) for width in (31, 36) for a in arms]:
            v = preds[n]
            z = binary(y < 11, v < 11, -v)
            condition.append(
                dict(
                    arm=n,
                    **regress(y, v),
                    auc11=z["auc"],
                    sensitivity11=z["sensitivity"],
                    specificity11=z["specificity"],
                    mae_lt9=abs(v[y < 9] - y[y < 9]).mean(),
                    tp9=sum((y < 9) & (v < 9)),
                    tp11=z["tp"],
                )
            )
        for width in ["31", "36"]:
            for a, b in [
                ("manual_wb", "auto_wb"),
                ("manual_raw", "auto_raw"),
                ("auto_wb", "auto_raw"),
                ("manual_wb", "manual_raw"),
            ]:
                comparepair(d, a + width, b + width, preds[a + width], y, w)
        comparepair(d, "auto_wb36", "auto_wb31", preds["auto_wb36"], y, w)
    np.savez(
        TMP / (d + "_plot.npz"), lab=y, pred=p, cohort=cohort.astype(str), fold=fold
    )
    print(d, "complete")
for n, v in [
    ("regression", reg),
    ("classification", cls),
    ("by_lab_hb", byband),
    ("folds", folds),
    ("subgroups", sub),
    ("paired_mae", paired_rows),
    ("calibration", cal),
    ("feature_signal", feat),
    ("image_processing", proc),
    ("roi_balance", condition),
    ("coverage", agreement),
]:
    csv(n, v)
