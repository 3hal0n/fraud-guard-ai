# Model card: what FraudGuard scores with today

Last updated December 2026. This replaces an earlier card that described features (device fingerprints, engineered aggregates) the shipped system does not use.

## What ships
- **Model:** XGBoost classifier trained on the Kaggle/ULB credit-card dataset (`Time`, `V1..V28`, `Amount`), loaded from `backend/ml-models/fraud_model.pkl`.
- **Serving inputs:** the API receives merchant, location, time and amount, not ULB's PCA columns. `V1..V28` are therefore a deterministic hash of `merchant|location` (see `predict.simulate_v_features`). They carry no fraud signal about the merchant or place.
- **Rules:** a keyword/amount/off-hours rule score (`rule_hits` in the API response). The final score is `max(ml_score, rule_score)`. In practice the rules drive most decisions.
- **Legacy scaler:** fit on `['Amount','Time']`. Serving now orders columns from the scaler's own `feature_names_in_` (a swapped order was fixed in December 2026; `tests/test_predict_parity.py` guards it).

## Known limits
- ULB metrics (PR-AUC ~0.83) do not transfer to this serving path.
- Keyword rules are bypassed by misspelling (`Cryp7o`, `M0scow`).
- SHAP factors for `V*` columns are shown as "Merchant/location profile (anonymised)" because those columns have no real meaning at serving time.
- No customer history, so no velocity or novelty signals yet.

## v2 (served when its artefacts are present)
- **Model:** XGBoost on 11 named features from `backend/app/services/features.py` (log amount, hour, day, category, customer count in 1h/24h, amount vs the customer's 30-day median, seconds since previous, first-time merchant/category), isotonic-calibrated. Trained by `ml/train.py` on Sparkov (simulated data), time-ordered split. Set `FRAUD_MODEL_VERSION=legacy` to force the old model.
- **Head-to-head** on the same 60,000-row random sample of Sparkov's test file (231 frauds), see `backend/ml-models/metrics.json`:

| | PR-AUC | Recall at 1% review rate |
|---|---|---|
| v2 | 0.785 | 0.905 |
| legacy pipeline (ML on hashed features + rules) | 0.006 | 0.004 |

  Legacy was never trained on this data distribution, so this shows the old pipeline does not transfer, not that v2 would score 0.78 on your traffic. Sparkov is simulated; do not quote these as real-world catch rates.
- **Limits:** categories outside Sparkov's 14 (e.g. `retail`) map to an "other" code and can shift scores; history features need a `customer_ref`; no geography features (the API has no coordinates). Keyword rules still run alongside the model and still drive obvious cases.
- **Latency:** in-process p95 18.8 ms (`scripts/bench_latency.py`).

## Human oversight
The LLM Investigator (`/api/v1/transactions/{id}/investigate`) is advisory. It cannot approve or block anything, every claim must cite a recorded tool call, and failures leave the normal review queue untouched.

## Sparring Loop and agent payments
The Sparring Loop (PRO) attacks each tenant's own configuration with fixed, replayable attack transforms, then proposes rules in a closed DSL (score floors only). Rules are backtested against 720 benign transactions and only offered if they newly hold at most 1%. A person approves, rejects or shadows each rule. Agent-initiated payments (`initiator`) are checked against the supplied mandate and can only raise a score.
