"""Sparring Loop: attacker -> referee -> defender -> backtest -> human gate."""
import pytest
from fastapi.testclient import TestClient

import db as dbmod
from app.sparring import attacks, engine, rules_dsl
from main import app

client = TestClient(app)
PRO = "spar_pro"
FREE = "spar_free"


@pytest.fixture(scope="module", autouse=True)
def users():
    s = dbmod.SessionLocal()
    dbmod.create_user_if_not_exists(s, PRO, email="p@example.com", plan="PRO")
    dbmod.create_user_if_not_exists(s, FREE, email="f@example.com", plan="FREE")
    s.close()


def test_dsl_rejects_unbounded_or_unknown_rules():
    with pytest.raises(Exception):
        rules_dsl.parse_rule({"kind": "exec", "code": "import os"})
    with pytest.raises(Exception):
        rules_dsl.parse_rule({"kind": "velocity", "count_1h_gte": 0, "sum_1h_gte": 1, "min_score": 500})


def test_normalize_text_decodes_obfuscation():
    assert rules_dsl.normalize_text("Cryp7o Exchange") == "crypto exchange"
    assert "vpn" in rules_dsl.normalize_text("M0scow, Russ1a (V-P-N)")


def test_attacker_cannot_change_seed_amount_upward():
    seed = attacks.SEED_FRAUDS[0]
    for atk in attacks.build_attacks(seed, [{"split": 3, "amount_cap": 10**9, "hour": 99}]):
        assert sum(st["amount"] for st in atk["steps"]) <= seed["amount"] + 0.05 * len(atk["steps"])


def test_llm_spec_out_of_bounds_is_dropped():
    assert attacks._from_llm_spec(attacks.SEED_FRAUDS[0], {"split": 500}) == []
    assert attacks._from_llm_spec(attacks.SEED_FRAUDS[0], {"split": "x"}) == []


def test_referee_rediscovers_misspelling_bypass_and_fix_closes_it():
    holes, evidence, total = engine.run_referee(attacks.SEED_FRAUDS, [], 30)
    assert "misspell" in {h["key"] for h in holes} and total > 0
    benign = engine.load_benign_cases()
    proposals = engine.propose_fixes(holes, evidence, [], 30, benign)
    fix = next(p for p in proposals if p["hole_key"] == "misspell")
    assert fix["rule"]["kind"] == "normalize_keywords"
    assert fix["backtest"]["extra_hold_rate"] <= engine.FALSE_HOLD_BUDGET

    # regression: with the fix applied, the misspell hole is gone for good
    rule = rules_dsl.parse_rule(fix["rule"])
    holes_after, _, _ = engine.run_referee(attacks.SEED_FRAUDS, [rule], 30)
    assert "misspell" not in {h["key"] for h in holes_after}


def test_sparring_requires_pro():
    assert client.post(f"/api/v1/sparring/run?user_id={FREE}").status_code == 403


def test_full_flow_approve_then_analyze_blocks_obfuscated_fraud():
    payload = {
        "amount": 4850, "merchant": "Cryp7o Exchange", "location": "M0scow, Russ1a (V-P-N)",
        "time": "2026-03-22 03:00", "user_id": PRO, "category": "misc_net",
    }
    before = client.post("/api/v1/analyze", json=payload).json()
    assert before["status"] == "APPROVED"  # the hole is real

    run = client.post(f"/api/v1/sparring/run?user_id={PRO}")
    assert run.status_code == 200, run.text
    state = client.get(f"/api/v1/sparring/{PRO}").json()
    assert state["holes"] and state["proposals"]
    fix = next(p for p in state["proposals"] if p["hole_key"] == "misspell")

    # shadow mode: logged but not enforced
    assert client.post(f"/api/v1/sparring/proposals/{fix['id']}/decision",
                       json={"user_id": PRO, "decision": "shadow"}).status_code == 200
    shadow = client.post("/api/v1/analyze", json=payload).json()
    assert shadow["status"] == "APPROVED" and shadow["shadow_rule_hits"]

    # another tenant cannot decide it
    assert client.post(f"/api/v1/sparring/proposals/{fix['id']}/decision",
                       json={"user_id": FREE, "decision": "approve"}).status_code == 403

    assert client.post(f"/api/v1/sparring/proposals/{fix['id']}/decision",
                       json={"user_id": PRO, "decision": "approve"}).status_code == 200
    after = client.post("/api/v1/analyze", json=payload).json()
    assert after["status"] != "APPROVED"
    assert any(h.startswith("tenant_rule:") for h in after["rule_hits"])

    # re-running keeps the approved rule and the misspell hole is closed
    client.post(f"/api/v1/sparring/run?user_id={PRO}")
    keys = {h["key"] for h in client.get(f"/api/v1/sparring/{PRO}").json()["holes"]}
    assert "misspell" not in keys
