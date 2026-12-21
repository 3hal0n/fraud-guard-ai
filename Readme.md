# FraudGuard AI

![FraudGuard AI Dashboard](snippets/dashboard.png)

An enterprise-grade, low-latency risk inference engine (~16 ms median / ~19 ms p95 server-side, in-process; see `scripts/bench_latency.py`) and B2B SaaS platform. FraudGuard AI combines a Python/XGBoost machine learning backend with a high-performance Next.js dashboard to detect, explain, and block fraudulent transactions in real-time.

### Tech Stack
![Next.js](https://img.shields.io/badge/Next.js-000000?logo=next.js&logoColor=white) ![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=white) ![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?logo=tailwindcss&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?logo=postgresql&logoColor=white)

---

## Core Platform Capabilities

* **The Inference Engine:** a calibrated XGBoost model (v2) on eleven named features (amount, time of day, category, customer velocity, amount vs the customer's usual spend, first-time merchant and category), plus explicit keyword rules reported separately as `rule_hits`. The previous model stays as an automatic fallback.
* **SHAP Explainability:** per-factor driver breakdowns for every risk score, now with real feature names.
* **AI Investigator (new):** for held payments, a Groq-hosted LLM agent runs read-only checks and writes a case file in which every claim cites a recorded tool call and the case against its own recommendation is mandatory. Advisory only; failures leave the payment in the normal queue.
* **Sparring Loop (new, Pro):** attacks your own configuration with known-fraud patterns (misspelling, off-hours shifts, split payments), replays every bypass in plain code, proposes a fix in a closed rule format, backtests it against 720 good transactions and waits for you to approve, shadow or reject it. Optional nightly run.
* **Agent payments (new):** send an `initiator` mandate with payments made by AI agents; over-limit, off-mandate, expired and cross-customer patterns raise the score.
* **Developer API Hub:** self-serve API keys for the REST endpoint.
* **Global Threat Map:** geospatial view of high-risk IPs and merchant location mismatches (Leaflet).
* **Bulk CSV Auditing:** backtest rules on up to 100 transaction rows per upload.

Technical docs live at `/docs` on the site and in `docs/` (see [Documentation](#documentation)).

## Model Validation

Head-to-head on the same random 60,000-row sample of the Sparkov test file (231 frauds, time-ordered split), from `backend/ml-models/metrics.json`:

| | PR-AUC | Recall at 1% review rate |
|---|---|---|
| v2 model | 0.785 | 0.905 |
| previous pipeline (ML on hashed features + rules) | 0.006 | 0.004 |

Sparkov is **simulated** data, and the previous model was never trained on it, so read this as "the pipeline works and the old one did not transfer", not as a real-world catch rate. See `docs/MODEL_CARD.md` for limits. A December 2026 review also found and fixed a serving bug (scaler columns swapped), now guarded by `tests/test_predict_parity.py`.

## System Architecture

* **Frontend (`/frontend`):** Next.js 16 (App Router), Tailwind CSS, Framer Motion, Recharts. Deployed on **Vercel** for edge-optimized delivery.
* **Backend (`/backend`):** Python, FastAPI, SQLAlchemy, XGBoost, SHAP. Containerized and deployed on **Render** to ensure the ML model remains loaded in memory (preventing serverless cold-starts).
* **Auth & Billing:** Clerk (Authentication) and Stripe (Subscription Webhooks & Payment Processing).
* **LLM:** Groq free tier (`llama-3.3-70b-versatile`) for the Investigator and optional Sparring variants. Called over HTTPS, never in the scoring path.
* **Offline ML (`/ml`):** `ml/train.py` trains v2; `ml/make_sparring_seeds.py` builds the Sparring backtest sample.

---

## Local Development Setup

**Prerequisites:** Python 3.10+, Node.js 18+, PostgreSQL (or a hosted DB like Supabase).

### 1. Backend (FastAPI + ML)

```bash
cd backend
python -m venv .venv

# Windows: .\.venv\Scripts\Activate.ps1
# Mac/Linux: source .venv/bin/activate

pip install -r requirements.txt
```

Configure your local environment (`backend/.env`, see `backend/.env.example`):

```env
DATABASE_URL=postgresql://user:pass@localhost:5432/postgres
API_KEY_PEPPER=change-this-to-a-long-random-secret
ALLOWED_ORIGINS=http://localhost:3000
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...

# AI Investigator + LLM-assisted Sparring (free key at console.groq.com).
# Without it these features report "not configured"; scoring is unaffected.
GROQ_API_KEY=gsk_...
GROQ_MODEL=llama-3.3-70b-versatile
INVESTIGATIONS_PER_DAY=20      # per-user daily cap

FRAUD_MODEL_VERSION=v2         # set to "legacy" to force the previous model
SPARRING_NIGHTLY=0             # set to 1 to re-run Sparring at 00:10 UTC for tenants that use it
```

Tables are also created at startup. Run the database migrations (latest: `0005` agent tables, `0006` Sparring tables) and start the server:

```bash
alembic upgrade head
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
```

Configure your local environment (`.env.local`):

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
```

Start the development server:

```bash
npm run dev
```

### 3. Testing Suite

```bash
cd backend && pytest -q                        # use backend/.venv
cd frontend && npm run lint && npx tsc --noEmit && npm run build
```

A full manual walkthrough of every feature is in `docs/TestingGuide.md`.

### 4. Retraining the model (optional)

1. Download the Sparkov fraud dataset from Kaggle (`kartik2112/fraud-detection`) into `ml/data/` (git-ignored): `fraudTrain.csv`, `fraudTest.csv`.
2. Train, compare against the previous pipeline, and gate on closed Sparring holes:

```bash
python ml/train.py --train ml/data/fraudTrain.csv --test ml/data/fraudTest.csv --max-rows 300000 --gate
```

This writes `backend/ml-models/fraud_model_v2.json`, `calibrator.pkl`, `categories.json` and `metrics.json`. Ship the new model only if it beats the current one on PR-AUC and recall at a 1% review rate.

### Auth setup note

Sign in and sign up use Clerk components themed to match the dark UI. Google, passkey and SSO buttons appear only when enabled in the Clerk dashboard (Configure > User & authentication, and Social connections). Without `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` the pages render a notice instead of the form.

## Documentation

| Doc | What it covers |
|---|---|
| `/docs` (site) | Public technical docs: scoring, Investigator, Sparring, agent payments, endpoints, config |
| `docs/architecture.md` | System architecture and pipeline |
| `docs/AgenticAI.md` | Research, design and implementation status of the agent features |
| `docs/MODEL_CARD.md` | What ships, benchmark, limits |
| `docs/TestingGuide.md` | Step-by-step testing guide |
| `docs/Testing.md` | API key management guide |

---

## Keep backend awake (Render free-tier heartbeat)

The classic free-tier cold-start: Render will sleep web services after ~15 minutes of inactivity, which can cause a long startup when your XGBoost model is loaded on boot. To keep your demo responsive without paying for a reserved instance, use the simple "Heartbeat Ping" trick described below.

Strategy: render sleeps after ~15 minutes. Ping a tiny, zero-logic endpoint every 14 minutes from a free cron service (e.g., cron-job.org). Render provides 750 free instance hours/month — a 31-day month is 744 hours — so one web service can be kept awake 24/7 for free.

Step 1 — Add a lightweight ping endpoint
Add this to `backend/main.py` and deploy to Render (do NOT ping the heavy `/api/v1/analyze` endpoint):

```python
@app.get("/api/v1/ping")
async def keep_awake():
  return {"status": "FraudGuard AI is awake"}
```

Step 2 — Set up a free cron job
Use cron-job.org (free) or a similar free scheduler:

1. Create a free account on https://cron-job.org
2. Create a new cron job:
   - Title: FraudGuard Keep-Awake
   - URL: `https://your-render-app-url.onrender.com/api/v1/ping`
   - Schedule: user-defined — every 14 minutes
3. Save the cron job.

The result: cron-job.org will call `/api/v1/ping` every 14 minutes, resetting Render's sleep timer and keeping the XGBoost model loaded. Recruiters and hiring managers will see fast scans immediately instead of a cold start.


## CI/CD & Deployment

This repository utilizes GitHub Actions to automatically lint, test, and validate builds.

* **Backend CI:** `.github/workflows/backend-ci.yml`
* **Frontend CI:** `.github/workflows/frontend-ci.yml`

**Production Deployment Strategy:**

* **Frontend:** Connected directly to Vercel. Pushes to `main` trigger automatic edge deployments.
* **Backend:** Hosted via Render Web Services.
  * Build Command: `pip install -r requirements.txt`
  * Start Command: `gunicorn -k uvicorn.workers.UvicornWorker main:app --bind 0.0.0.0:$PORT`

---

*© 2026 Shalon Fernando. All Rights Reserved. This is a proprietary portfolio project. Unauthorized copying, distribution, or commercialization of this codebase is strictly prohibited.*
