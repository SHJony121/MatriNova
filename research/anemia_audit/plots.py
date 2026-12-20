"""Aggregate publication figures. No identifying labels or photographs."""

import matplotlib
import numpy as np
import pandas as pd

from .core import BANDS, DSETS, OUT, PLOTS, PRIMARY, TMP, A

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score, roc_curve

ink = "#183246"
teal = "#00766B"
red = "#BB482D"
blue = "#396BA5"
gray = "#586E7A"
gold = "#D38729"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": ink,
        "axes.edgecolor": "#B0C2C9",
        "axes.titlecolor": ink,
        "axes.titleweight": "bold",
        "text.color": ink,
        "xtick.color": gray,
        "ytick.color": ink,
        "axes.axisbelow": True,
        "axes.titlelocation": "left",
        "legend.frameon": False,
        "axes.titlepad": 12,
    }
)


def table(n):
    return pd.read_csv(OUT / (n + ".csv"))


def save(fig, n, title, subtitle, foot, top=0.78, bottom=0.17):
    fig.subplots_adjust(
        left=0.135 if n == "preprocessing" else 0.09,
        right=0.965,
        top=top,
        bottom=bottom,
        wspace=0.38 if n == "preprocessing" else 0.26,
        hspace=0.47,
    )
    fig.text(0.045, 0.955, title, fontsize=17, weight="bold", va="top")
    fig.text(
        0.045,
        0.885 if top < 0.81 else 0.90,
        subtitle,
        fontsize=10.5,
        color=gray,
        va="top",
    )
    fig.text(0.045, 0.036, foot, fontsize=9, color=gray, va="bottom")
    fig.savefig(PLOTS / (n + ".png"), dpi=155, facecolor="white")
    plt.close(fig)


def grid(ax, axis="y"):
    ax.grid(axis=axis, color="#E1EBEC", lw=0.85)


data = {d: np.load(TMP / (d + "_plot.npz")) for d in DSETS}
dist = table("hb_distribution")
fig, axs = plt.subplots(1, 2, figsize=(12, 5.8))
for ax, d, keys in zip(
    axs, DSETS, [("all source", "all accepted"), ("workbook", "eligible")]
):
    src, ret = [dist[(dist.dataset == d) & (dist.subset == s)].iloc[0] for s in keys]
    N = np.arange(5)
    height = np.array(ret[BANDS], float)
    allvals = np.array(src[BANDS], float)
    ax.bar(N, allvals, width=0.65, color="#DFE9EB")
    ax.bar(N, height, width=0.65, color=teal)
    for j, (v, w) in enumerate(zip(height, allvals)):
        ax.text(
            j,
            w + max(allvals) * 0.028,
            f"{int(v)} / {int(w)}",
            ha="center",
            fontsize=9,
            weight="bold",
        )
    ax.set(
        xticks=N,
        xticklabels=["<7", "7–<9", "9–<11", "11–<13", "≥13"],
        ylim=(0, max(allvals) * 1.2),
        xlabel="Laboratory Hb (g/dL)",
        ylabel="Labeled records",
    )
    ax.set_title(f"{d}   ·   {int(ret.labeled)} of {int(src.labeled)} labeled records")
    grid(ax)
save(
    fig,
    "retention",
    "The lowest Hb ranges have very few eligible observations",
    "Dark bars show eligible records. Labels give eligible / source counts in each laboratory Hb range.",
    "Adult source excludes one missing Hb. Pediatric source includes two missing images and repeated photos, so rows do not equal unique children.",
    0.755,
    0.20,
)
fig, axs = plt.subplots(2, 2, figsize=(12, 9))
for j, (d, z) in enumerate(data.items()):
    y, p = z["lab"], z["pred"]
    a, b = axs[:, j]
    lo, hi = (6, 18) if d == A else (3, 16)
    a.plot([lo, hi], [lo, hi], ls="--", color=gray, lw=1.3)
    for val in [9, 11]:
        a.axhline(val, ls=":", color=red if val == 9 else gold, lw=1.25)
        a.axvline(val, ls=":", color=red if val == 9 else gold, lw=1.25)
    for sel, col, lbl in [
        (y >= 11, teal, "≥11"),
        ((y >= 9) & (y < 11), gold, "9–<11"),
        (y < 9, red, "<9"),
    ]:
        a.scatter(
            y[sel],
            p[sel],
            s=24,
            alpha=0.77,
            edgecolors="white",
            lw=0.4,
            c=col,
            label=lbl,
        )
    a.set(
        xlim=(lo, hi),
        ylim=(lo, hi),
        xlabel="Laboratory Hb (g/dL)",
        ylabel="Predicted Hb (g/dL)",
    )
    a.set_title(
        ("Adult LightGBM" if d == A else "Pediatric hybrid") + f"   ·   n = {len(y)}"
    )
    a.legend(ncol=3, loc="upper left", fontsize=9, handletextpad=0.1, columnspacing=0.6)
    a.text(
        0.975,
        0.045,
        f"{sum((p < 9) & (y < 9))} of {sum(y < 9)} detected below 9",
        ha="right",
        transform=a.transAxes,
        color=red,
        weight="bold",
    )
    bins = np.arange(-7, 9.01, 0.5)
    b.hist(
        [p[y >= 9] - y[y >= 9], p[y < 9] - y[y < 9]],
        bins=bins,
        stacked=True,
        color=[teal, red],
        label=["Lab ≥9", "Lab <9"],
        rwidth=0.91,
    )
    b.axvline(0, color=ink, lw=1.4)
    b.legend(loc="upper left", fontsize=9, handlelength=1)
    b.set(
        xlabel="Prediction minus laboratory Hb (g/dL)", ylabel="Records", xlim=(-6, 8)
    )
    assert (abs(p - y) < 8).all() and (p - y).min() >= -6
    grid(b)
    b.set_title(f"Mean error below 9   +{(p - y)[y < 9].mean():.2f} g/dL")
save(
    fig,
    "errors",
    "Both models overestimate every laboratory value below 9",
    "Each point is an out-of-fold estimate. The diagonal denotes agreement. Dotted lines mark 9 and 11 g/dL.",
    "Overestimation moves a point above the diagonal and to the right of zero in the histogram. The two populations use separate models and folds.",
    0.815,
    0.115,
)
cls = table("classification")
fig, axs = plt.subplots(1, 2, figsize=(12, 6))
for ax, (d, z) in zip(axs, data.items()):
    y, p = z["lab"], z["pred"]
    ax.plot([0, 1], [0, 1], color="#A0B1B6", ls="--", lw=1)
    for k, col in [(11, teal), (9, red)]:
        t = y < k
        fpr, tpr, _ = roc_curve(t, -p)
        ax.plot(
            fpr,
            tpr,
            color=col,
            lw=2,
            label=f"Lab <{k}     AUC {roc_auc_score(t, -p):.3f}",
        )
        xx = (p[~t] < k).mean()
        yy = (p[t] < k).mean()
        ax.scatter(xx, yy, s=95, color=col, edgecolors="white", linewidth=1, zorder=3)
        ax.annotate(
            f"{sum(p[t] < k)}/{sum(t)}",
            xy=(xx, yy),
            xytext=(9, -10 if yy > 0.25 else 8),
            textcoords="offset points",
            color=col,
            weight="bold",
            bbox=dict(fc="white", alpha=0.85, ec="none", pad=1),
        )
    ax.set(
        xlabel="False positive rate",
        ylabel="Sensitivity",
        xlim=(-0.03, 1.02),
        ylim=(-0.04, 1.04),
    )
    ax.set_title("Adult LightGBM" if d == A else "Pediatric hybrid")
    ax.legend(loc="lower right")
    grid(ax, "both")
save(
    fig,
    "operating_points",
    "Good ranking can coexist with a high miss rate",
    "The dots show the existing cutoffs. Each label counts detected cases / laboratory positives.",
    "Each ROC curve ranks the same predictions by decreasing risk using negative estimated Hb. No decision threshold was fitted or selected.",
    0.765,
    0.19,
)
fig, axs = plt.subplots(1, 2, figsize=(12, 6))
pairs = table("paired_mae")
names = [
    ("auto_wb31", "auto_raw31"),
    ("manual_wb31", "manual_raw31"),
    ("auto_wb36", "auto_raw36"),
    ("manual_wb36", "manual_raw36"),
]
for panel, (ax, keys, labels, name) in enumerate(
    [
        (
            axs[0],
            names,
            ["Automatic  ·  31", "Manual  ·  31", "Automatic  ·  36", "Manual  ·  36"],
            "White balance minus original RGB",
        ),
        (
            axs[1],
            [
                ("manual_raw31", "auto_raw31"),
                ("manual_wb31", "auto_wb31"),
                ("manual_raw36", "auto_raw36"),
                ("manual_wb36", "auto_wb36"),
            ],
            [
                "Original  ·  31",
                "Balanced  ·  31",
                "Original  ·  36",
                "Balanced  ·  36",
            ],
            "Manual minus automatic region",
        ),
    ]
):
    ax.axvline(0, color=ink, lw=1.3)
    grid(ax, "x")
    for i, (a, b) in enumerate(keys):
        rec = pairs[(pairs["first"] == a) & (pairs.second == b)].iloc[0]
        c = red if panel == 0 else teal
        ax.plot([rec.lo, rec.hi], [i, i], lw=2, color=c)
        ax.scatter(rec.delta_mae, i, color=c, zorder=3, s=54)
        ax.text(
            rec.delta_mae,
            i - 0.19,
            f"{rec.delta_mae:+.3f}",
            ha="center",
            va="bottom",
            weight="bold",
            color=c,
        )
    ax.set(
        yticks=range(4),
        yticklabels=labels,
        xlim=(-0.15, 0.32),
        ylim=(3.5, -0.65),
        xlabel="Paired change in MAE (g/dL)",
    )
    ax.set_title(name)
save(
    fig,
    "preprocessing",
    "White balance raised adult Ridge error on these photos",
    "Positive values mean higher error. Each comparison uses the same 179 observations and folds. Lines show paired 95% bootstrap intervals.",
    "31 features describe the selected tissue. The 36-feature version adds five unchanged scleral variables. These comparisons do not test new devices.",
    0.75,
    0.2,
)

fig, axs = plt.subplots(1, 2, figsize=(12, 6.8))
df = table("regression")
names = [
    "mean",
    "median",
    "ei",
    "ei_lab",
    "ei_lab_hhr",
    "ridge",
    "lightgbm",
    "cnn",
    "hybrid",
]
for ax, d in zip(axs, DSETS):
    rows = df[df.dataset == d].set_index("model").loc[names]
    ax.axvline(rows.loc["median", "mae"], color=gold, lw=1, ls="--")
    for j, (k, v) in enumerate(rows.iterrows()):
        c = teal if k == PRIMARY[d] else (gold if j < 2 else blue)
        ax.plot([v.mae_lo, v.mae_hi], [j, j], color=c, lw=2)
        ax.scatter(v.mae, j, s=50, color=c, zorder=4)
        ax.text(
            2.4,
            j,
            f"{v.mae:.3f}",
            va="center",
            ha="right",
            color=c,
            weight="bold" if k == PRIMARY[d] else "normal",
        )
    ax.set(
        yticks=range(len(names)),
        yticklabels=[
            "Mean",
            "Median",
            "EI",
            "+ Lab",
            "+ HHR",
            "Ridge",
            "LightGBM",
            "CNN",
            "Hybrid",
        ],
        xlim=(1, 2.43),
        xticks=np.arange(1, 2.21, 0.2),
        ylim=(8.5, -0.5),
        xlabel="Mean absolute error (g/dL)",
    )
    grid(ax, "x")
    ax.set_title(d + "   ·   " + ("patient folds" if d == A else "hospital folds"))
save(
    fig,
    "baselines",
    "Only the adult model clearly beats a constant prediction",
    "Training-fold constants appear in gold and the selected regressors in green. Lower MAE is better.",
    "Intervals resample patient keys or hospitals with fixed predictions. For paired differences see paired_mae.csv. EI, + Lab and + HHR are cumulative.",
    0.79,
    0.16,
)
