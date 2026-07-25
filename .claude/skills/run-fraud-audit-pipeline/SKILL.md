---
name: run-fraud-audit-pipeline
description: Explain and/or exercise the FraudGuard CoCo CLI agent pipeline
  (ingest, reason, decide, act, report) in this repo — what to check before
  running it, how to run it, and how to verify results without a live
  Snowflake account. Use when the user asks to run, test, demo, or debug the
  fraud audit pipeline, the coco/ skills, or the /dashboard/agent-workflow page.
---

# Run the fraud audit pipeline

This repo's CoCo pipeline lives in `coco/` and is documented end-to-end in
`coco/README.md` — read that first for the real setup steps. This skill is
about orchestrating that from inside a Claude Code session in this repo.

## Before running against a live Snowflake account

1. Confirm `cortex --version` works and `/status` inside a `cortex` session
   shows an active connection (`coco/README.md` § one-time setup).
2. Confirm `coco/sql/001_schema.sql` has been applied — check for
   `FRAUDGUARD.ANALYTICS.pipeline_runs` existing before assuming the skills
   will work.
3. Confirm `coco/skills` is installed into CoCo (`Install the local skills
   at coco/skills` inside `cortex`, or check `cortex`'s skill list).
4. Confirm `FRAUDGUARD_API_URL` is set if `reason-fraud-risk` or
   `decide-and-act/scripts/send_alert.py` need to reach a running backend
   (`cd backend && uvicorn main:app --reload` for local).

## Running it

The single end-to-end command is:

```
$fraud-audit-pipeline audit scripts/fraud_test.csv
```

`scripts/fraud_test.csv` already exists in this repo as sample data. Watch
for the two deliberate stop points as you run it — they're not bugs:
- `ingest-transaction-batch` halts if >20% of rows are rejected.
- `decide-and-act` pauses for confirmation if >30% of a batch would be
  auto-blocked (the escalation guard in
  `coco/skills/decide-and-act/references/action_thresholds.md`).

## Verifying without a live Snowflake account

The backend's `agent_*` endpoints and the `/dashboard/agent-workflow` page
are built to degrade gracefully when Snowflake isn't configured — they
return `[]`/200, not an error (see `backend/tests/test_agent_endpoints.py`).
So you can validate the *code path* end-to-end without Snowflake:

```bash
cd backend && pytest tests/test_agent_endpoints.py -q
cd frontend && npx tsc --noEmit && npm run lint
```

If you need to sanity-check a skill's SQL without a Snowflake account,
paste the relevant statement from its `SKILL.md` into a linter or reason
through it against `coco/sql/001_schema.sql`'s column names — don't assume
it's correct just because it reads plausibly; column names between the
skill's prose and the schema file are the most common way these drift out
of sync when either one is edited alone.
