"""Choose the Hb estimate below which the app asks for a blood test.

Predictions shrink toward the average, so anemic people are often estimated just above
11 g/dL. The cutoff comes from held-out estimates, in normal and simulated light.
"""

import math

import numpy as np
from sklearn.metrics import roc_auc_score

from .cross_validation import patient_folds
from .models import fit, predict

ANEMIA = 11.0
TIE = 0.03  # g/dL, about the standard error of a difference between two models
TARGET = 0.85  # share of people with Hb < 11 the referral tier should catch


def choose(estimates: np.ndarray, anemic: np.ndarray, target: float = TARGET) -> float:
    """Smallest one-decimal cutoff with at least the target sensitivity."""
    found = np.sort(np.round(estimates[anemic], 1))
    if not len(found):
        raise ValueError("No anemic rows to choose a cutoff")
    # The live rule is a strict "below", on the estimate rounded to one decimal.
    return round(float(found[math.ceil(target * len(found)) - 1]) + 0.1, 1)


def held_out(name, x, tinted, y, folds) -> np.ndarray:
    """Column 0 is the photo as taken, then one column per simulated light."""
    out = np.full((len(y), 1 + tinted.shape[1]), np.nan)
    for train, test in folds:
        model = fit(name, x[train], y[train], tinted[train])
        out[test, 0] = predict(model, x[test], name)
        out[test, 1:] = predict(
            model, tinted[test].reshape(-1, x.shape[1]), name
        ).reshape(len(test), -1)
    return out


def repeated_error(name, x, tinted, y, groups, cohorts, repeats: int = 10) -> dict:
    """Held-out scores over several random splits. One split of this few is noisy."""
    normal, light, auc = [], [], []
    for seed in range(repeats):
        folds, _ = patient_folds(y, groups, cohorts, seed)
        estimates = held_out(name, x, tinted, y, folds)
        auc.extend(roc_auc_score(y < ANEMIA, -column) for column in estimates.T)
        error = np.abs(estimates - y[:, None])
        normal.append(error[:, 0].mean())
        light.append(error[:, 1:].mean())
    return {
        "normal_light": float(np.mean(normal)),
        "simulated_light": float(np.mean(light)),
        "score": float((np.mean(normal) + np.mean(light)) / 2),
        "auc": float(np.mean(auc)),
    }


def best(repeated: dict) -> str:
    """Lowest error. Models tied on error are ranked by anemic/healthy separation."""
    limit = min(r["score"] for r in repeated.values()) + TIE
    tied = [name for name, r in repeated.items() if r["score"] <= limit]
    return max(tied, key=lambda name: repeated[name]["auc"])


def rates(estimates, y, cutoffs) -> dict:
    flagged = np.round(estimates, 1) < np.asarray(cutoffs)
    anemic, severe = y < ANEMIA, y < 9
    return {
        "anemic_found": int(flagged[anemic].sum()),
        "anemic": int(anemic.sum()),
        "healthy_cleared": int((~flagged[~anemic]).sum()),
        "healthy": int((~anemic).sum()),
        "sensitivity": float(flagged[anemic].mean()),
        "specificity": float((~flagged[~anemic]).mean()),
        "below_9_found": int(flagged[severe].sum()),
        "below_9": int(severe.sum()),
    }


def validate(name, x, tinted, y, groups, cohorts, folds) -> dict:
    """Nested: each person's cutoff and model never saw that person."""
    outer = held_out(name, x, tinted, y, folds)
    cutoffs = np.empty(len(y))
    for train, test in folds:
        inner, _ = patient_folds(y[train], groups[train], cohorts[train])
        scores = held_out(name, x[train], tinted[train], y[train], inner)
        anemic = np.repeat(y[train] < ANEMIA, scores.shape[1])
        cutoffs[test] = choose(scores.ravel(), anemic)
    lights = [rates(column, y, cutoffs) for column in outer.T[1:]]
    anemic = np.repeat(y < ANEMIA, outer.shape[1])
    return {
        "target_sensitivity": TARGET,
        "cutoff": choose(outer.ravel(), anemic),
        "fold_cutoffs": sorted({float(c) for c in cutoffs}),
        "nested_normal_light": rates(outer[:, 0], y, cutoffs),
        "nested_by_country": {
            str(c): rates(outer[cohorts == c, 0], y[cohorts == c], cutoffs[cohorts == c])
            for c in np.unique(cohorts)
        },
        "nested_simulated_light": {
            key: float(np.mean([light[key] for light in lights]))
            for key in ("sensitivity", "specificity")
        },
        "previous_rule_below_11": rates(outer[:, 0], y, 11.0),
    }
