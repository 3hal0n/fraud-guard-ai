"""Thin read client for the Snowflake tables the CoCo agent pipeline writes
to (see coco/sql/001_schema.sql). This backend never drives the pipeline —
CoCo CLI does, headlessly or interactively — it only reads results for the
dashboard, so this module is intentionally read-oriented.

Mirrors the lazy-import pattern used for Stripe in main.py (`_get_stripe_client`)
so importing this module never fails when snowflake-connector-python isn't
installed (e.g. in the test environment); callers get a clear error instead.
"""
from __future__ import annotations

import importlib
import os
from typing import Any


class SnowflakeNotConfigured(RuntimeError):
    pass


def _connect():
    try:
        connector = importlib.import_module("snowflake.connector")
    except ModuleNotFoundError as exc:
        raise SnowflakeNotConfigured("snowflake-connector-python is not installed") from exc

    account = os.environ.get("SNOWFLAKE_ACCOUNT")
    user = os.environ.get("SNOWFLAKE_USER")
    if not account or not user:
        raise SnowflakeNotConfigured("SNOWFLAKE_ACCOUNT / SNOWFLAKE_USER are not set")

    return connector.connect(
        account=account,
        user=user,
        password=os.environ.get("SNOWFLAKE_PASSWORD"),
        private_key_file=os.environ.get("SNOWFLAKE_PRIVATE_KEY_FILE"),
        role=os.environ.get("SNOWFLAKE_ROLE", "FRAUDGUARD_SVC"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "FRAUDGUARD_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "FRAUDGUARD"),
        schema=os.environ.get("SNOWFLAKE_SCHEMA", "ANALYTICS"),
    )


def query(sql: str, params: tuple | None = None) -> list[dict[str, Any]]:
    """Run a read-only query and return rows as plain dicts.

    Opens and closes a connection per call — fine for the low-frequency
    dashboard reads this backs; switch to a pooled/cached connection if
    these endpoints ever see meaningful traffic.
    """
    conn = _connect()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        columns = [col[0].lower() for col in cur.description]
        return [dict(zip(columns, row)) for row in cur.fetchall()]
    finally:
        conn.close()
