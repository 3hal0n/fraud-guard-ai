"""
Agent-initiated payments (docs/AgenticAI.md, phase 4).

When a payment is made BY an AI agent on a person's behalf (Visa TAP, Mastercard Agent Pay,
Google AP2 style mandates), the fraud question includes "was this agent allowed to buy this?".
This module turns the integrator-supplied mandate into explicit flags and score floors.
It only ever raises a score; it never approves anything.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Initiator(BaseModel):
    type: Literal["human", "agent"] = "human"
    agent_id: str | None = Field(default=None, max_length=128)
    mandate_limit: float | None = Field(default=None, ge=0)
    mandate_merchants: list[str] | None = Field(default=None, max_length=100)
    mandate_expires: str | None = None  # ISO datetime


# flag -> score floor
FLOORS = {
    "agent_without_mandate": 40,
    "agent_over_mandate_limit": 80,
    "agent_merchant_not_in_mandate": 70,
    "agent_mandate_expired": 80,
    "agent_cross_customer_velocity": 50,
}
CROSS_CUSTOMER_THRESHOLD = 5  # distinct customers served by one agent within an hour


def evaluate(
    initiator: Initiator | None,
    *,
    amount: float,
    merchant: str,
    ts: datetime,
    customers_last_hour: int = 0,
) -> tuple[int, list[str]]:
    """Return (score_floor, flags). Human-initiated payments return (0, [])."""
    if initiator is None or initiator.type != "agent":
        return 0, []

    flags: list[str] = []
    if initiator.mandate_limit is None and not initiator.mandate_merchants and not initiator.mandate_expires:
        flags.append("agent_without_mandate")
    if initiator.mandate_limit is not None and amount > initiator.mandate_limit:
        flags.append("agent_over_mandate_limit")
    if initiator.mandate_merchants:
        allowed = {m.strip().lower() for m in initiator.mandate_merchants}
        if merchant.strip().lower() not in allowed:
            flags.append("agent_merchant_not_in_mandate")
    if initiator.mandate_expires:
        try:
            if datetime.fromisoformat(initiator.mandate_expires).replace(tzinfo=None) < ts:
                flags.append("agent_mandate_expired")
        except ValueError:
            flags.append("agent_mandate_expired")  # an unreadable expiry is not a valid mandate
    if customers_last_hour >= CROSS_CUSTOMER_THRESHOLD:
        flags.append("agent_cross_customer_velocity")

    return max((FLOORS[f] for f in flags), default=0), flags
