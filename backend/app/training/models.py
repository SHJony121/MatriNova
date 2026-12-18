import numpy as np
from sklearn.base import BaseEstimator
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

from ..anemia.feature_extraction import RAW

ABLATIONS = ("ei", "ei_lab", "ei_lab_hhr")
CANDIDATES = ("ridge", "lightgbm", "svr", "blend", "cnn", "hybrid")
TINT_TRAINED = ("svr", "blend")


def columns(name: str, features: list[str], embedding_size: int) -> list[str]:
    if name in TINT_TRAINED:
        return features
    # Every earlier candidate uses white-balanced colors only.
    features = [f for f in features if not f.startswith(RAW)]
    if name in ABLATIONS:
        return [
            f
            for f in features
            if f.startswith("ei_")
            or (name != "ei" and f.startswith("lab_"))
            or (name == "ei_lab_hhr" and f == "hhr")
        ]
    if name in ("cnn", "hybrid"):
        if not embedding_size:
            raise ValueError("Run prepare_dataset with the encoder")
        return ([] if name == "cnn" else features) + [
            f"embedding_{i}" for i in range(embedding_size)
        ]
    return features


class Blend(BaseEstimator):
    """Average of the light-robust SVR and the boosted trees."""

    def fit(self, x, y, tinted=None):
        self.svr_ = fit("svr", x, y, tinted)
        self.trees_ = fit("lightgbm", x, y)
        return self

    def predict(self, x):
        return (
            predict(self.svr_, x, "svr") + predict(self.trees_, x, "lightgbm")
        ) / 2


def estimator(name: str):
    if name == "lightgbm":
        from lightgbm import LGBMRegressor

        return LGBMRegressor(
            n_estimators=90,
            learning_rate=0.035,
            num_leaves=7,
            min_child_samples=10,
            n_jobs=1,
            random_state=42,
            verbosity=-1,
            deterministic=True,
            force_col_wise=True,
        )
    if name == "svr":
        return make_pipeline(StandardScaler(), SVR(C=3, epsilon=0.3, gamma=0.005))
    # A regularized linear transfer head is fitted inside every training fold.
    return make_pipeline(
        StandardScaler(), Ridge(alpha=300 if name in ("cnn", "hybrid") else 25)
    )


def fit(name: str, x, y, tinted=None):
    """tinted holds simulated-light copies of the same training rows only."""
    if name == "blend":
        return Blend().fit(x, y, tinted)
    if name in TINT_TRAINED and tinted is not None:
        x = np.vstack([x, tinted.reshape(-1, x.shape[1])])
        y = np.concatenate([y, np.repeat(y, tinted.shape[1])])
    return estimator(name).fit(x, y)


def predict(model, x, name: str):
    # Use the fitted booster directly with its positional numpy columns.
    return (
        model.booster_.predict(x, num_threads=1)
        if name == "lightgbm"
        else model.predict(x)
    )
