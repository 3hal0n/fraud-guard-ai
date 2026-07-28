---
name: report-impact
description: Summarize a completed fraud audit run into dollar impact, decision
  breakdown, and false-positive trend, updating the ROI ledger and producing an
  executive summary. Use after decide-and-act completes, or on demand to report
  on historical runs.
---

# Report impact

Input: a `run_id` from `$decide-and-act` (or ask which run to report on for
an on-demand run).

1. Aggregate for this run from `FRAUDGUARD.ACTIONS.*`:
   - `dollars_blocked` — sum of `quarantined_transactions.amount`
   - `dollars_held` — sum of `review_queue.combined_risk_score`-matched txn
     amounts (join back to `transaction_risk_scores` for the amount)
   - `analyst_minutes_saved` — estimate as `clear_count * 3` minutes (a
     rough per-transaction manual-review baseline; adjust if you have a
     better number)
2. Compute rolling false-positive rate: join resolved
   `FRAUDGUARD.ACTIONS.review_queue` rows (`status IN ('confirmed_fraud',
   'false_positive')`) across all runs against their original
   `combined_risk_score`, and compute
   `false_positive_count / resolved_count` over the trailing 30 days.
   If nothing has been resolved yet, report `NULL` rather than `0` — an
   empty review queue is not the same as a 0% false-positive rate.
3. `MERGE` into `FRAUDGUARD.ANALYTICS.roi_ledger` keyed on `run_id`.
4. Use Cortex `COMPLETE` to draft a 3-4 sentence executive summary of this
   run (what came in, what got blocked/held/cleared, dollar impact, and the
   false-positive trend if available).
5. Store the summary text back on the `roi_ledger` row, then post it via
   `decide-and-act/scripts/send_alert.py --action hold_summary` (or a
   dedicated summary channel if configured).
6. Update `pipeline_runs.status = 'reported'`, `finished_at = CURRENT_TIMESTAMP()`.

## Closing the loop (run separately, not part of a single pipeline pass)

When a human resolves a `review_queue` row (`confirmed_fraud` or
`false_positive`), that verdict is exactly the `LABEL_COLNAME` data
`SNOWFLAKE.ML.ANOMALY_DETECTION` needs to move from unsupervised to
supervised. Periodically (e.g. weekly, or when invoked explicitly):

```sql
CREATE OR REPLACE SNOWFLAKE.ML.ANOMALY_DETECTION FRAUDGUARD_ANOMALY_MODEL(
  INPUT_DATA => TABLE(
    SELECT t.user_id, t.ts, t.amount, (r.status = 'confirmed_fraud') AS is_fraud
    FROM FRAUDGUARD.RAW.raw_transactions t
    LEFT JOIN FRAUDGUARD.ACTIONS.review_queue r USING (txn_id)
  ),
  SERIES_COLNAME => 'user_id', TIMESTAMP_COLNAME => 'ts',
  TARGET_COLNAME => 'amount', LABEL_COLNAME => 'is_fraud'
);
```

This is the "Learn" half of the workflow — say so explicitly when reporting,
since it's easy for this step to get skipped once the demo pressure is off.
