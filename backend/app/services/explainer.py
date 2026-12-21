from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import shap

import predict


_EXPLAINER: shap.TreeExplainer | None = None
_EXPLAINER_MODEL_ID: int | None = None

# The legacy model's V1..V28 are not real signals at serving time (they are a
# hash of merchant+location), so they get one honest, non-descriptive label.
_FEATURE_LABELS = {
    "Time": "Transaction timing",
    "Amount": "Transaction amount",
}
_ANON_LABEL = "Merchant/location profile (anonymised)"


def _get_model():
    if predict.MODEL is None or predict.SCALER is None:
        predict.load_models()

    if predict.MODEL is None:
        raise RuntimeError("FraudGuard model is not available for explanations")

    return predict.MODEL


def _get_explainer() -> shap.TreeExplainer:
    global _EXPLAINER, _EXPLAINER_MODEL_ID

    model = _get_model()
    model_id = id(model)
    if _EXPLAINER is None or _EXPLAINER_MODEL_ID != model_id:
        _EXPLAINER = shap.TreeExplainer(model)
        _EXPLAINER_MODEL_ID = model_id

    return _EXPLAINER


_V2_LABELS = {
    "log_amount": "Transaction amount",
    "hour_sin": "Time of day",
    "hour_cos": "Time of day",
    "day_of_week": "Day of week",
    "category_code": "Merchant category",
    "count_1h": "Transactions in the last hour",
    "count_24h": "Transactions in the last 24 hours",
    "amount_vs_median_30d": "Amount vs customer's usual spend",
    "secs_since_prev": "Time since previous transaction",
    "first_time_merchant": "First time at this merchant",
    "first_time_category": "First time in this category",
}
_V2_EXPLAINER = None
_V2_EXPLAINER_ID: int | None = None


def _explain_v2(frame: pd.DataFrame, risk_score: float | None) -> list[dict[str, Any]]:
    global _V2_EXPLAINER, _V2_EXPLAINER_ID
    if _V2_EXPLAINER is None or _V2_EXPLAINER_ID != id(predict.V2_BOOSTER):
        _V2_EXPLAINER = shap.TreeExplainer(predict.V2_BOOSTER)
        _V2_EXPLAINER_ID = id(predict.V2_BOOSTER)
    row = np.asarray(_V2_EXPLAINER.shap_values(frame))[0].astype(float)
    if risk_score is not None and float(risk_score) > 50:
        row = np.maximum(0.0, row)
    grouped: OrderedDict[str, float] = OrderedDict()
    for name, val in zip(frame.columns, row):
        label = _V2_LABELS.get(name, name)
        grouped[label] = grouped.get(label, 0.0) + float(val)
    ranked = sorted(grouped.items(), key=lambda kv: abs(kv[1]), reverse=True)[:3]
    return [{"feature": k, "contribution": round(v, 6)} for k, v in ranked]


def build_prediction_input(
    amount: float,
    merchant: str,
    location: str = "",
    time_str: str = "",
    category: str = "",
    history: list[dict] | None = None,
) -> pd.DataFrame:
    if predict.v2_active():
        return predict.v2_feature_frame(amount, merchant, category, time_str, history)
    time_float = predict.time_to_seconds_since_midnight(time_str)
    v_features = predict.simulate_v_features(merchant, location)
    scaled_time, scaled_amount = predict._apply_scaler(time_float, float(amount), v_features)

    row_values = [scaled_time] + v_features.tolist() + [scaled_amount]
    return pd.DataFrame([row_values], columns=predict.FEATURE_COLUMNS)


def _resolve_feature_label(feature_name: str) -> str:
    return _FEATURE_LABELS.get(feature_name, _ANON_LABEL)


def _extract_shap_row(input_df: pd.DataFrame) -> np.ndarray:
    explainer = _get_explainer()
    shap_values = explainer.shap_values(input_df)

    if isinstance(shap_values, list):
        return np.asarray(shap_values[-1])[0]

    shap_array = np.asarray(shap_values)
    if shap_array.ndim == 3:
        return shap_array[-1][0]

    return shap_array[0]


def get_prediction_explanation(input_df: pd.DataFrame, risk_score: float | None = None) -> list[dict[str, Any]]:
    if not isinstance(input_df, pd.DataFrame):
        input_df = pd.DataFrame(input_df)

    from app.services.features import FEATURE_NAMES

    if list(input_df.columns) == FEATURE_NAMES and predict.v2_active():
        return _explain_v2(input_df.head(1), risk_score)

    missing = [feature for feature in predict.FEATURE_COLUMNS if feature not in input_df.columns]
    if missing:
        raise ValueError(f"input_df is missing required feature columns: {', '.join(missing)}")

    ordered_df = input_df.loc[:, predict.FEATURE_COLUMNS].head(1).copy()
    shap_row = _extract_shap_row(ordered_df)
    # If the model indicates a high-risk transaction, surface only the
    # positive SHAP contributions (those that *increase* risk). Otherwise
    # keep signed contributions so the UI can show risk-reducing factors.
    contributions = np.asarray(shap_row, dtype=float)
    if risk_score is not None and float(risk_score) > 50:
        contributions = np.maximum(0.0, contributions)

    grouped = OrderedDict()
    for feature_name, contribution in zip(predict.FEATURE_COLUMNS, contributions):
        label = _resolve_feature_label(feature_name)
        grouped[label] = grouped.get(label, 0.0) + float(contribution)

    ranked = sorted(grouped.items(), key=lambda item: abs(item[1]), reverse=True)[:3]
    return [
        {"feature": label, "contribution": round(float(contribution), 6)}
        for label, contribution in ranked
    ]
