"""
predict.py – ML inference bridge for FraudGuard AI.

Bridges the gap between the human-readable frontend payload
    { amount, merchant, location, time }
and the 30-feature XGBoost model trained on the Kaggle Credit Card Fraud
dataset (columns: Time, V1–V28, Amount).

Workflow
--------
1.  load_models()           – called once from the FastAPI lifespan startup hook.
2.  time_to_seconds()       – converts "2026-02-26 13:13" → seconds since midnight.
3.  simulate_v_features()   – deterministic, hash-seeded V1–V28 in [-2.0, 2.0].
4.  predict_fraud()         – assembles the 30-col DataFrame, scales, and infers.
"""

from __future__ import annotations

import hashlib
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger("fraudguard")

# ---------------------------------------------------------------------------
# Column order exactly matching the model's training data
# ---------------------------------------------------------------------------
FEATURE_COLUMNS: list[str] = ["Time"] + [f"V{i}" for i in range(1, 29)] + ["Amount"]

# ---------------------------------------------------------------------------
# Module-level singletons – populated once by load_models()
# ---------------------------------------------------------------------------
MODEL = None   # XGBoost (or any sklearn-compatible) classifier
SCALER = None  # sklearn StandardScaler (or similar)
_LOAD_ATTEMPTED = False

# v2 (Sparkov-trained, named features, calibrated). Optional: legacy is used if absent
# or if FRAUD_MODEL_VERSION=legacy.
V2_BOOSTER = None
V2_CALIBRATOR = None


def _extract_fraud_probability(model, probabilities: np.ndarray) -> float:
    """Extract P(fraud) from predict_proba output robustly.

    Some models expose class order as [0, 1], others [1, 0], and some may
    use string labels. We first resolve using model.classes_, then fall back
    to index 1 for backward compatibility.
    """
    classes = getattr(model, "classes_", None)

    if classes is not None and len(classes) == len(probabilities):
        # Prefer canonical binary labels first.
        for preferred in (1, "1", True, "true", "fraud", "risk"):
            for idx, label in enumerate(classes):
                if str(label).strip().lower() == str(preferred).strip().lower():
                    return float(probabilities[idx])

        # If we still cannot resolve labels, use the highest non-safe score.
        for idx, label in enumerate(classes):
            normalized = str(label).strip().lower()
            if normalized in {"0", "false", "safe", "legit", "legitimate", "non_fraud", "non-fraud"}:
                continue
            return float(probabilities[idx])

    # Fallback to historical behavior when class labels are unavailable.
    return float(probabilities[1]) if len(probabilities) > 1 else float(probabilities[0])


# ---------------------------------------------------------------------------
# Public: called once from FastAPI lifespan
# ---------------------------------------------------------------------------

def load_models() -> None:
    """Load .pkl artefacts into module-level singletons.

    Raises FileNotFoundError if either .pkl is missing so the application
    fails fast at startup rather than silently at request-time.
    """
    global MODEL, SCALER

    base = Path(__file__).parent / "ml-models"
    model_path = base / "fraud_model.pkl"
    scaler_path = base / "scaler.pkl"

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")
    if not scaler_path.exists():
        raise FileNotFoundError(f"Scaler not found: {scaler_path}")

    import joblib  # lazy import – not needed at module parse time

    MODEL = joblib.load(model_path)
    SCALER = joblib.load(scaler_path)

    _load_v2(base)

    logger.info(
        "ML artefacts loaded — model: %s | scaler n_features_in_: %s",
        type(MODEL).__name__,
        getattr(SCALER, "n_features_in_", "unknown"),
    )


def _load_v2(base: Path) -> None:
    """Best-effort load of the v2 artefacts; any problem leaves legacy in charge."""
    global V2_BOOSTER, V2_CALIBRATOR
    V2_BOOSTER = V2_CALIBRATOR = None
    if os.environ.get("FRAUD_MODEL_VERSION", "v2").lower() == "legacy":
        return
    model_path, cal_path, cats_path = (
        base / "fraud_model_v2.json", base / "calibrator.pkl", base / "categories.json",
    )
    if not (model_path.exists() and cal_path.exists() and cats_path.exists()):
        return
    try:
        import json

        import joblib
        import xgboost as xgb

        from app.services import features as F

        booster = xgb.Booster()
        booster.load_model(str(model_path))
        V2_CALIBRATOR = joblib.load(cal_path)
        V2_BOOSTER = booster
        F.set_category_codes(json.loads(cats_path.read_text()).keys())
        logger.info("v2 model loaded")
    except Exception as exc:
        V2_BOOSTER = V2_CALIBRATOR = None
        logger.warning("v2 model unavailable, using legacy: %s", exc)


def v2_active() -> bool:
    return V2_BOOSTER is not None and V2_CALIBRATOR is not None


def v2_feature_frame(amount: float, merchant: str, category: str, time_str: str, history: list[dict] | None):
    from app.services import features as F

    txn = {"amount": float(amount), "ts": F.parse_ts(time_str), "merchant": merchant, "category": category}
    feats = F.build_features(txn, history)
    return pd.DataFrame([F.to_row(feats)], columns=F.FEATURE_NAMES)


def _score_v2(frame: pd.DataFrame) -> int:
    import xgboost as xgb

    raw = float(V2_BOOSTER.predict(xgb.DMatrix(frame, feature_names=list(frame.columns)))[0])
    calibrated = float(V2_CALIBRATOR.predict([raw])[0])
    return max(0, min(100, round(calibrated * 100)))


# ---------------------------------------------------------------------------
# Helper: time string → seconds since midnight (the "Time" feature)
# ---------------------------------------------------------------------------

def time_to_seconds_since_midnight(time_str: Optional[str]) -> float:
    """Convert a human-readable time string to seconds since midnight.

    Accepted formats (examples):
      * "2026-02-26 13:13"    → 47580.0
      * "2026-02-26 13:13:45" → 47625.0
      * "13:13"               → 47580.0
      * None / ""             → 0.0
    """
    if not time_str:
        return 0.0

    # Try ISO-style datetime first (most common from frontend)
    try:
        dt = datetime.fromisoformat(time_str.strip())
        return float(dt.hour * 3600 + dt.minute * 60 + dt.second)
    except ValueError:
        pass

    # Fall back: extract the last whitespace-separated token as HH:MM[:SS]
    try:
        t_part = time_str.strip().split()[-1]
        segments = t_part.split(":")
        h = int(segments[0])
        m = int(segments[1]) if len(segments) > 1 else 0
        s = int(segments[2]) if len(segments) > 2 else 0
        return float(h * 3600 + m * 60 + s)
    except Exception:
        logger.warning("Could not parse time string %r – defaulting to 0.0", time_str)
        return 0.0


# ---------------------------------------------------------------------------
# Helper: deterministic V1–V28 simulation
# ---------------------------------------------------------------------------

def simulate_v_features(merchant: str, location: str) -> np.ndarray:
    """Generate a deterministic 28-element array of floats in [-2.0, 2.0].

    The same (merchant, location) pair always produces the same vector,
    mimicking stable PCA-projected features without a real PCA pipeline.

    Algorithm:
      1. Lowercase + strip both strings, join with "|".
      2. MD5-hash the UTF-8 bytes → 32-char hex digest.
      3. Interpret the full 128-bit digest as an integer, mod 2^32 for the seed.
      4. Seed NumPy's legacy RandomState and draw 28 uniform floats.
    """
    seed_str = f"{merchant.lower().strip()}|{location.lower().strip()}"
    hash_hex = hashlib.md5(seed_str.encode("utf-8")).hexdigest()
    seed = int(hash_hex, 16) % (2**32)   # keep within np.random.RandomState range
    rng = np.random.RandomState(seed)
    return rng.uniform(-2.0, 2.0, size=28)


# ---------------------------------------------------------------------------
# Internal: apply scaler defensively, handling different training configs
# ---------------------------------------------------------------------------

def _apply_scaler(
    time_float: float,
    amount: float,
    v_features: np.ndarray,
) -> tuple[float, float]:
    """Return (scaled_time, scaled_amount) using the loaded SCALER.

    Handles two common training configurations:
      • n_features_in_ == 2  →  scaler was fit on [Amount, Time] only.
      • n_features_in_ == 30 →  scaler was fit on the full 30-feature vector;
                                 pass all 30 and extract scaled Time / Amount.

    Falls back to raw unscaled values if transformation raises.
    """
    try:
        n = getattr(SCALER, "n_features_in_", 2)

        if n == 2:
            # The scaler was fit on ['Amount', 'Time'] (see ml/fraudguard.ipynb).
            # Order the input by the scaler's own column names so training and
            # serving can never drift apart again.
            names = [str(c) for c in getattr(SCALER, "feature_names_in_", ["Amount", "Time"])]
            values = {"Time": time_float, "Amount": float(amount)}
            arr = np.array([[values[c] for c in names]])
            scaled = SCALER.transform(arr)
            out = dict(zip(names, scaled[0]))
            return float(out["Time"]), float(out["Amount"])

        # n == 30: build full row and extract positions 0 (Time) and -1 (Amount)
        full_row = np.array([[time_float] + v_features.tolist() + [float(amount)]])
        scaled = SCALER.transform(full_row)
        return float(scaled[0, 0]), float(scaled[0, -1])

    except Exception as exc:
        logger.warning("SCALER.transform failed (%s) – using raw values", exc)
        return time_float, float(amount)


# ---------------------------------------------------------------------------
# Heuristic: rules-based scoring as a floor for the ML output
# ---------------------------------------------------------------------------

_HIGH_RISK_LOCATIONS = [
    "russia", "iran", "north korea", "nigeria", "belarus", "syria",
    "myanmar", "cuba", "venezuela", "offshore", "international",
    "unknown", "vpn", "proxy", "tor",
]

_HIGH_RISK_MERCHANTS = [
    "crypto", "casino", "gambling", "forex", "binary option",
    "suspicious", "unknown",
]


def _heuristic_hits(amount: float, merchant: str, location: str, time_str: str) -> list[tuple[str, int]]:
    """Return the (rule_name, points) pairs that fired for this input."""
    hits: list[tuple[str, int]] = []
    loc = location.lower().strip()
    merch = merchant.lower().strip()

    if any(kw in loc for kw in _HIGH_RISK_LOCATIONS):
        hits.append(("high_risk_location_keyword", 45))
    if any(kw in merch for kw in _HIGH_RISK_MERCHANTS):
        hits.append(("high_risk_merchant_keyword", 25))

    if amount > 100_000:
        hits.append(("amount_over_100k", 40))
    elif amount > 10_000:
        hits.append(("amount_over_10k", 25))
    elif amount > 2_000:
        hits.append(("amount_over_2k", 10))

    t = time_to_seconds_since_midnight(time_str)
    if 0 <= t < 18_000:   # 0 – 5 h
        hits.append(("off_hours_0_to_5", 10))
    return hits


def _heuristic_score(amount: float, merchant: str, location: str, time_str: str) -> int:
    """Rule-based risk score (0-100) grounded in the actual input values."""
    total = sum(p for _, p in _heuristic_hits(amount, merchant, location, time_str))
    return max(0, min(100, total))


# ---------------------------------------------------------------------------
# Public: main inference entry point
# ---------------------------------------------------------------------------

def predict_fraud(
    amount: float,
    merchant: str,
    location: str = "",
    time_str: str = "",
) -> tuple[int, bool]:
    """Run fraud inference; returns (risk_score, is_fraud). See predict_fraud_detail."""
    detail = predict_fraud_detail(amount, merchant, location, time_str)
    return detail["risk_score"], detail["is_fraud"]


def predict_fraud_detail(
    amount: float,
    merchant: str,
    location: str = "",
    time_str: str = "",
    category: str = "",
    history: list[dict] | None = None,
) -> dict:
    """Run fraud inference for a single transaction and report each signal.

    Returns {"risk_score", "is_fraud", "ml_score", "heuristic_score", "rule_hits"}.
    ml_score is None when the model is unavailable.

    Parameters
    ----------
    amount   : Transaction amount (e.g. 1250.00).
    merchant : Merchant name / category string (e.g. "Retail").
    location : Location string (e.g. "192.168.1.1" or "New York, NY").
    time_str : ISO-like datetime or time string (e.g. "2026-02-26 13:13").

    Returns
    -------
    (risk_score, is_fraud)
      risk_score : int in [0, 100] — probability of fraud × 100, clamped.
      is_fraud   : bool — True when fraud probability >= 0.50.

    If models are unavailable (e.g., CI test environment), this falls back
    to heuristic-only scoring so API tests can still validate endpoint behavior.
    """
    global _LOAD_ATTEMPTED

    if MODEL is None or SCALER is None:
        if not _LOAD_ATTEMPTED:
            _LOAD_ATTEMPTED = True
            try:
                load_models()
            except Exception as exc:
                logger.warning("ML models unavailable, using heuristic-only mode: %s", exc)

    if MODEL is None or SCALER is None:
        risk_score = _heuristic_score(float(amount), merchant, location, time_str)
        return {
            "risk_score": risk_score,
            "is_fraud": risk_score >= 50,
            "ml_score": None,
            "heuristic_score": risk_score,
            "rule_hits": [n for n, _ in _heuristic_hits(float(amount), merchant, location, time_str)],
        }

    if v2_active():
        try:
            ml_score = _score_v2(v2_feature_frame(amount, merchant, category or "", time_str, history))
            heuristic = _heuristic_score(float(amount), merchant, location, time_str)
            risk_score = max(ml_score, heuristic)
            return {
                "risk_score": risk_score,
                "is_fraud": risk_score >= 50,
                "ml_score": ml_score,
                "heuristic_score": heuristic,
                "rule_hits": [n for n, _ in _heuristic_hits(float(amount), merchant, location, time_str)],
                "model": "v2",
            }
        except Exception as exc:
            logger.warning("v2 scoring failed, falling back to legacy: %s", exc)

    # 1. Convert time string → seconds since midnight (the "Time" column)
    time_float = time_to_seconds_since_midnight(time_str)

    # 2. Simulate deterministic V1–V28 from merchant + location hash
    v_features = simulate_v_features(merchant, location)

    # 3. Scale Time and Amount using the loaded scaler
    scaled_time, scaled_amount = _apply_scaler(time_float, float(amount), v_features)

    # 4. Build 30-column DataFrame in exact training column order
    row_values = [scaled_time] + v_features.tolist() + [scaled_amount]
    df = pd.DataFrame([row_values], columns=FEATURE_COLUMNS)

    # 5. Inference: resolve fraud probability using model class labels.
    proba = MODEL.predict_proba(df)[0]
    fraud_prob = _extract_fraud_probability(MODEL, proba)
    ml_score = max(0, min(100, round(fraud_prob * 100)))

    # 6. Heuristic floor — ensures real-world suspicious inputs are never
    #    silently cleared by a model that was trained on PCA-obfuscated features.
    heuristic = _heuristic_score(float(amount), merchant, location, time_str)
    risk_score = max(ml_score, heuristic)
    is_fraud = risk_score >= 50

    logger.debug(
        "predict_fraud | amount=%.2f merchant=%r → ml=%d heuristic=%d final=%d",
        amount,
        merchant,
        ml_score,
        heuristic,
        risk_score,
    )

    return {
        "risk_score": risk_score,
        "is_fraud": is_fraud,
        "ml_score": ml_score,
        "heuristic_score": heuristic,
        "rule_hits": [n for n, _ in _heuristic_hits(float(amount), merchant, location, time_str)],
    }
