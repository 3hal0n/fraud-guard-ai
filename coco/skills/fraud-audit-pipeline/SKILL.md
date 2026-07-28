---
name: fraud-audit-pipeline
description: Run the complete FraudGuard fraud audit pipeline end-to-end for a
  CSV batch — ingest, reason, decide, act, and report — in one invocation. Use
  when the user asks to run a full fraud audit on a new file.
---

# Full pipeline

This is the single command that demonstrates the whole system:
`$fraud-audit-pipeline audit scripts/fraud_test.csv` (that sample file
already exists in this repo for exactly this purpose).

1. Run `$ingest-transaction-batch` with the given file path.
   - If it reports `status='failed'` (reject rate > 20%), stop here and
     relay why — do not proceed to scoring on a batch that's mostly
     garbage.
2. Run `$reason-fraud-risk` for the `run_id` from step 1.
3. Run `$decide-and-act` for the same `run_id`.
   - If it reports an escalation (auto-block rate > 30%), pause and ask the
     user to confirm before the per-transaction alerts fan out, instead of
     firing them unattended.
4. Run `$report-impact` for the same `run_id`.
5. Print a final summary: `run_id`, rows processed, reject count, decision
   breakdown (block/hold/clear), dollar impact, and a pointer to
   `/dashboard/agent-workflow` in the FraudGuard web app for the visual
   version of this run.

Treat each numbered step as a checkpoint, not a black box — if any step
errors, stop and report the error with the `run_id` rather than silently
continuing to the next step with partial data.
