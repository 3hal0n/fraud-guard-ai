"""Training/serving parity for the legacy model's scaler (AgenticAI.md, phase 0)."""
import numpy as np
import pytest

import predict


@pytest.fixture(scope="module")
def loaded():
    predict.load_models()
    return predict


def test_scaler_column_order_matches_training(loaded):
    names = [str(c) for c in loaded.SCALER.feature_names_in_]
    assert set(names) == {"Amount", "Time"}


def test_apply_scaler_matches_direct_transform(loaded):
    names = [str(c) for c in loaded.SCALER.feature_names_in_]
    raw = {"Time": 50400.0, "Amount": 4850.0}
    expected = dict(zip(names, loaded.SCALER.transform(np.array([[raw[c] for c in names]]))[0]))
    t, a = loaded._apply_scaler(raw["Time"], raw["Amount"], np.zeros(28))
    assert t == pytest.approx(expected["Time"])
    assert a == pytest.approx(expected["Amount"])


def test_large_amount_scales_positive_and_midday_is_not_extreme(loaded):
    t, a = loaded._apply_scaler(50400.0, 4850.0, np.zeros(28))
    assert a > 5          # a $4,850 payment is far above average
    assert abs(t) < 3     # 14:00 is not hundreds of std devs from the mean


def test_detail_reports_rule_hits(loaded):
    d = loaded.predict_fraud_detail(4850, "Crypto Exchange", "Moscow, Russia (VPN)", "2026-03-22 03:00")
    assert d["risk_score"] >= 70
    assert "high_risk_location_keyword" in d["rule_hits"]
    assert d["heuristic_score"] >= 80


def test_v2_scores_and_explains_with_real_feature_names(loaded):
    if not loaded.v2_active():
        pytest.skip("v2 artefacts not present")
    from app.services.explainer import build_prediction_input, get_prediction_explanation

    calm = loaded.predict_fraud_detail(40, "Shop", "London", "2026-03-22 14:00", category="grocery_pos")
    assert calm["model"] == "v2" and calm["ml_score"] <= 30
    frame = build_prediction_input(40, "Shop", "London", "2026-03-22 14:00", category="grocery_pos")
    names = {f["feature"] for f in get_prediction_explanation(frame, risk_score=calm["risk_score"])}
    assert not any(n.startswith("V") and n[1:].isdigit() for n in names)
    assert "Merchant/location profile (anonymised)" not in names


def test_legacy_override_env(monkeypatch):
    monkeypatch.setenv("FRAUD_MODEL_VERSION", "legacy")
    predict.load_models()
    try:
        assert not predict.v2_active()
        assert "model" not in predict.predict_fraud_detail(40, "Shop", "London", "2026-03-22 14:00")
    finally:
        monkeypatch.delenv("FRAUD_MODEL_VERSION")
        predict.load_models()
