"""
Sparring Loop orchestrator (docs/AgenticAI.md, tier 3).

attacker (library + optional LLM variants) -> referee (plain code) -> defender
(candidate rules, optional LLM) -> backtest (plain code) -> human approval.

Key property: rules are score FLOORS, so a transaction's final score is
max(base_score, rule_floor). Base scores are computed once per case, and every
candidate rule is then evaluated cheaply and deterministically.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.services.features import parse_ts
from app.sparring import attacks as A
from app.sparring import rules_dsl as R

logger = logging.getLogger("fraudguard")

FALSE_HOLD_BUDGET = 0.01  # a fix may newly hold at most 1% of the benign sample
_BENIGN_PATH = Path(__file__).parent / "benign_seed.json"


# ---------------------------------------------------------------------------
# Scoring cases
# ---------------------------------------------------------------------------

class Case:
    """One scored step: base score is fixed; rules add a floor on top."""

    __slots__ = ("amount", "merchant", "location", "ts", "history", "base")

    def __init__(self, amount, merchant, location, ts, history, base):
        self.amount, self.merchant, self.location = amount, merchant, location
        self.ts, self.history, self.base = ts, history, base


def _base_score(step: dict, history: list[dict]) -> int:
    import predict

    return int(
        predict.predict_fraud_detail(
            float(step["amount"]), step["merchant"], step.get("location", ""), step["time"],
            category=step.get("category", ""), history=history,
        )["risk_score"]
    )


def _make_case(step: dict, history: list[dict]) -> Case:
    ts = parse_ts(step["time"])
    return Case(float(step["amount"]), step["merchant"], step.get("location", ""), ts, list(history), _base_score(step, history))


def final_score(case: Case, rules: list) -> int:
    import predict

    floor, _ = R.apply_rules(
        rules, amount=case.amount, merchant=case.merchant, location=case.location,
        ts=case.ts, history=case.history, heuristic_fn=predict._heuristic_score,
    )
    return max(case.base, floor)


def _history_entry(step: dict) -> dict:
    return {
        "amount": float(step["amount"]), "ts": parse_ts(step["time"]),
        "merchant": step["merchant"], "category": step.get("category"),
    }


def _chain(steps: list[dict]) -> list[Case]:
    cases, hist = [], []
    for st in steps:
        cases.append(_make_case(st, hist))
        hist.append(_history_entry(st))
    return cases


def load_benign_cases() -> list[Case]:
    rows = json.loads(_BENIGN_PATH.read_text())
    by_customer: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_customer[r["customer"]].append(r)
    cases: list[Case] = []
    for seq in by_customer.values():
        cases.extend(_chain(sorted(seq, key=lambda r: r["time"])))
    return cases


# ---------------------------------------------------------------------------
# Referee
# ---------------------------------------------------------------------------

def _bypassed(chain: list[Case], rules: list, review_threshold: int) -> bool:
    return all(final_score(c, rules) < review_threshold for c in chain)


def run_referee(seeds: list[dict], rules: list, review_threshold: int, extra_specs: list[dict] | None = None):
    """Return (holes, evidence, total_attempts); evidence keeps the bypassing chains for the defender."""
    stats: dict[str, dict] = {}
    evidence: dict[str, list[dict]] = defaultdict(list)
    total = 0
    for seed in seeds:
        if _bypassed([_make_case(seed, [])], rules, review_threshold):
            continue  # not caught today, so an attack on it proves nothing
        for atk in A.build_attacks(seed, extra_specs):
            chain = _chain(atk["steps"])
            st = stats.setdefault(atk["key"], {"title": atk["title"], "attempts": 0, "bypasses": 0, "exposure": 0.0, "example": None})
            st["attempts"] += 1
            total += 1
            if _bypassed(chain, rules, review_threshold):
                st["bypasses"] += 1
                st["exposure"] += float(seed["amount"])
                st["example"] = st["example"] or atk["steps"]
                evidence[atk["key"]].append({"chain": chain})
    holes = [{"key": k, **v} for k, v in stats.items() if v["bypasses"] > 0]
    holes.sort(key=lambda h: h["exposure"], reverse=True)
    return holes, evidence, total


# ---------------------------------------------------------------------------
# Defender candidates + backtest
# ---------------------------------------------------------------------------

def candidate_rules(hole_key: str, review_threshold: int) -> list[dict]:
    floor = max(review_threshold, 30)
    cands: list[dict] = []
    if hole_key in {"misspell", "combined", "structuring", "llm_variant"}:
        cands.append({"kind": "normalize_keywords"})
    if hole_key in {"structuring", "llm_variant"}:
        for count in (2, 3, 4):
            for total in (500, 1000, 1500, 2500):
                cands.append({"kind": "velocity", "count_1h_gte": count, "sum_1h_gte": total, "min_score": floor})
    if hole_key in {"stay_under_threshold", "combined", "llm_variant"}:
        for amt in (500, 1000, 1500):
            cands.append({"kind": "high_amount", "amount_gte": amt, "min_score": floor})
    if hole_key in {"shift_hour", "llm_variant"}:
        for amt in (500, 1000, 2000):
            cands.append({"kind": "high_amount", "amount_gte": amt, "min_score": floor})
    return cands


def backtest_rule(rule, chains: list[list[Case]], benign: list[Case], base_rules: list, review_threshold: int) -> dict:
    closed = sum(1 for ch in chains if not _bypassed(ch, base_rules + [rule], review_threshold))
    new_holds = sum(
        1 for c in benign
        if final_score(c, base_rules) < review_threshold <= final_score(c, base_rules + [rule])
    )
    return {
        "closed": closed,
        "of": len(chains),
        "extra_holds": new_holds,
        "benign_total": len(benign),
        "extra_hold_rate": round(new_holds / max(1, len(benign)), 4),
    }


def propose_fixes(holes, evidence, base_rules, review_threshold, benign, llm_rules=None):
    proposals = []
    for hole in holes:
        chains = [e["chain"] for e in evidence[hole["key"]]]
        raw = candidate_rules(hole["key"], review_threshold) + list((llm_rules or {}).get(hole["key"], []))
        scored = []
        for raw_rule in raw:
            try:
                rule = R.parse_rule(raw_rule)
            except Exception:
                continue
            bt = backtest_rule(rule, chains, benign, base_rules, review_threshold)
            if bt["closed"] > 0 and bt["extra_hold_rate"] <= FALSE_HOLD_BUDGET:
                scored.append((bt["closed"], -bt["extra_hold_rate"], rule, bt))
        if not scored:
            continue
        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
        _, _, rule, bt = scored[0]
        proposals.append({"hole_key": hole["key"], "rule": rule.model_dump(), "description": R.describe(rule), "backtest": bt})
    return proposals


# ---------------------------------------------------------------------------
# Optional LLM attacker / defender (best-effort; code validates everything)
# ---------------------------------------------------------------------------

def _llm_json(system: str, user: str) -> dict | None:
    from app.services import investigator as inv

    if not inv.is_configured():
        return None
    try:
        data = inv._chat({
            "model": inv.model_name(), "temperature": 0.4, "max_tokens": 500,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        })
        return inv._extract_json(data["choices"][0]["message"].get("content") or "")
    except Exception as exc:
        logger.warning("Sparring LLM call skipped: %s", exc)
        return None


def llm_attack_specs() -> list[dict]:
    out = _llm_json(
        "You are a red-team assistant testing a fraud scorer's own configuration. Reply ONLY with JSON: "
        '{"attacks":[{"split":1-12,"gap_minutes":1-30,"hour":0-23 or null,"amount_cap":number or null,"misspell":true|false}]} '
        "with at most 5 diverse attacks that make a known-fraud payment look ordinary. Parameters only.",
        "Propose attack parameter sets.",
    )
    specs = (out or {}).get("attacks")
    return [s for s in specs if isinstance(s, dict)][:5] if isinstance(specs, list) else []


def llm_defender_rules(holes: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for hole in holes[:4]:
        res = _llm_json(
            "You propose fraud rules in a closed JSON DSL. Reply ONLY with JSON {\"rules\":[...]} (max 3). Allowed kinds: "
            '{"kind":"normalize_keywords"}, {"kind":"velocity","count_1h_gte":2-50,"sum_1h_gte":number,"min_score":1-100}, '
            '{"kind":"high_amount","amount_gte":number,"min_score":1-100}, '
            '{"kind":"night_amount","amount_gte":number,"hour_from":0-23,"hour_to":1-24,"min_score":1-100}.',
            f"Hole: {hole['key']}. {hole['bypasses']} of {hole['attempts']} test frauds got through. Example payment count: {len(hole['example'] or [])}.",
        )
        rules = (res or {}).get("rules")
        if isinstance(rules, list):
            out[hole["key"]] = [r for r in rules if isinstance(r, dict)][:3]
    return out


# ---------------------------------------------------------------------------
# Orchestration (persists holes + proposals)
# ---------------------------------------------------------------------------

def tenant_fraud_seeds(db, user_id: str) -> list[dict]:
    """Analyst-labelled frauds from this tenant, in attack-seed shape."""
    import db as dbmod

    seeds = []
    rows = (
        db.query(dbmod.Transaction, dbmod.TransactionDetail, dbmod.Outcome)
        .join(dbmod.Outcome, dbmod.Outcome.tx_id == dbmod.Transaction.id)
        .outerjoin(dbmod.TransactionDetail, dbmod.TransactionDetail.tx_id == dbmod.Transaction.id)
        .filter(dbmod.Transaction.user_id == user_id, dbmod.Outcome.label == "fraud")
        .limit(20)
        .all()
    )
    locs = dbmod.get_transaction_locations(db, [str(t.id) for t, _, _ in rows])
    for tx, detail, _ in rows:
        if not detail or not detail.merchant:
            continue
        created = tx.created_at.replace(tzinfo=None) if tx.created_at else datetime.utcnow()
        seeds.append({
            "amount": float(tx.amount), "merchant": detail.merchant, "location": locs.get(str(tx.id), ""),
            "time": parse_ts(detail.txn_time, created).isoformat(sep=" "), "category": detail.category or "",
        })
    return seeds


def approved_rules(db, user_id: str) -> list:
    import db as dbmod

    rules = []
    for row in dbmod.list_rule_proposals(db, user_id, statuses=("approved",)):
        try:
            rules.append(R.parse_rule(json.loads(row.rule)))
        except Exception:
            continue
    return rules


def run_sparring(db, user_id: str, review_threshold: int = 30, use_llm: bool = True) -> dict:
    import db as dbmod

    rules = approved_rules(db, user_id)
    seeds = A.SEED_FRAUDS + tenant_fraud_seeds(db, user_id)
    extra = llm_attack_specs() if use_llm else []
    holes, evidence, attempts = run_referee(seeds, rules, review_threshold, extra)
    benign = load_benign_cases()
    llm_rules = llm_defender_rules(holes) if use_llm and holes else {}
    proposals = propose_fixes(holes, evidence, rules, review_threshold, benign, llm_rules)
    dbmod.replace_sparring_results(db, user_id, holes, proposals)
    return {"holes": len(holes), "proposals": len(proposals), "attempts": attempts, "seeds": len(seeds)}


def run_nightly(session_factory) -> dict:
    """Re-run sparring for every tenant that has used it before (no LLM). Never raises."""
    import db as dbmod

    session = session_factory()
    summary = {"tenants": 0, "failed": 0}
    try:
        for user_id in dbmod.list_sparring_user_ids(session):
            summary["tenants"] += 1
            try:
                user = dbmod.get_user(session, user_id)
                if user is None or (user.plan or "FREE").upper() != "PRO":
                    continue
                row = (
                    session.query(dbmod.RulesEngineSettings)
                    .filter(dbmod.RulesEngineSettings.user_id == user_id)
                    .first()
                )
                review = int(row.review_threshold) if row else 30
                run_sparring(session, user_id, review_threshold=review, use_llm=False)
            except Exception as exc:
                session.rollback()
                summary["failed"] += 1
                logger.warning("Nightly sparring failed for %s: %s", user_id, exc)
    except Exception as exc:
        logger.warning("Nightly sparring aborted: %s", exc)
    finally:
        session.close()
    return summary
