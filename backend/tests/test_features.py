import math
from datetime import datetime, timedelta

from app.services import features as f


def _h(ts, amount=50.0, merchant="shop", category="retail"):
    return {"ts": ts, "amount": amount, "merchant": merchant, "category": category}


def test_no_history_gives_nan_history_features():
    out = f.build_features({"amount": 10, "ts": datetime(2026, 1, 1, 14), "merchant": "a", "category": "x"})
    assert set(out) == set(f.FEATURE_NAMES)
    assert math.isnan(out["count_1h"]) and math.isnan(out["first_time_merchant"])


def test_velocity_and_novelty():
    now = datetime(2026, 1, 1, 12, 0)
    hist = [_h(now - timedelta(minutes=5)), _h(now - timedelta(minutes=30)), _h(now - timedelta(hours=5))]
    out = f.build_features({"amount": 500, "ts": now, "merchant": "new", "category": "retail"}, hist)
    assert out["count_1h"] == 2 and out["count_24h"] == 3
    assert out["secs_since_prev"] == 300
    assert out["first_time_merchant"] == 1.0 and out["first_time_category"] == 0.0
    assert out["amount_vs_median_30d"] == 10.0


def test_future_history_is_ignored():
    now = datetime(2026, 1, 1, 12, 0)
    out = f.build_features({"amount": 5, "ts": now, "merchant": "a", "category": "x"}, [_h(now + timedelta(hours=1))])
    assert math.isnan(out["count_1h"])


def test_row_order_matches_names():
    out = f.build_features({"amount": 5, "ts": datetime(2026, 1, 1, 0), "merchant": "a", "category": "x"})
    assert len(f.to_row(out)) == len(f.FEATURE_NAMES)
