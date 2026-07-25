-- FraudGuard AI — Snowflake schema for the CoCo agent pipeline.
-- Run once against a fresh Snowflake account/trial before installing the
-- coco/skills. Safe to re-run (CREATE ... IF NOT EXISTS throughout).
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
CREATE SNOWFLAKE.ML.ANOMALY_DETECTION IF NOT EXISTS FRAUDGUARD_ANOMALY_MODEL(
  INPUT_DATA        => TABLE(FRAUDGUARD.RAW.raw_transactions),
  SERIES_COLNAME     => 'user_id',
  TIMESTAMP_COLNAME  => 'ts',
  TARGET_COLNAME     => 'amount'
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
