"""
Tiny, closed rule DSL for tenant rules proposed by the Defender (docs/AgenticAI.md, tier 3).

Rules are DATA, never code: each is one of a few kinds with bounded numeric fields,
validated by pydantic. A rule can only RAISE a transaction's risk score to `min_score`
(a floor); it can never lower one or approve anything.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter

_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})


def normalize_text(value: str) -> str:
    """Undo common obfuscation: leetspeak digits and single-letter separators (V-P-N -> vpn)."""
    text = (value or "").lower().translate(_LEET)
    text = re.sub(r"[-_.]+(?=[a-z]\b)", "", text) if re.search(r"\b[a-z][-_.][a-z]", text) else text
    return text.strip()


class NormalizeKeywords(BaseModel):
    kind: Literal["normalize_keywords"] = "normalize_keywords"


class Velocity(BaseModel):
    kind: Literal["velocity"] = "velocity"
    count_1h_gte: int = Field(ge=2, le=50)
    sum_1h_gte: float = Field(ge=0, le=10_000_000)
    min_score: int = Field(ge=1, le=100, default=40)


class HighAmount(BaseModel):
    kind: Literal["high_amount"] = "high_amount"
    amount_gte: float = Field(ge=100, le=10_000_000)
    min_score: int = Field(ge=1, le=100, default=40)


class NightAmount(BaseModel):
    kind: Literal["night_amount"] = "night_amount"
    amount_gte: float = Field(ge=50, le=10_000_000)
    hour_from: int = Field(ge=0, le=23, default=0)
    hour_to: int = Field(ge=1, le=24, default=5)
    min_score: int = Field(ge=1, le=100, default=40)


Rule = Annotated[Union[NormalizeKeywords, Velocity, HighAmount, NightAmount], Field(discriminator="kind")]
_ADAPTER = TypeAdapter(Rule)


def parse_rule(raw: dict) -> BaseModel:
    return _ADAPTER.validate_python(raw)


def describe(rule: BaseModel) -> str:
    if isinstance(rule, NormalizeKeywords):
        return "Decode obfuscated merchant/location text (e.g. Cryp7o, V-P-N) before keyword checks"
    if isinstance(rule, Velocity):
        return f"Hold when count_1h >= {rule.count_1h_gte} AND sum_1h > {rule.sum_1h_gte:g} (score floor {rule.min_score})"
    if isinstance(rule, HighAmount):
        return f"Hold when amount >= {rule.amount_gte:g} (score floor {rule.min_score})"
    if isinstance(rule, NightAmount):
        return f"Hold when amount >= {rule.amount_gte:g} between {rule.hour_from:02d}:00 and {rule.hour_to:02d}:00 (score floor {rule.min_score})"
    return rule.kind


def apply_rules(rules: list[BaseModel], *, amount: float, merchant: str, location: str, ts: datetime,
                history: list[dict] | None, heuristic_fn) -> tuple[int, list[str]]:
    """Return (score_floor, hit_names). `heuristic_fn(amount, merchant, location, time_str)` -> int."""
    floor, hits = 0, []
    history = history or []
    for rule in rules:
        if isinstance(rule, NormalizeKeywords):
            score = heuristic_fn(amount, normalize_text(merchant), normalize_text(location), ts.isoformat(sep=" "))
            if score > 0:
                floor, hits = max(floor, score), hits + ["tenant_rule:normalize_keywords"]
        elif isinstance(rule, Velocity):
            recent = [h for h in history if timedelta(0) <= ts - h["ts"] <= timedelta(hours=1)]
            count = len(recent) + 1
            total = sum(h["amount"] for h in recent) + amount
            if count >= rule.count_1h_gte and total > rule.sum_1h_gte:
                floor, hits = max(floor, rule.min_score), hits + ["tenant_rule:velocity"]
        elif isinstance(rule, HighAmount):
            if amount >= rule.amount_gte:
                floor, hits = max(floor, rule.min_score), hits + ["tenant_rule:high_amount"]
        elif isinstance(rule, NightAmount):
            if amount >= rule.amount_gte and rule.hour_from <= ts.hour < rule.hour_to:
                floor, hits = max(floor, rule.min_score), hits + ["tenant_rule:night_amount"]
    return floor, hits
