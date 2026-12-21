"""
Regression gate for the Sparring Loop.

Once a hole is closed by an approved fix, a later model retrain must not quietly reopen it.
The standard fixes below are what the Defender proposes for the known holes; with them in
force, these attack keys must stay closed against SEED_FRAUDS. `ml/train.py --gate` and
`tests/test_sparring_regression.py` both run this check.
"""

from __future__ import annotations

from app.sparring import attacks as A
from app.sparring import engine
from app.sparring import rules_dsl as R

STANDARD_FIXES = [R.NormalizeKeywords()]
MUST_STAY_CLOSED = {"misspell", "combined", "structuring"}


def reopened_holes(review_threshold: int = 30) -> list[str]:
    """Attack keys in MUST_STAY_CLOSED that still bypass with the standard fixes applied."""
    holes, _, _ = engine.run_referee(A.SEED_FRAUDS, list(STANDARD_FIXES), review_threshold)
    return sorted({h["key"] for h in holes} & MUST_STAY_CLOSED)
