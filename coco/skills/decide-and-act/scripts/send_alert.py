"""Fan an auto-block or batched hold decision out through the FraudGuard
backend's alert webhook (POST /api/v1/agent/alert), which handles the actual
Slack/email delivery — see backend/main.py.

Usage:
  python send_alert.py --run-id RUN_20260725T101500 --action block \
      --txn-id abc123 --user-id user_42 --amount 4200.00 \
      --rationale "3.2x this user's 90-day average ticket size; matches 2 prior confirmed cases"

  python send_alert.py --run-id RUN_20260725T101500 --action hold_summary \
      --count 7 --dollars 12500.00
"""
from __future__ import annotations

import argparse
import os
import sys

import httpx

DEFAULT_TIMEOUT = 10.0
MAX_ATTEMPTS = 3


def send(payload: dict) -> None:
    base_url = os.environ.get("FRAUDGUARD_API_URL", "http://127.0.0.1:8000").rstrip("/")
    url = f"{base_url}/api/v1/agent/alert"

    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = httpx.post(url, json=payload, timeout=DEFAULT_TIMEOUT)
            resp.raise_for_status()
            print(f"alert sent (attempt {attempt}): {resp.json()}")
            return
        except httpx.HTTPError as exc:
            last_error = exc

    print(f"failed to send alert after {MAX_ATTEMPTS} attempts: {last_error}", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--action", required=True, choices=["block", "hold_summary"])
    parser.add_argument("--txn-id")
    parser.add_argument("--user-id")
    parser.add_argument("--amount", type=float)
    parser.add_argument("--rationale")
    parser.add_argument("--count", type=int)
    parser.add_argument("--dollars", type=float)
    args = parser.parse_args()

    payload = {"run_id": args.run_id, "action": args.action}
    if args.action == "block":
        payload.update(
            txn_id=args.txn_id,
            user_id=args.user_id,
            amount=args.amount,
            rationale=args.rationale,
        )
    else:
        payload.update(count=args.count, dollars=args.dollars)

    send(payload)


if __name__ == "__main__":
    main()
