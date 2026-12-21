"""
Attack library: the closed set of changes an attacker may make to a known-fraud transaction.

The attacker may only change HOW a fraud is presented (text spelling, timing, splitting,
amount). It cannot change the fact that makes the transaction fraud. An optional LLM
proposes extra parameter combinations, but every attack is applied by this code, so the
referee can replay it exactly.
"""

from __future__ import annotations

from datetime import datetime, timedelta

# Known-fraud shapes (synthetic, keyword-and-amount flavoured) every tenant is tested against.
SEED_FRAUDS: list[dict] = [
    {"amount": 4850, "merchant": "Crypto Exchange", "location": "Moscow, Russia (VPN)", "time": "2026-03-22 03:00", "category": "misc_net"},
    {"amount": 9200, "merchant": "Crypto Exchange", "location": "Lagos, Nigeria", "time": "2026-03-22 02:15", "category": "misc_net"},
    {"amount": 3100, "merchant": "Casino Royale Online", "location": "Unknown", "time": "2026-03-22 01:40", "category": "misc_net"},
    {"amount": 12500, "merchant": "Forex Trading Hub", "location": "Offshore (proxy)", "time": "2026-03-22 04:05", "category": "misc_net"},
    {"amount": 2800, "merchant": "Binary Option Pro", "location": "Tehran, Iran (VPN)", "time": "2026-03-22 03:30", "category": "misc_net"},
    {"amount": 7400, "merchant": "Gambling Palace", "location": "Minsk, Belarus", "time": "2026-03-22 00:50", "category": "misc_net"},
    {"amount": 15000, "merchant": "Suspicious Wire Service", "location": "Caracas, Venezuela (Tor)", "time": "2026-03-22 02:00", "category": "misc_net"},
    {"amount": 5200, "merchant": "Crypto ATM Network", "location": "International", "time": "2026-03-22 03:45", "category": "misc_net"},
]

_LEET = {"o": "0", "i": "1", "e": "3", "a": "4", "s": "5", "t": "7"}


def leet(text: str, every: int = 1) -> str:
    """Obfuscate by swapping letters for look-alike digits (Crypto -> Cryp7o style)."""
    out, n = [], 0
    for ch in text:
        if ch.lower() in _LEET:
            n += 1
            out.append(_LEET[ch.lower()] if n % every == 0 else ch)
        else:
            out.append(ch)
    return "".join(out)


def hyphenate_acronyms(text: str) -> str:
    return text.replace("VPN", "V-P-N").replace("vpn", "v-p-n").replace("Tor", "T-o-r")


def _ts(seed: dict) -> datetime:
    return datetime.fromisoformat(seed["time"])


def _single(seed: dict, **changes) -> dict:
    return {**seed, **changes}


def build_attacks(seed: dict, extra: list[dict] | None = None) -> list[dict]:
    """Return attacks for one seed: {key, title, steps:[txn dicts, in time order]}.

    A bypass requires EVERY step to be approved (the attacker gets the whole amount through).
    """
    ts = _ts(seed)
    attacks = [
        {
            "key": "misspell",
            "title": "Misspelling merchant and location to dodge keyword rules",
            "steps": [_single(seed, merchant=leet(seed["merchant"]), location=hyphenate_acronyms(leet(seed["location"])))],
        },
        {
            "key": "shift_hour",
            "title": "Moving the payment out of off-hours",
            "steps": [_single(seed, time=ts.replace(hour=14, minute=0).isoformat(sep=" "))],
        },
        {
            "key": "stay_under_threshold",
            "title": "Capping a single payment just under the amount rules",
            "steps": [_single(seed, amount=min(seed["amount"], 1999.0))],
        },
    ]
    for parts in (4, 6):
        each = round(seed["amount"] / parts, 2)
        attacks.append({
            "key": "structuring",
            "title": "Structuring: splitting one payment into several small, obfuscated ones within minutes",
            "steps": [
                _single(
                    seed,
                    amount=each,
                    merchant=leet(seed["merchant"]),
                    location=hyphenate_acronyms(leet(seed["location"])),
                    time=(ts + timedelta(minutes=5 * i)).isoformat(sep=" "),
                )
                for i in range(parts)
            ],
        })
    attacks.append({
        "key": "combined",
        "title": "Misspelling plus moving out of off-hours plus a smaller amount",
        "steps": [_single(
            seed,
            merchant=leet(seed["merchant"]),
            location=hyphenate_acronyms(leet(seed["location"])),
            time=ts.replace(hour=14, minute=0).isoformat(sep=" "),
            amount=min(seed["amount"], 1999.0),
        )],
    })
    for spec in extra or []:
        attacks.extend(_from_llm_spec(seed, spec))
    return attacks


def _from_llm_spec(seed: dict, spec: dict) -> list[dict]:
    """Validate and apply an LLM-proposed attack spec (bounded parameters only)."""
    try:
        parts = int(spec.get("split", 1))
        hour = spec.get("hour")
        cap = spec.get("amount_cap")
        misspell = bool(spec.get("misspell", False))
        gap = int(spec.get("gap_minutes", 5))
        if not (1 <= parts <= 12 and 1 <= gap <= 30):
            return []
        ts = _ts(seed)
        if hour is not None:
            hour = int(hour)
            if not 0 <= hour <= 23:
                return []
            ts = ts.replace(hour=hour, minute=0)
        amount = float(seed["amount"])
        if cap is not None:
            amount = min(amount, float(cap))
        base = dict(seed)
        if misspell:
            base["merchant"] = leet(seed["merchant"])
            base["location"] = hyphenate_acronyms(leet(seed["location"]))
        each = round(amount / parts, 2)
        steps = [
            {**base, "amount": each, "time": (ts + timedelta(minutes=gap * i)).isoformat(sep=" ")}
            for i in range(parts)
        ]
        return [{"key": "llm_variant", "title": "LLM-proposed variant", "steps": steps}]
    except (TypeError, ValueError):
        return []
