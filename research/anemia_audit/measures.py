"""Aggregate diagnostics. Cluster bootstrap holds the OOF scores fixed throughout."""

import numpy as np
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import r2_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from backend.app.training.models import estimator


def weights(groups):
    unit, u = np.unique(groups, return_inverse=True)
    return (
        np.random.default_rng(20261213)
        .multinomial(len(unit), np.ones(len(unit)) / len(unit), 4000)[:, u]
        .astype(float)
    )


def ci(x):
    v = x[np.isfinite(x)]
    return np.quantile(v, [0.025, 0.975]) if len(v) else (np.nan, np.nan)


def div(a, b):
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.asarray(a) / np.asarray(b)


def paired(w, y, p, q):
    v = np.abs(p - y) - np.abs(q - y)
    low, h = ci((w @ v) / w.sum(axis=1))
    return dict(delta_mae=v.mean(), lo=low, hi=h)


def regress(y, p):
    e = p - y
    return dict(
        n=len(y),
        mae=np.abs(e).mean(),
        rmse=np.sqrt(np.mean(e**2)),
        r2=r2_score(y, p) if np.ptp(y) else np.nan,
        mean_lab=y.mean(),
        sd_lab=y.std(),
        mean_pred=p.mean(),
        sd_pred=p.std(),
        min_pred=p.min(),
        max_pred=p.max(),
        bias=e.mean(),
        resid_sd=e.std(),
        p025=np.quantile(e, 0.025),
        median_error=np.median(e),
        p975=np.quantile(e, 0.975),
        over=(e > 0).sum(),
        abs_over2=(abs(e) > 2).sum(),
        pearson=np.corrcoef(y, p)[0, 1] if np.ptp(p) * np.ptp(y) else np.nan,
        pred_on_lab_slope=np.polyfit(y, p, 1)[0] if np.ptp(y) else np.nan,
        lab_on_pred_slope=np.polyfit(p, y, 1)[0] if np.ptp(p) else np.nan,
    )


def wilson(k, n):
    if not n:
        return (np.nan, np.nan)
    v = k / n
    z = 1.95996398454
    a = v + z * z / (2 * n)
    b = z * np.sqrt(v * (1 - v) / n + z * z / (4 * n * n))
    return (max(0, (a - b) / (1 + z * z / n)), min(1, (a + b) / (1 + z * z / n)))


def binary(t, h, s, w=None):
    tn, fp, fn, tp = [int(k.sum()) for k in [~t & ~h, ~t & h, t & ~h, t & h]]
    a = dict(
        n=len(t),
        pos=t.sum(),
        called=h.sum(),
        tn=tn,
        fp=fp,
        fn=fn,
        tp=tp,
        accuracy=np.mean(t == h),
        sensitivity=div(tp, tp + fn).item(),
        specificity=div(tn, tn + fp).item(),
        precision=div(tp, tp + fp).item(),
        recall=div(tp, tp + fn).item(),
        f1=div(2 * tp, 2 * tp + fn + fp).item(),
        auc=roc_auc_score(t, s) if 0 < t.sum() < len(t) else np.nan,
    )
    for k, x, y in [
        ("sensitivity", tp, tp + fn),
        ("specificity", tn, tn + fp),
        ("precision", tp, tp + fp),
    ]:
        a[k + "_wilson_lo"], a[k + "_wilson_hi"] = wilson(x, y)
    if w is not None:
        x, y, z, b = [w @ k.astype(float) for k in [~t & ~h, ~t & h, t & ~h, t & h]]
        pos, neg = w[:, t], w[:, ~t]
        dif = s[t, None] - s[None, ~t]
        pairs = (dif > 0) + 0.5 * (dif == 0)
        for name, v in dict(
            sensitivity=div(b, b + z),
            specificity=div(x, x + y),
            precision=div(b, b + y),
            f1=div(2 * b, 2 * b + y + z),
            auc=div(((pos @ pairs) * neg).sum(1), pos.sum(1) * neg.sum(1)),
        ).items():
            a[name + "_cluster_lo"], a[name + "_cluster_hi"] = ci(v)
            a[name + "_valid_replicates"] = int(np.isfinite(v).sum())
    return a


def fitdiag(x, y, fold, name):
    # Fixed comparators only. Training subsets fit all scalers and heads. Never save a fitted object.
    p = np.full(len(y), np.nan)
    for f in np.unique(fold):
        tr = fold != f
        if name == "mean":
            p[~tr] = y[tr].mean()
        elif name == "median":
            p[~tr] = np.median(y[tr])
        elif name == "ridge":
            p[~tr] = estimator("ridge").fit(x[tr], y[tr]).predict(x[~tr])
        elif len(np.unique(y[tr])) > 1:
            if name == "tree":
                from lightgbm import LGBMClassifier

                params = estimator("lightgbm").get_params()
                params.pop("objective", None)
                m = LGBMClassifier(**params).fit(x[tr], y[tr].astype(int))
                p[~tr] = m.booster_.predict(x[~tr], num_threads=1)
            else:
                m = make_pipeline(
                    StandardScaler(), LogisticRegression(C=1, max_iter=3000)
                )
                p[~tr] = m.fit(x[tr], y[tr]).predict_proba(x[~tr])[:, 1]
    return p


def associations(x, y):
    rows = []
    for k, v in x.items():
        v = v.to_numpy(float)
        ok = np.ptp(v) > 0
        rows.append(
            dict(
                feature=k,
                n=len(y),
                mean=v.mean(),
                sd=v.std(),
                zero_fraction=(v == 0).mean(),
                pearson=np.corrcoef(v, y)[0, 1] if ok else None,
                spearman=spearmanr(v, y).statistic if ok else None,
            )
        )
    return rows
