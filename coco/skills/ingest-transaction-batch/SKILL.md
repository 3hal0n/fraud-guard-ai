---
name: ingest-transaction-batch
description: Stage a bulk CSV of transaction logs into Snowflake, validate schema
  and data quality, and route malformed rows to a rejects table. Use when the user
  asks to ingest, upload, or load a new transaction batch for fraud audit.
---

# Ingest transaction batch

Inputs: a local CSV path (e.g. `scripts/fraud_test.csv` in this repo) with
columns `user_id, amount, merchant, location, time`.

1. Generate a `run_id` (e.g. `RUN_<yyyymmddThhmmss>`) and insert a row into
   `FRAUDGUARD.ANALYTICS.pipeline_runs` with `status='ingesting'`,
   `source_file=<path>`.
2. Confirm the CSV has the required columns (`user_id`, `amount`, `merchant`
   at minimum). If any are missing, stop immediately and report which
   columns are missing — do not attempt a partial load.
3. `PUT file://<path> @FRAUDGUARD.RAW.TXN_STAGE AUTO_COMPRESS=TRUE OVERWRITE=TRUE`.
4. `COPY INTO FRAUDGUARD.RAW.raw_transactions (user_id, amount, merchant, location, ts, run_id)
   FROM (SELECT $1, $2, $3, $4, TRY_TO_TIMESTAMP_NTZ($5), '<run_id>' FROM @FRAUDGUARD.RAW.TXN_STAGE/<filename>)
   FILE_FORMAT=(TYPE=CSV SKIP_HEADER=1 FIELD_OPTIONALLY_ENCLOSED_BY='"')
   ON_ERROR='CONTINUE'`. Note the rows loaded / rows failed the COPY reports directly.
5. Run `scripts/validate_schema.py --run-id <run_id>` — it connects to
   Snowflake, quarantines null `user_id`/`amount`, non-positive `amount`,
   and duplicate `(user_id, ts, amount)` rows into `FRAUDGUARD.RAW.raw_rejects`,
   and prints a JSON summary: `{row_count, reject_count}`.
6. Update `pipeline_runs` for this `run_id`: `status='ingested'`, `row_count`,
   `reject_count`.
7. **Decision branch**: if `reject_count / row_count > 0.20`, set
   `status='failed'`, report why, and stop — do not hand off to
   `$reason-fraud-risk`. Otherwise report the counts and the `run_id` for
   the next skill.
