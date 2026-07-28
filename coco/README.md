# FraudGuard AI — CoCo CLI agent pipeline

Autonomous fraud-audit workflow for the Snowflake CoCo CLI Hackathon 2026,
built on top of the existing FraudGuard AI backend (`backend/`). This
directory is what CoCo CLI (Cortex Code) reads — the FastAPI/Next.js apps
are not required to run the pipeline itself, only to visualize its results
(`frontend/src/app/dashboard/agent-workflow`).

## Layout

```
coco/
  sql/001_schema.sql        # run once: Snowflake DB/schemas/tables/warehouse
  seed/generate_seed_data.py # synthetic per-user history + fraud precedent cases
  skills/
    ingest-transaction-batch/
    reason-fraud-risk/
    decide-and-act/
    report-impact/
    fraud-audit-pipeline/   # orchestrator — chains the four above
```

## One-time setup

```powershell
irm https://ai.snowflake.com/static/cc-scripts/install.ps1 | iex
cortex --version
cortex          # first run: interactive connection wizard, then /status to verify
```

Requires a Snowflake account with the `SNOWFLAKE.CORTEX_USER` role. Then run
`coco/sql/001_schema.sql` once (via `snow sql -f coco/sql/001_schema.sql` or
pasted into a `cortex` session) to create the database, schemas, tables,
warehouse, stage, and the `SNOWFLAKE.ML.ANOMALY_DETECTION` model and
`fraud_precedent_search` Cortex Search service.

**Load seed data before your first real pipeline run** — both reasoning
lanes need it to say anything meaningful. `scripts/fraud_test.csv` alone is
a snapshot, not the per-user time series `DETECT_ANOMALIES` needs, and
`fraud_precedent_cases` starts empty. `coco/seed/seed_transactions.csv` and
`coco/seed/seed_fraud_cases.csv` are already committed (deterministic output
of `generate_seed_data.py --seed 42`) — regenerate only if you want a
different size/shape:

```bash
python coco/seed/generate_seed_data.py --out-dir coco/seed
```

Then `PUT`/`COPY INTO` both CSVs — see the header comment in
`generate_seed_data.py` for the exact statements — into
`FRAUDGUARD.RAW.raw_transactions` (as `run_id = 'SEED'`) and
`FRAUDGUARD.ANALYTICS.fraud_precedent_cases` respectively, then re-run the
`CREATE OR REPLACE SNOWFLAKE.ML.ANOMALY_DETECTION` statement from
`001_schema.sql` so it fits against the newly-loaded history.

Install the skills into CoCo from inside a `cortex` session:

```
Install the local skills at coco/skills
```

## Environment variables

The skill scripts (`scripts/*.py`) and the FastAPI `agent_*` endpoints
share these:

| Variable | Used by | Notes |
|---|---|---|
| `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD` or `SNOWFLAKE_PRIVATE_KEY_FILE`, `SNOWFLAKE_ROLE`, `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA` | `ingest-transaction-batch/scripts/validate_schema.py`, `backend/app/services/snowflake_client.py` | headless credentials — separate from the interactive `cortex` connection a developer uses locally |
| `FRAUDGUARD_API_URL` | `reason-fraud-risk` (calls `/api/v1/analyze`), `decide-and-act/scripts/send_alert.py` | defaults to `http://127.0.0.1:8000` for local runs |

## Running the full pipeline

```
$fraud-audit-pipeline audit scripts/fraud_test.csv
```

This is the literal end-to-end demo command — see
`skills/fraud-audit-pipeline/SKILL.md`. It ingests, scores, decides, acts,
and reports, stopping at explicit checkpoints (bad batch, alert-flood
escalation) rather than plowing through errors silently.

## Why a derived `wallet_profile` table

The original idea assumed a literal "wallet" table linked to `users`. It
doesn't exist in `backend/db.py` — only `users` and `transactions` do.
`FRAUDGUARD.ANALYTICS.wallet_profile` (in `001_schema.sql`) is the derived
substitute: per-user spending baselines computed from transaction history,
refreshed by `reason-fraud-risk` each run. See the full architecture
rationale in the hackathon plan (shared separately) if you need the "why."
