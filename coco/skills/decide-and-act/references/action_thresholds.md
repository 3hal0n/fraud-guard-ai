# Action thresholds

Tune these per environment/demo — they're deliberately kept out of code so
they can change without touching a skill or the backend.

| Branch | Condition | Action |
|---|---|---|
| Auto-block | `combined_risk_score >= 0.85` | Quarantine + immediate per-transaction alert |
| Hold for review | `0.5 <= combined_risk_score < 0.85` | Review queue + one batched notification |
| Auto-clear | `combined_risk_score < 0.5` | Logged, no alert |

## Escalation guard

If more than **30%** of a batch lands in auto-block, treat the batch itself
as suspect (bad model run, corrupted CSV, a genuinely anomalous day) and
pause for confirmation instead of firing dozens of alerts automatically.

## Where these numbers came from

Loosely mirrors the existing Postgres-side rules engine defaults in
`backend/db.py`'s `RulesEngineSettings` (`review_threshold=30`,
`block_threshold=70` on a 0-100 scale — i.e. 0.30/0.70 here). The CoCo
pipeline runs slightly more conservative thresholds (0.5/0.85) since it acts
autonomously without a human approving each transaction inline, unlike the
existing `/api/v1/analyze` flow. Reconcile these two threshold sets if the
CoCo pipeline's `transaction_decisions`/`quarantined_transactions` output is
ever merged back into the same review surface a human uses for
`RulesEngineSettings`-driven decisions.
