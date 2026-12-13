from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ABLATIONS = ("ei", "ei_lab", "ei_lab_hhr")
CANDIDATES = ("ridge", "lightgbm", "cnn", "hybrid")


def columns(name: str, features: list[str], embedding_size: int) -> list[str]:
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
    # A regularized linear transfer head is fitted inside every training fold.
    return make_pipeline(
        StandardScaler(), Ridge(alpha=300 if name in ("cnn", "hybrid") else 25)
    )


def predict(model, x, name: str):
    # Use the fitted booster directly with its positional numpy columns.
    return (
        model.booster_.predict(x, num_threads=1)
        if name == "lightgbm"
        else model.predict(x)
    )
