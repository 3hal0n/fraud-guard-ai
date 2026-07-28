---
name: reason-fraud-risk
description: Score an ingested transaction batch for fraud risk by combining
  Snowflake ML anomaly detection, Cortex Search precedent matching, and the
  existing FraudGuard XGBoost/SHAP model into one explained confidence score.
  Use after a batch has been ingested and needs risk scoring.
---

# Reason: fraud risk scoring

Input: a `run_id` from `$ingest-transaction-batch`.

1. Refresh `FRAUDGUARD.ANALYTICS.wallet_profile` for every `user_id` present
   in this run, from `FRAUDGUARD.RAW.raw_transactions` history:
   `avg_ticket_30d`, `avg_ticket_90d`, `txn_velocity_7d`,
   `distinct_merchants_90d`, `distinct_geos_90d`. Upsert (`MERGE`), don't
   append.
2. **Statistical lane** — call
   `FRAUDGUARD_ANOMALY_MODEL!DETECT_ANOMALIES(
     INPUT_DATA => TABLE(SELECT user_id, ts, amount FROM FRAUDGUARD.RAW.raw_transactions WHERE run_id = '<run_id>'),
     SERIES_COLNAME => 'user_id', TIMESTAMP_COLNAME => 'ts', TARGET_COLNAME => 'amount'
   )` and keep `is_anomaly` / `distance` per transaction.
3. **Precedent lane** — this is a required lane, not optional (the service
   and its seed data are provisioned by `coco/sql/001_schema.sql` +
   `coco/seed/`, not created on the fly). For each transaction, query
   `FRAUDGUARD.ANALYTICS.fraud_precedent_search` with a natural-language
   query built from its merchant/amount/location:
   ```sql
   SELECT SNOWFLAKE.CORTEX.SEARCH_PREVIEW(
     'FRAUDGUARD.ANALYTICS.fraud_precedent_search',
     '{"query": "<merchant> <location> transaction of $<amount>", "columns": ["case_id", "narrative", "merchant", "location"], "limit": 3}'
   );
   ```
   Keep the top-3 `case_id`s and their similarity scores. If the search
   service genuinely returns nothing relevant (empty results, not an
   error), that's a legitimate "no precedent" outcome — say so in the
   rationale. Only skip the lane entirely (and say so) if the service call
   itself errors, e.g. it hasn't been provisioned yet in this account.
4. **ML lane** — reuse the existing FraudGuard scorer instead of
   reimplementing it: `POST {FRAUDGUARD_API_URL}/api/v1/analyze` per
   transaction (or `/api/v1/analyze/bulk-csv` for the whole batch), which
   returns `risk_score` (0-100) and `risk_factors` (SHAP-ranked).
5. **Synthesize** with Cortex `COMPLETE`: given the anomaly flag/distance,
   nearest precedents, ML score, and SHAP risk_factors for a transaction,
   produce `combined_risk_score` (0-1 float) and a 1-2 sentence rationale.
   See `references/risk_scoring_rubric.md` for how to weight lane
   disagreement — don't just average the lanes.
6. Insert one row per transaction into
   `FRAUDGUARD.ANALYTICS.transaction_risk_scores`.
7. Update `pipeline_runs.status = 'scored'` for this `run_id`, then report
   the score distribution (min/median/max, count above 0.5) and hand off to
   `$decide-and-act`.
