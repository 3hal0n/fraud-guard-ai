"""Latency benchmark for POST /api/v1/analyze.

Two modes:
  python scripts/bench_latency.py                 # in-process (FastAPI TestClient, SQLite, no network)
  python scripts/bench_latency.py --url https://your-api.example.com   # live, includes network

In-process mode measures server-side cost only (validation + XGBoost + SHAP +
rules). Live mode is what a client actually sees; quote that one for SLAs.
"""
import argparse
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "backend")

PAYLOADS = [
    {"amount": 199.99, "merchant": "electronics", "location": "Austin", "time": "2026-03-22 10:30"},
    {"amount": 9500.0, "merchant": "crypto exchange", "location": "Moscow", "time": "2026-03-22 03:00"},
    {"amount": 12.5, "merchant": "coffee shop", "location": "Seattle", "time": "2026-03-22 08:15"},
]


def pct(sorted_ms, p):
    return sorted_ms[min(len(sorted_ms) - 1, int(round(p / 100 * (len(sorted_ms) - 1))))]


def make_sender(url, api_key):
    if url:
        import httpx

        client = httpx.Client(base_url=url.rstrip("/"), timeout=30)
        headers = {"X-API-Key": api_key} if api_key else {}
        return lambda body: client.post("/api/v1/analyze", json=body, headers=headers)

    os.environ["DATABASE_URL"] = "sqlite:///:memory:"
    sys.path.insert(0, BACKEND)
    os.chdir(BACKEND)
    # Same patching order as backend/tests/conftest.py: patch db before importing main.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    import db as _db

    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    _db.engine = eng
    _db.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    _db.Base.metadata.create_all(bind=eng)

    from fastapi.testclient import TestClient
    import main

    client = TestClient(main.app)
    client.__enter__()  # runs lifespan -> load_models()
    return lambda body: client.post("/api/v1/analyze", json=body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--api-key")
    ap.add_argument("-n", type=int, default=300)
    ap.add_argument("--warmup", type=int, default=20)
    args = ap.parse_args()

    send = make_sender(args.url, args.api_key)

    for i in range(args.warmup):
        send(PAYLOADS[i % len(PAYLOADS)])

    times, errors = [], 0
    for i in range(args.n):
        body = dict(PAYLOADS[i % len(PAYLOADS)])
        t0 = time.perf_counter()
        r = send(body)
        times.append((time.perf_counter() - t0) * 1000)
        if r.status_code != 200:
            errors += 1

    times.sort()
    mode = f"live ({args.url})" if args.url else "in-process (no network)"
    print(f"mode: {mode}")
    print(f"requests: {args.n}  errors: {errors}")
    print(f"mean {statistics.mean(times):.1f} ms | p50 {pct(times, 50):.1f} | "
          f"p95 {pct(times, 95):.1f} | p99 {pct(times, 99):.1f} | max {times[-1]:.1f}")


if __name__ == "__main__":
    main()
