"""Build backend/app/sparring/benign_seed.json from Sparkov: legit-only customers, consecutive transactions.

Used by the Sparring Loop's backtest to estimate how many good customers a proposed rule would hold.
Run: python ml/make_sparring_seeds.py ml/data/fraudTest.csv
"""
import json
import sys
from pathlib import Path

import pandas as pd

df = pd.read_csv(sys.argv[1])
df["ts"] = pd.to_datetime(df["trans_date_trans_time"])
fraud_customers = set(df.loc[df.is_fraud == 1, "cc_num"])
legit = df[~df.cc_num.isin(fraud_customers)].sort_values("ts")
customers = legit.cc_num.drop_duplicates().sample(60, random_state=1)
rows = []
for i, cc in enumerate(customers):
    # a dense stretch of one customer's activity so velocity rules are exercised realistically
    sub = legit[legit.cc_num == cc].head(12)
    for r in sub.itertuples():
        rows.append({
            "customer": f"b{i}", "amount": round(float(r.amt), 2), "merchant": str(r.merchant).replace("fraud_", ""),
            "category": r.category, "location": f"{r.city}, {r.state}", "time": r.ts.strftime("%Y-%m-%d %H:%M:%S"),
        })
out = Path(__file__).resolve().parents[1] / "backend" / "app" / "sparring" / "benign_seed.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(rows, separators=(",", ":")))
print(len(rows), "rows ->", out)
