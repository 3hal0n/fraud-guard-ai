"""Generate synthetic seed data for the CoCo pipeline's two data-hungry
reasoning lanes:

- seed_transactions.csv: ~75 days of per-user transaction history with a
  handful of injected anomalies, for FRAUDGUARD.RAW.raw_transactions.
  SNOWFLAKE.ML.ANOMALY_DETECTION needs a real time series per user to say
  anything meaningful — a handful of snapshot rows won't do.
- seed_fraud_cases.csv: curated "confirmed fraud" case narratives, for
  FRAUDGUARD.ANALYTICS.fraud_precedent_cases (the Cortex Search precedent
  lane). Deliberately shares vocabulary (merchant/location names) with the
  injected anomalies above so a precedent search on a seeded anomaly
  actually surfaces a relevant match during a demo, instead of nothing.

Stdlib only, deterministic (fixed seed) so re-runs produce identical output
and diffs are reviewable.

Usage:
  python generate_seed_data.py [--out-dir .] [--users 10] [--days 75] [--seed 42]

Then load into Snowflake, e.g.:
  PUT file://seed_transactions.csv @FRAUDGUARD.RAW.TXN_STAGE AUTO_COMPRESS=TRUE;
  COPY INTO FRAUDGUARD.RAW.raw_transactions (user_id, amount, merchant, location, ts, run_id)
    FROM (SELECT $1, $2, $3, $4, TRY_TO_TIMESTAMP_NTZ($5), 'SEED' FROM @FRAUDGUARD.RAW.TXN_STAGE/seed_transactions.csv.gz)
    FILE_FORMAT=(TYPE=CSV SKIP_HEADER=1 FIELD_OPTIONALLY_ENCLOSED_BY='"');

  PUT file://seed_fraud_cases.csv @FRAUDGUARD.RAW.TXN_STAGE AUTO_COMPRESS=TRUE;
  COPY INTO FRAUDGUARD.ANALYTICS.fraud_precedent_cases
    FROM @FRAUDGUARD.RAW.TXN_STAGE/seed_fraud_cases.csv.gz
    FILE_FORMAT=(TYPE=CSV SKIP_HEADER=1 FIELD_OPTIONALLY_ENCLOSED_BY='"');
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

NORMAL_MERCHANTS = ["Green Grocer", "City Transit", "Corner Cafe", "Metro Pharmacy",
                     "Streamline Subscriptions", "Downtown Diner"]
NORMAL_LOCATIONS = ["New York, US", "Austin, US", "Seattle, US", "Chicago, US", "Denver, US"]

# Deliberately shared with the fraud case narratives below, so a Cortex
# Search precedent lookup on a seeded anomaly has something real to find.
RISKY_MERCHANTS = ["QuickCash Kiosk", "CryptoSwift Exchange", "Offshore Wire Co", "Unknown Merchant"]
RISKY_LOCATIONS = ["Lagos, NG (VPN)", "Unknown / Tor Exit", "Moscow, RU", "Unverified Proxy"]

FRAUD_CASES = [
    ("Card-testing burst: 6 sub-$5 authorizations at {merchant} within 90 seconds, "
     "followed by a $2,400 charge once a valid card number was confirmed.",
     "QuickCash Kiosk", 2400.00, "Lagos, NG (VPN)"),
    ("Account takeover: login from a new device via {merchant}, password reset "
     "immediately followed by a $3,100 transfer to an unrecognized wallet.",
     "CryptoSwift Exchange", 3100.00, "Unknown / Tor Exit"),
    ("Structuring pattern: four transfers of $2,900-$2,999 to {merchant} across "
     "one afternoon, just under the $3,000 manual-review threshold.",
     "Offshore Wire Co", 2950.00, "Moscow, RU"),
    ("First-time merchant, 8x the account's historical average ticket size, "
     "routed through {merchant} behind a residential proxy.",
     "Unknown Merchant", 1800.00, "Unverified Proxy"),
    ("Compromised card used for a rapid cash-out via {merchant} within 4 minutes "
     "of the cardholder's most recent legitimate transaction 1,200 miles away.",
     "QuickCash Kiosk", 4200.00, "Unknown / Tor Exit"),
    ("Synthetic identity: new account, no prior history, immediate $5,000 "
     "transfer to {merchant} on day one.",
     "CryptoSwift Exchange", 5000.00, "Moscow, RU"),
    ("Refund fraud: item never shipped, chargeback filed, funds moved through "
     "{merchant} before the dispute was resolved.",
     "Offshore Wire Co", 640.00, "Lagos, NG (VPN)"),
    ("Bust-out pattern: dormant account suddenly maxed out via {merchant} the "
     "night before a scheduled payment was due.",
     "Unknown Merchant", 3600.00, "Unverified Proxy"),
    ("Velocity spike: 11 transactions to {merchant} in one hour after 40 days "
     "of single-digit monthly activity.",
     "QuickCash Kiosk", 1450.00, "Unknown / Tor Exit"),
    ("Geo-impossible travel: transaction at {merchant} 6 hours after a purchase "
     "on a different continent, no travel booking on file.",
     "CryptoSwift Exchange", 2200.00, "Moscow, RU"),
]


def daterange(start: datetime, days: int):
    for i in range(days):
        yield start + timedelta(days=i)


def gen_transactions(users: list[str], days: int, rng: random.Random):
    rows = []
    start = datetime(2026, 5, 1)
    for user_id in users:
        home_location = rng.choice(NORMAL_LOCATIONS)
        usual_merchants = rng.sample(NORMAL_MERCHANTS, k=3)
        baseline_mean = rng.uniform(25, 60)

        anomaly_days = set(rng.sample(range(days - 5, days), k=min(3, days)))

        for day_idx, day in enumerate(daterange(start, days)):
            n_txns = rng.choice([1, 1, 1, 2])
            for _ in range(n_txns):
                hour = rng.randint(7, 22)
                minute = rng.randint(0, 59)
                ts = day.replace(hour=hour, minute=minute, second=0)
                amount = round(max(3.0, rng.gauss(baseline_mean, baseline_mean * 0.3)), 2)
                merchant = rng.choice(usual_merchants)
                rows.append((user_id, amount, merchant, home_location, ts))

            if day_idx in anomaly_days:
                ts = day.replace(hour=rng.choice([2, 3, 4, 23]), minute=rng.randint(0, 59), second=0)
                amount = round(baseline_mean * rng.uniform(15, 40), 2)
                merchant = rng.choice(RISKY_MERCHANTS)
                location = rng.choice(RISKY_LOCATIONS)
                rows.append((user_id, amount, merchant, location, ts))

    rows.sort(key=lambda r: (r[0], r[4]))
    return rows


def gen_fraud_cases() -> list[tuple]:
    rows = []
    confirmed_base = datetime(2026, 3, 1)
    for i, (template, merchant, amount, location) in enumerate(FRAUD_CASES, start=1):
        narrative = template.format(merchant=merchant)
        confirmed_at = confirmed_base + timedelta(days=i * 4)
        rows.append((f"CASE_{i:03d}", narrative, merchant, amount, location, confirmed_at))
    return rows


def write_csv(path: Path, header: list[str], rows: list[tuple]):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", default=".")
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--days", type=int, default=75)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    users = [f"user_seed_{i:02d}" for i in range(1, args.users + 1)]

    txn_rows = gen_transactions(users, args.days, rng)
    write_csv(
        out_dir / "seed_transactions.csv",
        ["user_id", "amount", "merchant", "location", "time"],
        txn_rows,
    )

    case_rows = gen_fraud_cases()
    write_csv(
        out_dir / "seed_fraud_cases.csv",
        ["case_id", "narrative", "merchant", "amount", "location", "confirmed_at"],
        case_rows,
    )

    anomaly_count = sum(1 for r in txn_rows if r[2] in RISKY_MERCHANTS)
    print(f"wrote {len(txn_rows)} transactions ({anomaly_count} injected anomalies) "
          f"for {len(users)} users across {args.days} days -> {out_dir / 'seed_transactions.csv'}")
    print(f"wrote {len(case_rows)} fraud precedent cases -> {out_dir / 'seed_fraud_cases.csv'}")


if __name__ == "__main__":
    main()
