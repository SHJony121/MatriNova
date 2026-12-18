import numpy as np
import pytest

from backend.app.anemia.feature_extraction import RAW, extract, light_features
from backend.app.training.models import columns, estimator, fit, predict
from backend.app.training.screening_cutoff import best, choose, rates
from backend.app.training.tint import COPIES, tinted_features


def photo():
    rgb = np.zeros((20, 20, 3), np.uint8)
    rgb[:10], rgb[10:] = [200, 190, 180], [170, 90, 95]
    white = np.zeros((20, 20), bool)
    white[:10] = True
    return rgb, white, ~white


def test_both_color_sets_reach_only_the_light_trained_models():
    rgb, white, lid = photo()
    corrected, features = light_features(rgb, white, lid)
    raw = {k[len(RAW) :]: v for k, v in features.items() if k.startswith(RAW)}
    assert raw == extract(rgb, lid, {})
    assert features["ei_mean"] == extract(corrected, lid, {})["ei_mean"]
    names = list(features)
    assert columns("svr", names, 0) == columns("blend", names, 0) == names
    for name in ("ridge", "lightgbm", "ei_lab_hhr"):
        assert not any(k.startswith(RAW) for k in columns(name, names, 0))


def test_simulated_light_is_repeatable_and_leaves_the_photo_alone():
    rgb, white, lid = photo()
    before = rgb.copy()
    first = tinted_features(rgb, white, lid, 3)
    assert len(first) == COPIES and first == tinted_features(rgb, white, lid, 3)
    assert first != tinted_features(rgb, white, lid, 4)
    assert list(first[0]) == list(light_features(rgb, white, lid)[1])
    assert np.array_equal(rgb, before)


def test_fit_uses_copies_only_for_the_tint_trained_model():
    x, y = np.arange(12.0).reshape(6, 2), np.arange(6.0)
    copies = np.repeat(x[:, None], 3, axis=1)
    assert len(fit("svr", x, y, copies)[-1].dual_coef_[0]) > 6
    plain = estimator("ridge").fit(x, y)
    assert np.array_equal(fit("ridge", x, y, copies).predict(x), plain.predict(x))


def test_blend_is_the_average_of_its_two_models():
    rng = np.random.default_rng(1)
    x = rng.normal(size=(60, 4))
    y = 11 + x[:, 0]
    copies = np.repeat(x[:, None], 3, axis=1) + 0.1
    parts = [predict(fit(n, x, y, copies), x, n) for n in ("svr", "lightgbm")]
    blended = predict(fit("blend", x, y, copies), x, "blend")
    np.testing.assert_allclose(blended, np.mean(parts, axis=0))


def test_tied_errors_are_settled_by_separation():
    scores = {
        "a": {"score": 1.30, "auc": 0.88},
        "b": {"score": 1.32, "auc": 0.90},
        "c": {"score": 1.40, "auc": 0.95},
    }
    assert best(scores) == "b"


def test_cutoff_reaches_the_target_under_the_live_rule():
    estimates = np.array([9.0, 10.0, 11.0, 12.0, 13.0, 11.5, 14.0])
    y = np.array([8.0, 10, 10, 10, 10, 12, 13])
    cutoff = choose(estimates, y < 11, 0.8)
    assert cutoff == 12.1
    result = rates(estimates, y, cutoff)
    assert result["sensitivity"] == 0.8 and result["specificity"] == 0.5
    with pytest.raises(ValueError):
        choose(estimates, y < 5)
