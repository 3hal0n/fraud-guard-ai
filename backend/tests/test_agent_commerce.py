from datetime import datetime

from fastapi.testclient import TestClient

import db as dbmod
from app.services.agent_commerce import Initiator, evaluate
from main import app

client = TestClient(app)
TS = datetime(2026, 3, 22, 14, 0)


def test_human_has_no_flags():
    assert evaluate(Initiator(type="human"), amount=1e6, merchant="x", ts=TS) == (0, [])
    assert evaluate(None, amount=1e6, merchant="x", ts=TS) == (0, [])


def test_agent_flags():
    ini = Initiator(type="agent", agent_id="a1", mandate_limit=100, mandate_merchants=["Acme"],
                    mandate_expires="2026-01-01T00:00:00")
    floor, flags = evaluate(ini, amount=250, merchant="Other", ts=TS)
    assert set(flags) == {"agent_over_mandate_limit", "agent_merchant_not_in_mandate", "agent_mandate_expired"}
    assert floor == 80


def test_agent_within_mandate_is_clean_and_missing_mandate_is_flagged():
    ok = Initiator(type="agent", agent_id="a1", mandate_limit=500, mandate_merchants=["acme"])
    assert evaluate(ok, amount=40, merchant="Acme", ts=TS) == (0, [])
    assert evaluate(Initiator(type="agent", agent_id="a1"), amount=40, merchant="Acme", ts=TS)[1] == ["agent_without_mandate"]


def test_unreadable_expiry_is_not_a_valid_mandate():
    ini = Initiator(type="agent", mandate_limit=100, mandate_expires="not-a-date")
    assert "agent_mandate_expired" in evaluate(ini, amount=10, merchant="x", ts=TS)[1]


def test_analyze_flags_over_mandate_and_cross_customer_velocity():
    uid = "agent_user"
    s = dbmod.SessionLocal()
    dbmod.create_user_if_not_exists(s, uid, email="a@example.com", plan="PRO")
    s.close()
    base = {"amount": 40, "merchant": "Acme", "location": "London", "time": "2026-03-22 14:00",
            "user_id": uid, "category": "shopping_net"}

    over = client.post("/api/v1/analyze", json={**base, "amount": 900, "initiator": {
        "type": "agent", "agent_id": "bot1", "mandate_limit": 100}}).json()
    assert "agent_over_mandate_limit" in over["mandate_flags"]
    assert over["status"] == "BLOCK_TRANSACTION"

    last = None
    for i in range(6):
        last = client.post("/api/v1/analyze", json={**base, "customer_ref": f"c{i}", "initiator": {
            "type": "agent", "agent_id": "bot2", "mandate_limit": 500}}).json()
    assert "agent_cross_customer_velocity" in last["mandate_flags"]
    assert last["status"] != "APPROVED"

    human = client.post("/api/v1/analyze", json=base).json()
    assert human["mandate_flags"] == []
