"""Inspect saved artifacts and verify every OOF row, log and score against the input manifests."""

from importlib.metadata import version
from types import SimpleNamespace

import joblib
import numpy as np
import pandas as pd
import torch
from lightgbm import Booster
from PIL import Image
from sklearn.utils.validation import check_is_fitted

from backend.app.anemia.inference import ScreeningError, estimate
from backend.app.training import cross_validation as cv
from backend.app.training import models
from backend.app.training.dataset_loader import CP as CHILD
from backend.app.training.dataset_loader import EYES
from backend.app.training.evaluate import load_data

from .core import BASE, DSETS, MAN, PRIMARY, A, P, csv, obj, read, sha
from .measures import binary, fitdiag, regress

checks = []
ck = []
transport = []


def compare(a, b):
    if isinstance(a, dict):
        for k, v in a.items():
            compare(v, b[k])
    elif a is None:
        assert b is None
    else:
        np.testing.assert_allclose(a, b, rtol=1e-9, atol=1e-9)


def verify(y, p, v):
    reg = regress(y, p)
    compare({k: reg[k] for k in ["n", "mae", "rmse", "r2"]}, v)
    for name, val in v["classification"].items():
        limit = 10.5 if "le" in name else int(name.split("lt")[-1])
        op = np.less_equal if limit == 10.5 else np.less
        z = binary(op(y, limit), op(p, limit), -p)
        assert val["confusion_matrix"] == [[z["tn"], z["fp"]], [z["fn"], z["tp"]]]
        for k in [
            "accuracy",
            "precision",
            "sensitivity",
            "specificity",
            "recall",
            "f1",
            "auc",
        ]:
            x = z[k]
            if not np.isfinite(x):
                x = 0 if k in ["precision", "recall", "f1"] else None
            compare(x, val["roc_auc" if k == "auc" else k])


for d, r in DSETS.items():
    cfg, rows, x, names = load_data(r, EYES if d == A else CHILD)
    m = read(MAN[d])
    f = read(r / "features.csv")
    compare(f.hb_g_dl, m.loc[f.index].hb_g_dl)
    f = f[f.hb_g_dl.notna()]
    assert list(f.index) == [v["sample_id"] for v in rows]
    assert (
        (f[["cohort", "split_group"]] == m.loc[f.index, ["cohort", "split_group"]])
        .all()
        .all()
    )
    groups = f.split_group.to_numpy()
    y = f.hb_g_dl.to_numpy()
    cohorts = f.cohort.to_numpy()
    splits, method = (
        cv.patient_folds(y, groups, cohorts) if d == A else cv.hospital_folds(groups)
    )
    leak = obj(r / "leakage.json")
    assert method == leak["method"]
    indices = np.zeros(len(y), int)
    for i, (tr, te) in enumerate(splits, 1):
        indices[te] = i
        assert set(groups[tr]).isdisjoint(set(groups[te]))
        assert leak["folds"][i - 1] == dict(
            fold=i,
            train_groups=len(set(groups[tr])),
            test_groups=len(set(groups[te])),
            shared_groups=0,
        )
    comp = obj(r / "comparison.json")
    assert (
        comp["selected"]
        == PRIMARY[d]
        == min(models.CANDIDATES, key=lambda k: comp["oof"][k]["mae"])
    )
    if d == P:
        verify(
            y,
            fitdiag(None, y, indices, "median"),
            obj(r / "training_median_baseline.json"),
        )
    for n in [*models.ABLATIONS, *models.CANDIDATES]:
        folder = r / n
        o = read(folder / "oof.csv")
        assert (
            o.index.equals(f.index)
            and o.index.is_unique
            and (o.split_group == groups).all()
            and (o.cohort == cohorts).all()
        )
        compare(o.actual_hb, y)
        np.testing.assert_array_equal(o.fold, indices)
        p = o.predicted_hb.to_numpy()
        assert np.isfinite(p).all()
        logs = pd.read_csv(folder / "training_log.csv")
        assert len(logs) == 5
        for row, (tr, te) in zip(logs.itertuples(), splits):
            assert (
                row.fold == indices[te[0]]
                and row.train_n == len(tr)
                and row.test_n == len(te)
            )
            compare(row.mae, abs(y[te] - p[te]).mean())
        metrics = obj(folder / "metrics.json")
        compare(comp["oof"][n], metrics["all"]["oof"])
        for c, v in metrics.items():
            sub = cohorts == c if c != "all" else np.ones(len(p), bool)
            verify(y[sub], p[sub], v["oof"])
            for fold, rep in v["folds"].items():
                idx = sub & (indices == int(fold))
                verify(y[idx], p[idx], rep)
            for key in ["mae", "rmse", "r2"]:
                values = [t[key] for t in v["folds"].values()]
                compare(
                    dict(
                        mean=np.mean(values),
                        std=np.std(values, ddof=1),
                        folds=len(values),
                    ),
                    v["fold_summary"][key],
                )
            with Image.open(folder / (c + ".png")) as im:
                im.verify()
        if d == A:
            for c, t in obj(folder / "held_out_country.json").items():
                assert t["n"] == (cohorts == c).sum()
                v = metrics[c]["oof"]
                transport.append(
                    dict(
                        model=n,
                        target=c,
                        n=t["n"],
                        pooled_fit_target_mae=v["mae"],
                        transfer_mae=t["mae"],
                        transfer_rmse=t["rmse"],
                        transfer_r2=t["r2"],
                        transfer_auc11=t["classification"]["lt11"]["roc_auc"],
                        transfer_sensitivity11=t["classification"]["lt11"][
                            "sensitivity"
                        ],
                    )
                )
        checks.append(
            dict(
                dataset=d,
                model=n,
                n=len(p),
                columns=len(models.columns(n, names, 576)),
                groups=len(set(groups)),
                folds=len(splits),
                shared_groups=0,
                held_once=True,
                log_rows_checked=len(logs),
                matched_input_and_splits=True,
                matched_metrics=True,
                selected=n == PRIMARY[d],
                oof_sha256=sha(folder / "oof.csv"),
                logs_sha256=sha(folder / "training_log.csv"),
            )
        )
    directory = BASE / "backend/models"
    if d == P:
        directory = directory / r.name
    meta = obj(directory / "model_metadata.json")
    assert cfg == meta["preprocessing"] and meta["features"] == models.columns(
        PRIMARY[d], names, 576
    )
    assert meta["cv"]["folds"] == leak["folds"] and meta["model_type"] == PRIMARY[d]
    compare(meta["metrics"], comp["oof"][PRIMARY[d]])
    for k, v in meta["sha256"].items():
        assert sha(directory / k) == v
    print(
        d,
        "dependency version differences",
        [k for k, v in meta["packages"].items() if version(k) != v],
    )
    path = directory / "anemia_model.joblib"
    model = joblib.load(path)
    check_is_fitted(model)
    X = x[:, : len(meta["features"])]
    pred = models.predict(model, X, PRIMARY[d])
    assert model.n_features_in_ == X.shape[1] and np.isfinite(pred).all()
    if d == A:
        for (_, v), u in zip(f.iterrows(), pred):
            replay, _ = estimate(
                SimpleNamespace(features=v.iloc[3:].to_dict()), directory
            )
            compare(replay, u)
        typ = "LightGBM trees " + str(model.booster_.num_trees())
        csv(
            "tree_splits",
            dict(
                feature=names,
                split_count=model.booster_.feature_importance(),
                gain=model.booster_.feature_importance("gain"),
            ),
        )
    else:
        try:
            estimate(SimpleNamespace(), directory)
        except ScreeningError as e:
            assert e.code == "model_unavailable"
        else:
            raise AssertionError
        compare(model[0].mean_, X.mean(0))
        typ = "StandardScaler + Ridge alpha " + str(model[1].alpha)
        ref = obj(r / "lightgbm/reference_metadata.json")
        b = r / "lightgbm/pediatric_lightgbm.txt"
        assert ref["sha256"] == sha(b) and ref["features"] == names
        compare(ref["held_out_hospitals"], comp["oof"]["lightgbm"])
        bm = Booster(model_file=str(b))
        assert (
            bm.feature_name() == names
            and np.isfinite(bm.predict(x[:, : len(names)], num_threads=1)).all()
        )
        ck.append(
            dict(
                file=b.relative_to(BASE),
                kind="reference trees " + str(bm.num_trees()),
                width=bm.num_feature(),
                sha256=sha(b),
                check="metadata and finite outputs",
            )
        )
    ck.append(
        dict(
            file=path.relative_to(BASE),
            kind=typ,
            width=model.n_features_in_,
            sha256=sha(path),
            check="metadata and estimate parity"
            if d == A
            else "metadata, scaler means, finite, maternal rejection",
        )
    )
    for b in [r / "encoder.pt"] + ([directory / "encoder.pt"] if d == P else []):
        state = torch.load(b, map_location="cpu", weights_only=True)
        if d == A:
            refstate = state
        assert state.keys() == refstate.keys() and all(
            torch.equal(v, refstate[k]) for k, v in state.items()
        )
        ck.append(
            dict(
                file=b.relative_to(BASE),
                kind="Frozen MobileNetV3-Small",
                width=576,
                sha256=sha(b),
                check="identical tensors across three states",
            )
        )
csv("artifacts", ck)
csv("oof_checks", checks)
csv("country_transfer", transport)
print(
    "Verified",
    len(checks),
    "score sets,",
    len(ck),
    "saved estimators and encoder states",
)
