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


def build_prediction_input(
    amount: float,
    merchant: str,
    location: str = "",
    time_str: str = "",
) -> pd.DataFrame:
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
