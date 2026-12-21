"""
Shared feature builder (docs/AgenticAI.md, phase 1).

ONE function builds model features for both training (ml/train.py) and serving,
so the training/serving skew class of bug (swapped scaler columns) cannot recur.

`history` is the customer's PRIOR transactions only (never the current one),
each a dict with keys: amount, ts (datetime), merchant, category. When no
history is available the history features are NaN, which XGBoost handles natively.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Iterable

FEATURE_NAMES: list[str] = [
    "log_amount",
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "category_code",
    "count_1h",
    "count_24h",
    "amount_vs_median_30d",
    "secs_since_prev",
    "first_time_merchant",
    "first_time_category",
]

NAN = float("nan")
_CATEGORY_CODES: dict[str, int] = {}


def category_code(category: str | None) -> int:
    """Stable hash-free code: unseen categories map to -1 (trees treat as 'other')."""
    if not category:
        return -1
    return _CATEGORY_CODES.get(category.strip().lower(), -1)


def set_category_codes(categories: Iterable[str]) -> dict[str, int]:
    """Called by training; the mapping is saved with the model and reloaded at serving."""
    _CATEGORY_CODES.clear()
    for i, c in enumerate(sorted({c.strip().lower() for c in categories if c})):
        _CATEGORY_CODES[c] = i
    return dict(_CATEGORY_CODES)


def build_features(txn: dict, history: list[dict] | None = None) -> dict[str, float]:
    """txn: {amount, ts: datetime, merchant, category}. Returns FEATURE_NAMES -> float."""
    amount = max(float(txn["amount"]), 0.0)
    ts: datetime = txn["ts"]
    hour = ts.hour + ts.minute / 60.0
    out: dict[str, float] = {
        "log_amount": math.log1p(amount),
        "hour_sin": math.sin(2 * math.pi * hour / 24.0),
        "hour_cos": math.cos(2 * math.pi * hour / 24.0),
        "day_of_week": float(ts.weekday()),
        "category_code": float(category_code(txn.get("category"))),
        "count_1h": NAN,
        "count_24h": NAN,
        "amount_vs_median_30d": NAN,
        "secs_since_prev": NAN,
        "first_time_merchant": NAN,
        "first_time_category": NAN,
    }
    if not history:
        return out

    prior = [h for h in history if h["ts"] <= ts]
    if not prior:
        return out

    out["count_1h"] = float(sum(1 for h in prior if ts - h["ts"] <= timedelta(hours=1)))
    out["count_24h"] = float(sum(1 for h in prior if ts - h["ts"] <= timedelta(hours=24)))

    recent = sorted(h["amount"] for h in prior if ts - h["ts"] <= timedelta(days=30))
    if recent:
        median = recent[len(recent) // 2]
        out["amount_vs_median_30d"] = amount / median if median > 0 else NAN

    out["secs_since_prev"] = float(min((ts - h["ts"]).total_seconds() for h in prior))

    merchant = (txn.get("merchant") or "").strip().lower()
    category = (txn.get("category") or "").strip().lower()
    out["first_time_merchant"] = 0.0 if any((h.get("merchant") or "").strip().lower() == merchant for h in prior) else 1.0
    out["first_time_category"] = 0.0 if any((h.get("category") or "").strip().lower() == category for h in prior) else 1.0
    return out


def parse_ts(value: str | None, fallback: datetime | None = None) -> datetime:
    """Parse the API's free-form time string; fall back to `fallback` or now (UTC, naive)."""
    if value:
        text = value.strip()
        try:
            return datetime.fromisoformat(text).replace(tzinfo=None)
        except ValueError:
            pass
    return fallback or datetime.utcnow()


def to_row(features: dict[str, float]) -> list[float]:
    return [features[name] for name in FEATURE_NAMES]
