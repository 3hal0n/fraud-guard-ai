-- FraudGuard AI — Snowflake schema for the CoCo agent pipeline.
-- Run once against a fresh Snowflake account/trial before installing the
-- coco/skills, then load coco/seed/ before the first pipeline run — the ML
-- and Cortex Search reasoning lanes need real history/cases to be useful.
-- Safe to re-run: tables use IF NOT EXISTS, the anomaly model and search
-- service use OR REPLACE (their CREATE syntax doesn't support IF NOT EXISTS).
--
-- Naming mirrors the Postgres schema in backend/db.py: user_id here is the
-- same string id Clerk issues and that backend/db.py's User.id stores.

CREATE DATABASE IF NOT EXISTS FRAUDGUARD;
CREATE SCHEMA IF NOT EXISTS FRAUDGUARD.RAW;
CREATE SCHEMA IF NOT EXISTS FRAUDGUARD.ANALYTICS;
CREATE SCHEMA IF NOT EXISTS FRAUDGUARD.ACTIONS;

CREATE WAREHOUSE IF NOT EXISTS FRAUDGUARD_WH
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE;

CREATE STAGE IF NOT EXISTS FRAUDGUARD.RAW.TXN_STAGE;

-- ── Ingest ───────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS FRAUDGUARD.RAW.raw_transactions (
  txn_id    STRING DEFAULT UUID_STRING(),
  user_id   STRING,
  amount    NUMBER(12, 2),
  merchant  STRING,
  location  STRING,
  ts        TIMESTAMP_NTZ,
  run_id    STRING,
  loaded_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS FRAUDGUARD.RAW.raw_rejects (
  raw_row       VARIANT,
  reject_reason STRING,
  run_id        STRING,
  rejected_at   TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS FRAUDGUARD.ANALYTICS.pipeline_runs (
  run_id        STRING PRIMARY KEY,
  status        STRING,   -- ingested | scored | decided | reported | failed
  row_count     NUMBER DEFAULT 0,
  reject_count  NUMBER DEFAULT 0,
  block_count   NUMBER DEFAULT 0,
  hold_count    NUMBER DEFAULT 0,
  clear_count   NUMBER DEFAULT 0,
  source_file   STRING,
  started_at    TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
  finished_at   TIMESTAMP_NTZ
);

-- ── Enrich ───────────────────────────────────────────────────────────────
-- Derived "wallet" profile. No literal wallet table exists in the Postgres
-- schema (backend/db.py only has users + transactions) — this is that
-- history, computed from FRAUDGUARD.RAW.raw_transactions (or backfilled
-- from the Postgres transactions table on first run).

CREATE TABLE IF NOT EXISTS FRAUDGUARD.ANALYTICS.wallet_profile (
  user_id                 STRING PRIMARY KEY,
  avg_ticket_30d          NUMBER(12, 2),
  avg_ticket_90d          NUMBER(12, 2),
  txn_velocity_7d         NUMBER,
  distinct_merchants_90d  NUMBER,
  distinct_geos_90d       NUMBER,
  computed_at             TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- ── Reason ───────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS FRAUDGUARD.ANALYTICS.transaction_risk_scores (
  txn_id               STRING,
  user_id              STRING,
  combined_risk_score  FLOAT,
  ml_score             FLOAT,
  anomaly_flag         BOOLEAN,
  precedent_case_ids   ARRAY,
  rationale            STRING,
  run_id               STRING,
  scored_at            TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Statistical reasoning lane: real Snowflake ML, fit per-user on amount as
-- a time series. LABEL_COLNAME starts empty (unsupervised); backfill it
-- once review_queue verdicts accumulate to make this supervised over time.
-- NOTE: needs real per-user history to say anything meaningful — see
-- coco/seed/generate_seed_data.py before creating this against a fresh
-- account, or DETECT_ANOMALIES will run against near-empty series.
-- CREATE ... IF NOT EXISTS is not a documented option for this object type
-- (only OR REPLACE is) — use OR REPLACE and re-run after loading new seed
-- history rather than expecting this to no-op on a second run.
CREATE OR REPLACE SNOWFLAKE.ML.ANOMALY_DETECTION FRAUDGUARD_ANOMALY_MODEL(
  INPUT_DATA        => TABLE(FRAUDGUARD.RAW.raw_transactions),
  SERIES_COLNAME     => 'user_id',
  TIMESTAMP_COLNAME  => 'ts',
  TARGET_COLNAME     => 'amount'
);

-- Precedent (case-based) reasoning lane: a Cortex Search service over
-- confirmed-fraud case narratives. Seed data for this table lives in
-- coco/seed/generate_seed_data.py — this lane is NOT optional in
-- reason-fraud-risk/SKILL.md; load seed_fraud_cases.csv before running the
-- pipeline for a demo.
CREATE TABLE IF NOT EXISTS FRAUDGUARD.ANALYTICS.fraud_precedent_cases (
  case_id       STRING,
  narrative     STRING,   -- what happened, in plain language — this is the searched column
  merchant      STRING,
  amount        NUMBER(12, 2),
  location      STRING,
  confirmed_at  TIMESTAMP_NTZ
);

CREATE OR REPLACE CORTEX SEARCH SERVICE FRAUDGUARD.ANALYTICS.fraud_precedent_search
  ON narrative
  PRIMARY KEY (case_id)
  ATTRIBUTES case_id, merchant, location
  WAREHOUSE = FRAUDGUARD_WH
  TARGET_LAG = '1 hour'
AS (
  SELECT case_id, narrative, merchant, amount, location, confirmed_at
  FROM FRAUDGUARD.ANALYTICS.fraud_precedent_cases
);

-- ── Decide & Act ─────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS FRAUDGUARD.ACTIONS.quarantined_transactions (
  txn_id          STRING,
  user_id         STRING,
  amount          NUMBER(12, 2),
  rationale       STRING,
  run_id          STRING,
  quarantined_at  TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS FRAUDGUARD.ACTIONS.review_queue (
  txn_id               STRING,
  user_id              STRING,
  combined_risk_score  FLOAT,
  status               STRING DEFAULT 'pending', -- pending | confirmed_fraud | false_positive
  reviewer_verdict     STRING,
  run_id               STRING,
  created_at           TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
  resolved_at          TIMESTAMP_NTZ
);

CREATE TABLE IF NOT EXISTS FRAUDGUARD.ACTIONS.transaction_decisions (
  txn_id      STRING,
  user_id     STRING,
  status      STRING, -- cleared
  run_id      STRING,
  decided_at  TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- ── Learn & Report ───────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS FRAUDGUARD.ANALYTICS.roi_ledger (
  run_id                  STRING PRIMARY KEY,
  dollars_blocked         NUMBER(14, 2),
  dollars_held            NUMBER(14, 2),
  analyst_minutes_saved   NUMBER,
  false_positive_rate     FLOAT,
  summary                 STRING,
  reported_at             TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);
