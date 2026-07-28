---
name: decide-and-act
description: Triage scored transactions into auto-block, hold-for-review, or
  auto-clear actions based on combined_risk_score thresholds, and execute the
  corresponding Snowflake writes and alerts. Use after risk scoring completes.
---

# Decide and act

Input: a `run_id` from `$reason-fraud-risk`. Thresholds live in
`references/action_thresholds.md` — read them, don't hardcode numbers here.

For each row in `FRAUDGUARD.ANALYTICS.transaction_risk_scores` for this
`run_id`:

- **`combined_risk_score >= block_threshold` (default 0.85, auto-block)**:
  insert into `FRAUDGUARD.ACTIONS.quarantined_transactions` with the
  rationale from scoring. Run `scripts/send_alert.py` immediately for this
  transaction (don't batch — latency matters for a live block).
- **`review_threshold <= combined_risk_score < block_threshold` (default
  0.5-0.85, hold)**: insert into `FRAUDGUARD.ACTIONS.review_queue` with
  `status='pending'`. Send one batched notification for the run rather than
  one per row.
- **`combined_risk_score < review_threshold` (default <0.5, clear)**:
  insert into `FRAUDGUARD.ACTIONS.transaction_decisions` with
  `status='cleared'`. No alert — just the audit trail.

Then:

1. Update `pipeline_runs` for this `run_id`: `status='decided'`,
   `block_count`, `hold_count`, `clear_count`.
2. **Decision branch — escalation guard**: if
   `block_count / row_count > 0.30`, do not fire the per-row alerts from
   above yet. Instead send one escalation notice ("N% of this batch is
   auto-block — confirm before I fan out individual alerts, this could be a
   bad model run or a corrupted batch") and stop. This is deliberate: a
   flood of true alerts and a flood of false alerts from a broken run look
   identical to a downstream on-call human, so the agent should distinguish
   them itself rather than paging someone N times.
3. Hand off `run_id` to `$report-impact`.
