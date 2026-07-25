"""Tests for the CoCo agent-workflow read/alert endpoints.

No live Snowflake account is available in CI, so the GET endpoints are
expected to degrade gracefully (empty list, 200) exactly like the existing
DB-unavailable paths for /api/v1/transactions and /api/v1/telemetry.
"""
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_agent_runs_without_snowflake_configured():
    resp = client.get("/api/v1/agent/runs")
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


def test_agent_risk_breakdown_without_snowflake_configured():
    resp = client.get("/api/v1/agent/risk-breakdown")
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


def test_agent_roi_ledger_without_snowflake_configured():
    resp = client.get("/api/v1/agent/roi-ledger")
    assert resp.status_code == 200, resp.text
    assert resp.json() == []


def test_agent_alert_block():
    resp = client.post("/api/v1/agent/alert", json={
        "run_id": "RUN_TEST",
        "action": "block",
        "txn_id": "txn_1",
        "user_id": "user_1",
        "amount": 4200.0,
        "rationale": "test rationale",
    })
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body == {"received": True, "action": "block", "run_id": "RUN_TEST"}


def test_agent_alert_hold_summary():
    resp = client.post("/api/v1/agent/alert", json={
        "run_id": "RUN_TEST",
        "action": "hold_summary",
        "count": 7,
        "dollars": 12500.0,
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["action"] == "hold_summary"
