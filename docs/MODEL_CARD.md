# Model card: what FraudGuard scores with today

Last updated December 2026. This replaces an earlier card that described features (device fingerprints, engineered aggregates) the shipped system does not use.

## What ships
- **Model:** XGBoost classifier trained on the Kaggle/ULB credit-card dataset (`Time`, `V1..V28`, `Amount`), loaded from `backend/ml-models/fraud_model.pkl`.
- **Serving inputs:** the API receives merchant, location, time and amount, not ULB's PCA columns. `V1..V28` are therefore a deterministic hash of `merchant|location` (see `predict.simulate_v_features`). They carry no fraud signal about the merchant or place.
- **Rules:** a keyword/amount/off-hours rule score (`rule_hits` in the API response). The final score is `max(ml_score, rule_score)`. In practice the rules drive most decisions.
- **Scaler:** fit on `['Amount','Time']`. Serving now orders columns from the scaler's own `feature_names_in_` (a swapped order was fixed in December 2026; `tests/test_predict_parity.py` guards it).

## Known limits
- ULB metrics (PR-AUC ~0.83) do not transfer to this serving path.
- Keyword rules are bypassed by misspelling (`Cryp7o`, `M0scow`).
- SHAP factors for `V*` columns are shown as "Merchant/location profile (anonymised)" because those columns have no real meaning at serving time.
- No customer history, so no velocity or novelty signals yet.

## In progress
`backend/app/services/features.py` and `ml/train.py` implement a replacement trained on Sparkov (simulated data) with real, named features and calibration. It is not served until it beats the current pipeline on a time-held-out test. Sparkov results show the pipeline works; they are not a real-world catch-rate claim.

## Human oversight
The LLM Investigator (`/api/v1/transactions/{id}/investigate`) is advisory. It cannot approve or block anything, every claim must cite a recorded tool call, and failures leave the normal review queue untouched.
