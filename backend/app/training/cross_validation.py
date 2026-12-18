import numpy as np
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold


def patient_folds(
    hb: np.ndarray, groups: np.ndarray, cohorts: np.ndarray, seed: int = 42
):
    if (
        len(hb) != len(groups)
        or not np.isfinite(hb).all()
        or any(not str(g).strip() for g in groups)
    ):
        raise ValueError("Expected a measured Hb and group for every row")
    keys, inverse = np.unique(groups, return_inverse=True)
    if len(keys) < 5:
        raise ValueError("Five distinct patient groups required")
    medians = np.array([np.median(hb[groups == key]) for key in keys])
    strata = np.digitize(
        medians, np.unique(np.quantile(medians, [0.2, 0.4, 0.6, 0.8]))
    )[inverse]
    for target, method in [
        (
            np.char.add(cohorts.astype(str), strata.astype(str)),
            "cohort and Hb quintiles",
        ),
        (strata, "Hb quintiles"),
    ]:
        if len(np.unique(target)) > 1 and all(
            len(set(groups[target == v])) >= 5 for v in np.unique(target)
        ):
            splitter = StratifiedGroupKFold(5, shuffle=True, random_state=seed)
            break
    else:
        splitter, method = GroupKFold(5), "GroupKFold (too few patients per Hb stratum)"
    folds = list(splitter.split(hb, target, groups))
    verify(folds, groups)
    return folds, method


def hospital_folds(groups: np.ndarray):
    """Exploratory CP evaluation. Site isolation cannot verify patient isolation."""
    if any(not name.strip() for name in groups) or len(set(groups)) < 5:
        raise ValueError("Five distinct hospitals required")
    folds = list(GroupKFold(5).split(groups, groups=groups))
    verify(folds, groups)
    return folds, "GroupKFold by hospital, no patient identifiers"


def verify(folds, groups: np.ndarray) -> None:
    seen = np.zeros(len(groups), int)
    for train, test in folds:
        if not len(test) or set(groups[train]) & set(groups[test]):
            raise ValueError("Empty fold or group leakage")
        if len(set(train) | set(test)) != len(groups):
            raise ValueError("Incomplete fold")
        np.add.at(seen, test, 1)
    if not np.all(seen == 1):
        raise ValueError("Every row must be held out exactly once")
