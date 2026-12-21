"""
Train the v2 fraud model on the Sparkov simulated dataset (docs/AgenticAI.md, phase 1).

Usage (from repo root, with backend/.venv active):
    python ml/train.py --train ml/data/fraudTrain.csv --test ml/data/fraudTest.csv [--max-rows 300000]

Dataset: Kaggle "kartik2112/fraud-detection" (needs a free Kaggle login; not committed).
Features come from backend/app/services/features.py - the SAME function used at serving.
Outputs (backend/ml-models/): fraud_model_v2.json, calibrator.pkl, categories.json, metrics.json.
Sparkov is simulated: metrics show the pipeline works, not real-world catch rate.
"""
import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.metrics import average_precision_score  # noqa: E402
from xgboost import XGBClassifier  # noqa: E402

from app.services import features as F  # noqa: E402

HISTORY_CAP = 200


def load(path: str, max_rows: int | None) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["trans_date_trans_time"])
    df = df.sort_values("ts").reset_index(drop=True)
    if max_rows:
        df = df.tail(max_rows).reset_index(drop=True)
    return df


def featurize(df: pd.DataFrame, hist: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    hist = hist if hist is not None else defaultdict(lambda: deque(maxlen=HISTORY_CAP))
    rows = []
    for r in df.itertuples(index=False):
        txn = {"amount": r.amt, "ts": r.ts.to_pydatetime(), "merchant": r.merchant, "category": r.category}
        rows.append(F.to_row(F.build_features(txn, list(hist[r.cc_num]))))
        hist[r.cc_num].append(txn)
    return np.array(rows, dtype=float), df["is_fraud"].to_numpy()


def recall_at_review_rate(y, p, rate=0.01):
    k = max(1, int(len(p) * rate))
    top = np.argsort(-p)[:k]
    return float(y[top].sum() / max(1, y.sum()))


def legacy_scores(te: pd.DataFrame, idx: np.ndarray) -> np.ndarray:
    """Score rows with the CURRENT production pipeline: max(ML on hashed features, keyword rules)."""
    import predict

    predict.load_models()
    out = []
    for r in te.iloc[idx].itertuples(index=False):
        loc = f"{r.city}, {r.state}"
        out.append(predict.predict_fraud_detail(float(r.amt), str(r.merchant), loc, str(r.ts))["risk_score"] / 100.0)
    return np.array(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--max-rows", type=int, default=None)
    ap.add_argument("--gate", action="store_true", help="fail if the new model reopens a closed Sparring hole")
    a = ap.parse_args()

    tr, te = load(a.train, a.max_rows), load(a.test, None)
    codes = F.set_category_codes(pd.concat([tr["category"], te["category"]]))

    hist: dict = defaultdict(lambda: deque(maxlen=HISTORY_CAP))
    split = int(len(tr) * 0.85)  # time-ordered: calibrate on the LATER window
    Xa, ya = featurize(tr.iloc[:split], hist)
    Xc, yc = featurize(tr.iloc[split:], hist)
    Xt, yt = featurize(te, hist)  # test continues after train in time

    model = XGBClassifier(
        n_estimators=300, max_depth=6, learning_rate=0.08, subsample=0.8,
        colsample_bytree=0.8, eval_metric="aucpr", n_jobs=-1,
        scale_pos_weight=float((ya == 0).sum() / max(1, (ya == 1).sum())),
    )
    model.fit(Xa, ya)
    iso = IsotonicRegression(out_of_bounds="clip").fit(model.predict_proba(Xc)[:, 1], yc)
    pt = iso.predict(model.predict_proba(Xt)[:, 1])

    # Head-to-head on the SAME random test sample (legacy scoring is slow per row).
    rng = np.random.RandomState(0)
    idx = np.sort(rng.choice(len(yt), size=min(60000, len(yt)), replace=False))
    pl = legacy_scores(te, idx)
    metrics = {
        "v2": {
            "pr_auc": float(average_precision_score(yt[idx], pt[idx])),
            "recall_at_1pct_review": recall_at_review_rate(yt[idx], pt[idx], 0.01),
        },
        "legacy": {
            "pr_auc": float(average_precision_score(yt[idx], pl)),
            "recall_at_1pct_review": recall_at_review_rate(yt[idx], pl, 0.01),
        },
        "v2_full_test": {
            "pr_auc": float(average_precision_score(yt, pt)),
            "recall_at_1pct_review": recall_at_review_rate(yt, pt, 0.01),
        },
        "compare_rows": int(len(idx)), "compare_fraud": int(yt[idx].sum()),
        "test_rows": int(len(yt)), "test_fraud": int(yt.sum()),
        "note": "Sparkov is simulated; not a real-world catch-rate claim.",
    }
    out = ROOT / "backend" / "ml-models"
    model.get_booster().save_model(str(out / "fraud_model_v2.json"))
    joblib.dump(iso, out / "calibrator.pkl")
    (out / "categories.json").write_text(json.dumps(codes))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))

    if a.gate:
        import predict
        from app.sparring.regression import reopened_holes

        predict.load_models()
        reopened = reopened_holes()
        if reopened:
            print(f"GATE FAILED: closed holes reopened: {reopened}")
            sys.exit(1)
        print("GATE OK: no closed Sparring holes reopened")


if __name__ == "__main__":
    main()
