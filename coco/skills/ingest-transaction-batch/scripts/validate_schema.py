"""Post-COPY data-quality pass for a freshly ingested transaction batch.

Quarantines null user_id/amount, non-positive amounts, and duplicate
(user_id, ts, amount) rows from FRAUDGUARD.RAW.raw_transactions into
FRAUDGUARD.RAW.raw_rejects, then prints a one-line JSON summary that the
calling skill (and downstream skills) can parse.

Connection is read from the standard SNOWFLAKE_* environment variables so
the same script works from a developer's `cortex` session (sourced from
~/.snowflake/connections.toml by the CLI wizard) and from a headless CI run
where those variables are injected directly.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import snowflake.connector


REJECT_RULES = [
    ("user_id IS NULL", "missing user_id"),
    ("amount IS NULL", "missing amount"),
    ("amount <= 0", "non-positive amount"),
]


def get_connection() -> snowflake.connector.SnowflakeConnection:
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ.get("SNOWFLAKE_PASSWORD"),
        private_key_file=os.environ.get("SNOWFLAKE_PRIVATE_KEY_FILE"),
        role=os.environ.get("SNOWFLAKE_ROLE", "FRAUDGUARD_SVC"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "FRAUDGUARD_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "FRAUDGUARD"),
        schema=os.environ.get("SNOWFLAKE_SCHEMA", "RAW"),
    )


def quarantine_rule(cur, run_id: str, condition: str, reason: str) -> int:
    cur.execute(
        """
        INSERT INTO FRAUDGUARD.RAW.raw_rejects (raw_row, reject_reason, run_id)
        SELECT OBJECT_CONSTRUCT(*), %s, run_id
        FROM FRAUDGUARD.RAW.raw_transactions
        WHERE run_id = %s AND (%s)
        """,
        (reason, run_id, condition),
    )
    inserted = cur.rowcount or 0

    cur.execute(
        f"DELETE FROM FRAUDGUARD.RAW.raw_transactions WHERE run_id = %s AND ({condition})",
        (run_id,),
    )
    return inserted


def quarantine_duplicates(cur, run_id: str) -> int:
    cur.execute(
        """
        WITH ranked AS (
          SELECT txn_id,
                 ROW_NUMBER() OVER (PARTITION BY user_id, ts, amount ORDER BY loaded_at) AS rn
          FROM FRAUDGUARD.RAW.raw_transactions
          WHERE run_id = %s
        )
        INSERT INTO FRAUDGUARD.RAW.raw_rejects (raw_row, reject_reason, run_id)
        SELECT OBJECT_CONSTRUCT(*), 'duplicate (user_id, ts, amount)', run_id
        FROM FRAUDGUARD.RAW.raw_transactions
        WHERE run_id = %s
          AND txn_id IN (SELECT txn_id FROM ranked WHERE rn > 1)
        """,
        (run_id, run_id),
    )
    inserted = cur.rowcount or 0

    cur.execute(
        """
        DELETE FROM FRAUDGUARD.RAW.raw_transactions
        WHERE run_id = %s
          AND txn_id IN (
            SELECT txn_id FROM (
              SELECT txn_id,
                     ROW_NUMBER() OVER (PARTITION BY user_id, ts, amount ORDER BY loaded_at) AS rn
              FROM FRAUDGUARD.RAW.raw_transactions
              WHERE run_id = %s
            ) WHERE rn > 1
          )
        """,
        (run_id, run_id),
    )
    return inserted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()

    conn = get_connection()
    reject_count = 0
    try:
        cur = conn.cursor()
        for condition, reason in REJECT_RULES:
            reject_count += quarantine_rule(cur, args.run_id, condition, reason)
        reject_count += quarantine_duplicates(cur, args.run_id)

        cur.execute(
            "SELECT COUNT(*) FROM FRAUDGUARD.RAW.raw_transactions WHERE run_id = %s",
            (args.run_id,),
        )
        row_count = cur.fetchone()[0]

        cur.execute(
            """
            UPDATE FRAUDGUARD.ANALYTICS.pipeline_runs
            SET row_count = %s, reject_count = %s
            WHERE run_id = %s
            """,
            (row_count, reject_count, args.run_id),
        )
        conn.commit()
    finally:
        conn.close()

    print(json.dumps({"run_id": args.run_id, "row_count": row_count, "reject_count": reject_count}))


if __name__ == "__main__":
    try:
        main()
    except KeyError as exc:
        print(f"Missing required environment variable: {exc}", file=sys.stderr)
        sys.exit(1)
