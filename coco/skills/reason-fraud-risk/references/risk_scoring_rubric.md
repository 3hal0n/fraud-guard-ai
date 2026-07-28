# Risk scoring rubric

Reference for the Cortex `COMPLETE` synthesis step in `SKILL.md`. Keep this
out of the main skill body so it doesn't get re-read on every invocation —
load it only when actually synthesizing a score.

## Inputs per transaction

| Signal | Source | Range |
|---|---|---|
| `anomaly_flag`, `distance` | `SNOWFLAKE.ML.ANOMALY_DETECTION` | boolean, float |
| `nearest_precedents` | Cortex Search (optional) | 0-3 case ids + similarity |
| `ml_score` | existing FraudGuard XGBoost model | 0-100 |
| `risk_factors` | existing SHAP explainer | ranked list of feature/contribution |
| `wallet_profile` | `FRAUDGUARD.ANALYTICS.wallet_profile` | avg ticket, velocity, diversity |

## Weighting rule — don't average, escalate on disagreement

The lanes are deliberately independent (one statistical, one case-based, one
learned). If they agree, a simple blend is fine. If they *disagree*, that
disagreement is itself signal, not noise:

- `ml_score` low (<40) **but** `anomaly_flag = true` → treat as elevated
  (target ~0.6-0.7 combined), not averaged down. A transaction can look
  "normal" to a model trained on historical fraud patterns while still being
  a statistical outlier for *this specific user's* spending — that's exactly
  the case anomaly detection exists to catch.
- `ml_score` high (>70) **but** `anomaly_flag = false` → keep it high. The
  ML score already encodes patterns the anomaly model doesn't see
  (merchant/location/time features), don't let one negative lane veto it.
- Precedent matches (similarity > 0.85) on their own should raise the floor
  of `combined_risk_score` to at least 0.5, even if the other two lanes are
  quiet — "this matches 3 prior confirmed fraud cases" is strong evidence a
  pure statistical/ML lane can miss (e.g. a new fraud pattern that hasn't
  moved the aggregate stats yet).
- `wallet_profile` is context, not a fourth vote: use it to phrase the
  rationale (e.g. "3.2x this user's 90-day average ticket size"), not to
  shift the score directly — it's already implicitly captured by the
  anomaly model's per-user series.

## Output contract

```json
{
  "combined_risk_score": 0.0,
  "rationale": "one or two sentences citing the specific lanes that fired"
}
```

The rationale is what a human reviewer reads in `review_queue` — cite
concrete numbers ("$4,200 vs. this user's 90-day average of $180") rather
than restating the score.
