# FraudGuard AI

![FraudGuard AI Dashboard](snippets/dashboard.png)

An enterprise-grade, low-latency risk inference engine (~19 ms median / ~28 ms p95 server-side; see `scripts/bench_latency.py`) and B2B SaaS platform. FraudGuard AI combines a Python/XGBoost machine learning backend with a high-performance Next.js dashboard to detect, explain, and block fraudulent transactions in real-time.

### Tech Stack
![Next.js](https://img.shields.io/badge/Next.js-000000?logo=next.js&logoColor=white) ![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=white) ![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?logo=tailwindcss&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?logo=postgresql&logoColor=white)

---

## Core Platform Capabilities

* **The Inference Engine:** Powered by XGBoost, the model evaluates hundreds of enriched parameters (velocity, geo-distance, temporal anomalies) to score payloads in under 85 milliseconds.
* **SHAP Explainability (White-box ML):** Moving beyond "black-box" AI, the dashboard utilizes SHAP (SHapley Additive exPlanations) to provide analysts with granular, per-factor driver breakdowns for every risk score.
* **Developer API Hub:** A self-serve portal for generating API keys, enabling clients to integrate the REST endpoint directly into their checkout flow.
* **Global Threat Map:** Real-time geospatial tracking of high-risk IPs and merchant location mismatches using custom Leaflet cartography.
* **Bulk CSV Auditing:** Dedicated tooling for risk teams to backtest rules by auditing up to 100 transaction rows per CSV upload.

## Model Validation & Adversarial Testing

To validate the robustness of the XGBoost model and the latency of the UI, the system underwent rigorous adversarial stress testing. 

This included injecting simulated high-velocity, high-dollar crypto transactions originating from high-risk geos (e.g., routing through Russian IPs via VPN at 3:00 AM local time). The model successfully flagged these edge-case vectors, demonstrating both its sensitivity to temporal/spatial anomalies and the dashboard's ability to render the resulting SHAP explanations under load without a measurable latency regression.

## System Architecture

* **Frontend (`/frontend`):** Next.js 14 (App Router), Tailwind CSS, Framer Motion, Recharts. Deployed on **Vercel** for edge-optimized delivery.
* **Backend (`/backend`):** Python, FastAPI, SQLAlchemy, XGBoost. Containerized and deployed on **Render** to ensure the ML model remains loaded in memory (preventing serverless cold-starts).
* **Auth & Billing:** Clerk (Authentication) and Stripe (Subscription Webhooks & Payment Processing).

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

Configure your local environment (`.env`):

```env
DATABASE_URL=postgresql://user:pass@localhost:5432/postgres
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
# Optional: AI Investigator (free key at console.groq.com). Without it the feature reports "not configured".
GROQ_API_KEY=gsk_...
GROQ_MODEL=llama-3.3-70b-versatile
INVESTIGATIONS_PER_DAY=20
```

Run the database migrations and start the server:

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

From the project root, run the Pytest suite to validate API endpoints and model inference:

```bash
pytest -q
```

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
