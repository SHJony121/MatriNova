from pathlib import Path

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
    roc_curve,
)

from .dataset_loader import EYES


def thresholds(dataset: str) -> dict[str, float]:
    values = {"lt7": 7.0, "lt9": 9.0, "lt11": 11.0}
    if dataset == EYES:
        values["eyes_le10.5"] = 10.5
    else:
        values["cp_paper_lt11"] = 11.0
    return values


def classify(y, pred, name, limit):
    compare = np.less_equal if "_le" in name else np.less
    actual, predicted = compare(y, limit), compare(pred, limit)
    cm = confusion_matrix(actual, predicted, labels=[False, True])
    tn, fp, fn, tp = map(int, cm.ravel())
    report = classification_report(
        actual,
        predicted,
        labels=[False, True],
        target_names=["negative", "positive"],
        zero_division=0,
        output_dict=True,
    )
    return {
        "accuracy": float(accuracy_score(actual, predicted)),
        "precision": report["positive"]["precision"],
        "recall": report["positive"]["recall"],
        "f1": report["positive"]["f1-score"],
        "sensitivity": tp / (tp + fn) if tp + fn else None,
        "specificity": tn / (tn + fp) if tn + fp else None,
        "roc_auc": float(roc_auc_score(actual, -pred))
        if actual.any() and not actual.all()
        else None,
        "confusion_matrix": cm.tolist(),
        "report": report,
    }


def metrics(y, pred, dataset):
    return {
        "n": len(y),
        "mae": float(mean_absolute_error(y, pred)),
        "rmse": float(np.sqrt(mean_squared_error(y, pred))),
        "r2": float(r2_score(y, pred)) if len(y) > 1 and np.ptp(y) else None,
        "classification": {
            name: classify(y, pred, name, limit)
            for name, limit in thresholds(dataset).items()
        },
    }


def summary(folds: list[dict]) -> dict:
    """Fold mean and sample SD, omitting undefined statistics and retaining counts."""
    output = {}
    for key, value in folds[0].items():
        if key in ("report", "confusion_matrix", "n"):
            continue
        values = [fold[key] for fold in folds if fold[key] is not None]
        if isinstance(value, dict):
            output[key] = summary(values)
        else:
            output[key] = {
                "mean": float(np.mean(values)) if values else None,
                "std": float(np.std(values, ddof=1)) if len(values) > 1 else None,
                "folds": len(values),
            }
    return output


def plots(y, pred, dataset, path: Path, name: str) -> None:
    from matplotlib.figure import Figure

    fig = Figure(figsize=(13, 7.6), layout="constrained")
    top, bottom = fig.subfigures(2, 1)
    scatter, bland, roc = top.subplots(1, 3)
    fig.suptitle(f"{dataset}  /  {name}  /  held-out predictions (n={len(y)})")
    scatter.scatter(y, pred, alpha=0.6, s=12)
    limits = [min(y.min(), pred.min()), max(y.max(), pred.max())]
    scatter.plot(limits, limits, "--", color="grey")
    scatter.set(
        title="Hb regression",
        xlabel="Laboratory Hb (g/dL)",
        ylabel="Predicted Hb (g/dL)",
    )
    diff = pred - y
    bland.scatter((y + pred) / 2, diff, alpha=0.6, s=12)
    for k in [-1.96, 0, 1.96]:
        bland.axhline(
            diff.mean() + k * diff.std(ddof=1), ls="--" if k else "-", color="grey"
        )
    bland.set(
        title="Bland–Altman", xlabel="Mean Hb (g/dL)", ylabel="Prediction − lab (g/dL)"
    )
    roc.plot([0, 1], [0, 1], "k--", alpha=0.4)
    curves = thresholds(dataset)
    for ax, (label, limit) in zip(bottom.subplots(1, len(curves)), curves.items()):
        title = f"Hb {'≤' if '_le' in label else '<'} {limit:g} g/dL"
        if "_" in label:
            title += " (paper)"
        compare = np.less_equal if "_le" in label else np.less
        actual = compare(y, limit)
        cm = confusion_matrix(actual, compare(pred, limit), labels=[False, True])
        ax.imshow(cm, cmap="Blues", vmin=0, vmax=cm.max() * 1.65)
        for (i, j), value in np.ndenumerate(cm):
            ax.text(j, i, str(value), ha="center", va="center")
        ax.set(
            title=title,
            xlabel="Predicted",
            ylabel="Laboratory",
            xticks=[0, 1],
            yticks=[0, 1],
            xticklabels=["−", "+"],
            yticklabels=["−", "+"],
        )
        if actual.any() and not actual.all():
            fpr, tpr, _ = roc_curve(actual, -pred)
            roc.plot(fpr, tpr, label=f"{title} · {roc_auc_score(actual, -pred):.2f}")
        else:
            ax.set_title(title + "\nSingle class")
    roc.set(title="ROC", xlabel="False positive rate", ylabel="True positive rate")
    if roc.lines[1:]:
        roc.legend(fontsize=8)
    fig.savefig(path, dpi=125, bbox_inches="tight", pad_inches=0.18)
