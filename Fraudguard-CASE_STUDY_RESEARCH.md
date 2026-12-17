# FraudGuard AI — Research Case Study Evidence Dossier

> **Document Status**: Complete Evidence Dossier  
> **Source Repository**: `https://github.com/3hal0n/fraud-guard-ai.git`  
> **Repository Commit**: `d468678` (Merge pull request #23)  
> **Operating Environment**: Windows 11 / Python 3.11 / Node.js 20+  

---

## 1. Identity

* **Official Name**: FraudGuard AI (`Readme.md:1`, `backend/main.py:116`)
* **One-Sentence Purpose**: An enterprise-grade, low-latency risk inference engine and B2B SaaS platform that combines an in-memory XGBoost classifier with SHAP explainability, developer API key authentication, and an autonomous Snowflake Cortex agent audit pipeline (`Readme.md:5`, `coco/README.md:1-8`).
* **Intended Users**:
  1. *Fraud & Risk Analysts*: Operating the dashboard, auditing suspicious transactions, and reviewing SHAP risk factor attributions (`Readme.md:15`, `docs/architecture.md:27-32`).
  2. *B2B Software Engineers*: Integrating the `/api/v1/analyze` inference API into checkout flows using generated project API keys (`Readme.md:16`, `docs/Testing.md:23-56`).
  3. *Enterprise Audit Teams*: Conducting bulk backtesting and autonomous multi-agent transaction audits (`coco/README.md:3-7`, `Readme.md:18`).
* **Current Status**:
  - *Frontend*: Production-ready edge deployment on Vercel (`Readme.md:28, 133`).
  - *Backend*: Containerized via Dockerfile (`backend/Dockerfile:1-29`) and deployed to Render Web Services with a cron heartbeat ping trick (`Readme.md:29, 96-123`), with Cloud Run readiness.
  - *Autonomous Agent*: Snowflake CoCo CLI agent pipeline running through Cortex Code CLI (`coco/README.md:15-18`).
* **URLs**:
  - *Repository URL*: `https://github.com/3hal0n/fraud-guard-ai.git` (`git remote -v`)
  - *Live Frontend URL*: UNKNOWN (Vercel deployment target referenced in `Readme.md:28`, live production custom domain not committed).
  - *Live Backend URL*: UNKNOWN (Render template URL placeholder `https://your-render-app-url.onrender.com` in `Readme.md:117`).
* **Dates & Activity Span**:
  - *First Commit*: `2026-02-04T20:58:09+05:30` (Commit `eb13950`: `setup: frontend`)
  - *Last Commit*: `2026-07-28T23:22:12+05:30` (Commit `d468678`: `Merge pull request #23 from 3hal0n/ref/snowflake-solution`)
  - *Active Span*: 174 days (~5.8 calendar months).
  - *Commit Count & Authorship*: 157 total commits, 100% authored by a single contributor, `Shalon Fernando` (`git shortlog -sn --all`).
* **Context**:
  - Began as an independent proprietary portfolio SaaS project (`Readme.md:140`: *"© 2026 Shalon Fernando. All Rights Reserved. This is a proprietary portfolio project"*).
  - Extended in July 2026 as a project for the **Snowflake CoCo CLI Hackathon 2026** (`coco/README.md:3`: *"Autonomous fraud-audit workflow for the Snowflake CoCo CLI Hackathon 2026"*).

---

## 2. Problem Formulation

### Stated Problem
> "An enterprise-grade, low-latency risk inference engine (~19 ms median / ~28 ms p95 server-side; see `scripts/bench_latency.py`) and B2B SaaS platform. FraudGuard AI combines a Python/XGBoost machine learning backend with a high-performance Next.js dashboard to detect, explain, and block fraudulent transactions in real-time."  
> — `Readme.md:5`

> "Moving beyond 'black-box' AI, the dashboard utilizes SHAP (SHapley Additive exPlanations) to provide analysts with granular, per-factor driver breakdowns for every risk score."  
> — `Readme.md:15`

### Underlying Real-World Data & Grounding
1. **Training Baseline**: The machine learning model was trained on the Kaggle Credit Card Fraud Detection dataset (ULB Machine Learning Group, 284,807 transactions recorded by European cardholders in September 2013, 492 fraud occurrences, 30 tabular features: `Time`, `V1`–`V28` PCA transformations, and `Amount`). Verified in `ml/fraudguard.ipynb:Cell 2` and `backend/predict.py:6-7`.
2. **Operational Precedent & Anomaly Grounding**: Synthetically curated transaction histories and real-world fraud narratives generated in `coco/seed/generate_seed_data.py:48-79` (covering card-testing bursts, account takeovers, structuring patterns, synthetic identities, and geo-impossible travel across 75-day rolling baselines).

---

## 3. Architecture

### System Components & Protocols

```
┌────────────────────────────────────────────────────────────────────────┐
│                          Next.js 16 Dashboard                          │
│   (App Router, React 19, Tailwind CSS v4, Framer Motion, Recharts)     │
└──────────────┬──────────────────────────────────────────┬──────────────┘
               │ HTTPS / JSON                             │ Clerk Auth
               ▼                                          ▼
┌──────────────────────────────────────┐     ┌───────────────────────────┐
│           FastAPI Backend            │     │       Clerk Service       │
│  (Python 3.11, Uvicorn, SQLAlchemy)  │     │  (JWT / Session Identity) │
└──────┬───────────────┬───────────────┘     └───────────────────────────┘
       │               │
       │ In-Memory     │ PostgreSQL (Supabase Pooler)
       ▼               ▼
┌──────────────┐ ┌────────────────────────────────────────────────────────┐
│ XGBoost +    │ │ PostgreSQL Schemas (users, transactions, api_keys,     │
│ SHAP Explnr  │ │                     rules_engine_settings, payments)   │
└──────────────┘ └────────────────────────────────────────────────────────┘
       ▲
       │ Read-Only Scored Runs
       │
┌──────┴─────────────────────────────────────────────────────────────────┐
│                Snowflake Autonomous Pipeline (coco/)                   │
│  - Anomaly Detection (SNOWFLAKE.ML.ANOMALY_DETECTION)                  │
│  - Case Precedents (CORTEX SEARCH SERVICE fraud_precedent_search)      │
│  - Multi-lane Decision Synthesis (Snowflake Cortex COMPLETE LLM)       │
└────────────────────────────────────────────────────────────────────────┘
```

1. **Frontend (`frontend/src/`)**: Next.js 16.1.6 App Router, React 19.2.3, Tailwind CSS v4. Communicates exclusively via typed HTTP REST client (`frontend/src/lib/api.ts`) to backend endpoints. Features dark-mode UI with WebGL hero effects (`ogl`), Leaflet maps, and Recharts visualization.
2. **Backend (`backend/main.py`)**: FastAPI application exposing 22 REST endpoints. Implements lifespan singleton caching for ML artifacts, background asyncio daily reset jobs, API key peppered SHA-256 validation, and Stripe billing lifecycle webhooks.
3. **Relational Database (`backend/db.py`)**: PostgreSQL (or in-memory SQLite in dev/testing). Managed with SQLAlchemy 2.0 and Alembic migrations.
4. **Machine Learning Pipeline (`backend/predict.py`, `backend/app/services/explainer.py`)**: XGBoost binary classifier paired with SHAP TreeExplainer, transforming incoming human transaction fields into PCA feature dimensions and converting model attributions into grouped human drivers.
5. **Agent Workflow (`coco/`)**: Snowflake Cortex Code pipeline with 5 autonomous skills: `ingest-transaction-batch`, `reason-fraud-risk`, `decide-and-act`, `report-impact`, and orchestrator `fraud-audit-pipeline`.

### Main User Flow (Sequence Diagram)

```mermaid
sequenceDiagram
    autonumber
    actor Analyst as Risk Analyst / Client API
    participant FE as Next.js Dashboard / Client
    participant API as FastAPI Backend (main.py)
    participant ML as XGBoost & SHAP (In-Memory)
    participant DB as PostgreSQL (db.py)
    participant CoCo as Snowflake Cortex Agent

    Analyst->>FE: Submit transaction (Amount, Merchant, Location, Time)
    FE->>API: POST /api/v1/analyze (JSON + X-API-Key / Clerk User)
    API->>DB: Validate user quota / API key (Free: <=5/day, Pro: unlimited)
    API->>ML: predict_fraud(amount, merchant, location, time)
    Note over ML: Hash merchant|location -> V1..V28 pseudo-PCA<br/>Scale Time & Amount -> XGBoost predict_proba
    ML-->>API: ml_score (0-100), heuristic floor override
    API->>ML: get_prediction_explanation(features, score)
    Note over ML: TreeExplainer computes SHAP attributions<br/>Group PCA values into semantic risk factors
    ML-->>API: risk_factors (Top 3 drivers + contributions)
    API->>DB: save_transaction() & increment_usage()
    API-->>FE: Return {risk_score, is_fraud, status, risk_factors}
    FE-->>Analyst: Render visual score & horizontal SHAP attribution bars

    opt Batch Autonomous Audit (CoCo Pipeline)
        Analyst->>CoCo: $fraud-audit-pipeline audit batch.csv
        CoCo->>API: POST /api/v1/analyze/bulk-csv (ML scoring)
        CoCo->>CoCo: Run Snowflake ML Anomaly Detection + Cortex Search
        CoCo->>API: POST /api/v1/agent/alert (Quarantine notifications)
        FE->>API: GET /api/v1/agent/runs & risk-breakdown
        API-->>FE: Stream pipeline timeline & ROI metrics
    end
```

### Relational Data Model (`backend/db.py`)

| Entity | Primary Key | Foreign Keys | Key Attributes | Purpose |
|---|---|---|---|---|
| `User` | `id` (String / Clerk ID) | None | `email`, `plan` (FREE/PRO), `daily_usage`, `api_key`, `created_at` | Identity, subscription tier, and daily quota tracking (`backend/db.py:64-73`) |
| `Transaction` | `id` (PG_UUID / String) | `user_id` -> `users.id` | `amount`, `risk_score` (Numeric 5,4), `created_at` | Immutable audit log of scored transactions (`backend/db.py:75-83`) |
| `TransactionLocation` | `tx_id` (PG_UUID / String) | `tx_id` -> `transactions.id` | `location`, `created_at` | Geospatial points powering the Leaflet global threat map (`backend/db.py:85-96`) |
| `Subscription` | `id` (Integer) | `user_id` -> `users.id` | `stripe_customer_id`, `stripe_subscription_id`, `status`, `cancel_at_period_end` | Stripe billing state synchronization (`backend/db.py:98-110`) |
| `Payment` | `id` (Integer) | `user_id` -> `users.id` | `stripe_invoice_id`, `amount`, `currency`, `status`, `paid_at` | Invoicing and ledger records (`backend/db.py:112-124`) |
| `ApiKey` | `id` (Integer) | `user_id` -> `users.id` | `project_name`, `key_prefix`, `key_hash`, `is_active`, `last_used_at` | Salted/peppered developer API keys (`backend/db.py:126-138`) |
| `RulesEngineSettings` | `id` (Integer) | `user_id` -> `users.id` | `profile`, `review_threshold`, `block_threshold`, `block_on_location_mismatch` | Custom thresholds for PRO tier risk evaluation (`backend/db.py:140-151`) |

### Analytical Data Model (`coco/sql/001_schema.sql`)
- `FRAUDGUARD.RAW.raw_transactions`: Staged batch transactions awaiting audit.
- `FRAUDGUARD.RAW.raw_rejects`: Malformed/unparseable transaction records.
- `FRAUDGUARD.ANALYTICS.pipeline_runs`: Execution status, row counts, and decision totals.
- `FRAUDGUARD.ANALYTICS.wallet_profile`: Per-user spending baselines (30d/90d ticket averages, velocity, distinct geos).
- `FRAUDGUARD.ANALYTICS.transaction_risk_scores`: Multi-lane synthesized scores with anomaly flags and precedent IDs.
- `FRAUDGUARD.ANALYTICS.fraud_precedent_cases`: Ground-truth fraud incidents queried by Snowflake Cortex Search.
- `FRAUDGUARD.ACTIONS.quarantined_transactions`: High-risk transactions stopped automatically.
- `FRAUDGUARD.ACTIONS.review_queue`: Intermediate-risk transactions queued for human investigation.
- `FRAUDGUARD.ANALYTICS.roi_ledger`: Run-level dollars blocked, held, and analyst minutes saved.

### Key Architectural Design Decisions & Trade-Offs

1. **In-Memory Singleton vs. Per-Request Model Loading**:
   - *Decision*: In `backend/main.py:86-115`, models are loaded once during FastAPI `lifespan` startup into module singletons (`MODEL`, `SCALER`).
   - *Trade-off*: Increases container memory footprint slightly upon boot (~160 KB model + ~50 MB Python/XGBoost/SHAP runtime), but avoids a ~200 ms filesystem and deserialization penalty on every HTTP request.
2. **Graceful Read Degradation vs. Global Error Boundaries**:
   - *Decision*: In `backend/main.py:1193-1198` and `CLAUDE.md:25-30`, endpoints retrieving analytical telemetry and external Snowflake data catch connection exceptions and return empty lists with logger warnings rather than throwing HTTP 500s.
   - *Trade-off*: Prevents transient network glitches from crashing frontend UI views, trading immediate error visibility for client-side resiliency.
3. **Selective Explainability (Single Scan vs. Bulk CSV)**:
   - *Decision*: Full `shap.TreeExplainer` attribution is run on single-transaction scans (`/api/v1/analyze`), but omitted during bulk CSV uploads (`/api/v1/analyze/bulk-csv`), where a lightweight synthetic keyword heuristic is substituted (`backend/main.py:1075-1077`).
   - *Trade-off*: Prevents 100-row batch uploads from exhausting CPU cycles and exceeding web worker timeout limits (120s in Dockerfile).
4. **Deterministic Feature Bridge vs. Full Feature Pipeline**:
   - *Decision*: Rather than deploying an online feature store to recreate PCA transformations, `backend/predict.py:143-160` generates deterministic pseudo-PCA vectors from MD5 hashes of merchant and location strings.
   - *Trade-off*: Enables arbitrary textual web inputs to be consumed by a model trained on anonymous Kaggle PCA features without requiring raw banking cardholder databases.

---

## 4. Hard Problems Solved

### 1. Domain Gap Bridging: Projecting Unstructured Inputs into PCA Feature Space
- **Problem**: The XGBoost model was trained on the Kaggle Credit Card dataset requiring 30 strictly structured columns (`Time`, `V1`–`V28`, `Amount`). The production SaaS application accepts natural language inputs (`{amount, merchant, location, time}`).
- **Approach**: Built a deterministic hashing mechanism that hashes `merchant|location` using MD5, computes a 32-bit seed, and generates a reproducible 28-element float vector in $[-2.0, 2.0]$ via NumPy's legacy PRNG, coupled with an empirical rules-based heuristic floor to prevent blind false negatives on high-risk keywords.
- **Source**: `backend/predict.py:143-160`

```python
def simulate_v_features(merchant: str, location: str) -> np.ndarray:
    """Generate a deterministic 28-element array of floats in [-2.0, 2.0].

    The same (merchant, location) pair always produces the same vector,
    mimicking stable PCA-projected features without a real PCA pipeline.
    """
    seed_str = f"{merchant.lower().strip()}|{location.lower().strip()}"
    hash_hex = hashlib.md5(seed_str.encode("utf-8")).hexdigest()
    seed = int(hash_hex, 16) % (2**32)   # keep within np.random.RandomState range
    rng = np.random.RandomState(seed)
    return rng.uniform(-2.0, 2.0, size=28)
```

### 2. White-Box Local Interpretability via Grouped SHAP TreeExplainer
- **Problem**: Raw SHAP feature attributions on tabular datasets produce 30 mathematical outputs (e.g., `V14 = -0.42`, `V17 = +0.81`) that are incomprehensible to risk analysts and merchants.
- **Approach**: Instantiated an in-memory `shap.TreeExplainer` hooked into the active booster. Mapped individual PCA indices to 15 semantic risk dimensions (e.g., `V5`/`V6` -> "Transaction velocity spike", `V7`/`V8` -> "Geographic anomaly"), aggregated additive SHAP values by bucket, clamped to positive risk contributors when scores exceed 50, and ranked the top 3 drivers.
- **Source**: `backend/app/services/explainer.py:118-131`

```python
    contributions = np.asarray(shap_row, dtype=float)
    if risk_score is not None and float(risk_score) > 50:
        contributions = np.maximum(0.0, contributions)

    grouped = OrderedDict()
    for feature_name, contribution in zip(predict.FEATURE_COLUMNS, contributions):
        label = _resolve_feature_label(feature_name)
        grouped[label] = grouped.get(label, 0.0) + float(contribution)

    ranked = sorted(grouped.items(), key=lambda item: abs(item[1]), reverse=True)[:3]
    return [
        {"feature": label, "contribution": round(float(contribution), 6)}
        for label, contribution in ranked
    ]
```

### 3. Multi-Lane Autonomous Triangulation in Snowflake
- **Problem**: Individual fraud detection methods suffer from high false-positive or false-negative rates: static rules miss subtle patterns, unsupervised time-series ML flags legitimate seasonal purchases, and pure LLMs hallucinate risk.
- **Approach**: Created a three-lane reasoning architecture in Snowflake CoCo CLI:
  1. *Statistical ML Lane*: Per-user time series anomaly detection (`SNOWFLAKE.ML.ANOMALY_DETECTION`).
  2. *Precedent Lane*: Vector semantic search against confirmed chargeback case histories (`CORTEX SEARCH SERVICE`).
  3. *ML Inference Lane*: The core XGBoost/SHAP risk probability.
  Synthesized across all three lanes using Snowflake Cortex `COMPLETE` LLM to output a reconciled confidence score and narrative.
- **Source**: `coco/skills/reason-fraud-risk/SKILL.md:18-47`

```markdown
2. **Statistical lane** — call
   `FRAUDGUARD_ANOMALY_MODEL!DETECT_ANOMALIES(...)` and keep `is_anomaly` / `distance` per transaction.
3. **Precedent lane** — query `FRAUDGUARD.ANALYTICS.fraud_precedent_search` with a natural-language query...
4. **ML lane** — reuse the existing FraudGuard scorer: `POST {FRAUDGUARD_API_URL}/api/v1/analyze`...
5. **Synthesize** with Cortex `COMPLETE`: given the anomaly flag/distance, nearest precedents, ML score,
   and SHAP risk_factors for a transaction, produce `combined_risk_score` (0-1 float) and a 1-2 sentence rationale.
```

### 4. Zero-Knowledge Developer API Key Infrastructure
- **Problem**: Exposing fraud detection to programmatic checkout integrations requires self-serve API keys that cannot be leaked through database dumps or logs, while supporting fast per-request authentication.
- **Approach**: Formatted cryptographically secure random tokens (`fg_live_` + 256-bit URL-safe base64), stored only the first 14 characters as a prefix for UI identification, hashed the secret with an application-level pepper and SHA-256 before persisting, and updated `last_used_at` timestamps on successful verification.
- **Source**: `backend/db.py:261-288`

```python
def _hash_api_key(raw_key: str) -> str:
    material = f"{_api_key_pepper()}::{raw_key}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()

def create_project_api_key(db, user_id: str, project_name: str):
    raw_key = generate_raw_api_key()
    record = ApiKey(
        user_id=user_id,
        project_name=(project_name or "Default").strip() or "Default",
        key_prefix=raw_key[:14],
        key_hash=_hash_api_key(raw_key),
        is_active=True,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, raw_key
```

### 5. Zero-Cost Cold-Start Elimination on Free Serverless/PaaS
- **Problem**: Hosting an ML service on free PaaS instances (Render free tier) causes compute nodes to sleep after 15 minutes of inactivity, resulting in a 30–60 second cold start that ruins live demonstrations.
- **Approach**: Configured an isolated, zero-overhead heartbeat endpoint (`GET /api/v1/ping`) that executes without touching the database or ML models, and paired it with a scheduled external ping every 14 minutes, consuming 744 hours/month of Render's 750 free monthly allocation.
- **Source**: `backend/main.py:591-597`, `Readme.md:96-122`

```python
@app.get("/api/v1/ping")
async def keep_awake():
    """Lightweight zero-logic ping endpoint used by external cron monitors
    (e.g. cron-job.org) to keep Render free-tier instances awake."""
    return {"status": "FraudGuard AI is awake"}
```

---

## 5. Measurable Evidence

### Codebase Composition & Sizing (Measured via `scratch/count_loc.py`)

| Language / Format | Files | Total Lines | Code / Content Lines | Comments | Blank Lines |
|---|---|---|---|---|---|
| **TypeScript (React) (`.tsx`)** | 33 | 4,773 | 4,271 | 42 | 460 |
| **Python (`.py`)** | 22 | 3,632 | 2,890 | 127 | 615 |
| **Markdown (`.md`)** | 17 | 1,749 | 1,121 | 185 | 443 |
| **TypeScript (`.ts`)** | 4 | 453 | 354 | 35 | 64 |
| **SQL (`.sql`)** | 1 | 168 | 116 | 32 | 20 |
| **CSS (`.css`)** | 1 | 117 | 57 | 39 | 21 |
| **JSON (`.json`)** | 2 | 73 | 73 | 0 | 0 |
| **Total** | **80** | **10,965** | **8,882** | **460** | **1,623** |

*Directory Breakdown*:
- `frontend/`: 41 files, 5,567 lines
- `backend/`: 19 files, 3,268 lines
- `coco/`: 12 files, 930 lines
- `docs/`: 5 files, 870 lines
- `root/`: 2 files, 239 lines
- `scripts/`: 1 file, 91 lines

*Inventory Metrics*:
- **API Endpoints**: 22 routes in `backend/main.py`.
- **Frontend Pages/Screens**: 15 distinct routes in `frontend/src/app`.
- **Database Entities**: 7 SQLAlchemy relational models + 10 Snowflake analytical tables + 1 Anomaly Detection Model + 1 Cortex Search Service.
- **Test Cases**: 22 automated integration/unit tests in `backend/tests/`.

### Test Execution Results
- **Command Executed**: `.\.venv\Scripts\pytest -v` (from `backend/`)
- **Environment**: Python 3.11.0, pytest 9.0.2, pluggy 1.6.0, in-memory SQLite (`StaticPool`).
- **Outcome**: **22 passed, 0 failed, 24 warnings in 25.93s**
- **Test File Breakdown**:
  - `tests/test_agent_endpoints.py`: 5 passed
  - `tests/test_analyze.py`: 15 passed
  - `tests/test_billing_checkout.py`: 2 passed
- **Warnings Recorded**: Model deserialization warning regarding XGBoost pickle version differences; scikit-learn `StandardScaler` fitted with version 1.6.1 unpickled in version 1.8.0; SQLAlchemy `declarative_base()` deprecation notice.
- **Test Coverage**: **NOT FOUND** (`pytest-cov` is not installed in the workspace `.venv`; can be measured by running `pip install pytest-cov && pytest --cov=backend`).
- **Frontend Unit Tests**: **0 tests** (no test runner or spec files exist in `frontend/`). Frontend type safety verified via `npx tsc --noEmit` which completed with **0 errors**.

### Performance & Latency Benchmarks
- **Server-Side Latency Benchmark** (Executed via `scripts/bench_latency.py -n 50 --warmup 5` on Windows 11 host machine):
  - *Mode*: In-process `TestClient` (FastAPI + XGBoost + SHAP TreeExplainer + SQLite, zero network overhead)
  - *Requests*: 50 / *Errors*: 0
  - *Mean Latency*: **25.8 ms**
  - *p50 (Median)*: **24.4 ms**
  - *p95*: **33.6 ms**
  - *p99*: **48.6 ms**
  - *Max*: **48.6 ms**
- **Repo-Reported Latencies**: `~19 ms median / ~28 ms p95 server-side` (`Readme.md:5`).

### Machine Learning Metrics (Trained XGBoost Classifier)
Extracted directly from Colab training run execution outputs in `ml/fraudguard.ipynb:Cell 2`:
- **Training Dataset**: Kaggle Credit Card Fraud (`creditcard.csv`, 284,807 transactions)
- **Train/Test Split**: 80% Train, 20% Test (Stratified, $N_{\text{test}} = 56,962$)
- **Positive Class Weight (`scale_pos_weight`)**: $577.29$
- **Classification Performance**:
  - *Class 0 (Non-Fraud, Support = 56,864)*: Precision 1.00, Recall 1.00, F1-Score 1.00
  - *Class 1 (Fraud, Support = 98)*: Precision **0.33**, Recall **0.87**, F1-Score **0.48**
  - *Overall Accuracy*: **1.00 (99.8%)**
  - *Area Under Precision-Recall Curve (AUPRC)*: **0.8301**

### CI/CD Pipelines
- **Backend CI (`.github/workflows/backend-ci.yml`)**: Triggers on push/PR to `backend/**`. Runs on `ubuntu-latest`, sets up Python 3.11, caches `~/.cache/pip`, installs `backend/requirements.txt`, and executes `pytest -q`.
- **Frontend CI (`.github/workflows/frontend-ci.yml`)**: Triggers on push/PR to `frontend/**`. Runs on `ubuntu-latest`, sets up Node 20.9.0, caches npm dependencies, executes `npm ci` and `npm run lint`. Production build step (`next build`) is explicitly commented out (`frontend-ci.yml:37`).

---

## 6. Technology Stack

### Verified Dependencies & Manifest Versions

| Layer | Technology | Declared Version / Manifest | Actual Installed (`pip freeze` / lock) | Discrepancies & Notes |
|---|---|---|---|---|
| **Interface** | Next.js | `16.1.6` (`frontend/package.json`) | `16.1.6` | README claims Next.js 14 (`Readme.md:28`), code uses Next.js 16 |
| | React | `19.2.3` (`frontend/package.json`) | `19.2.3` | React 19 App Router |
| | Tailwind CSS | `^4.1.18` (`frontend/package.json`) | `4.1.18` | Tailwind v4 using `@tailwindcss/postcss` |
| | Framer Motion | `^11.0.3` (`frontend/package.json`) | `11.0.3` | Micro-interactions and card animations |
| | Recharts | `^2.6.2` (`frontend/package.json`) | `2.6.2` | Telemetry bar/line charts |
| | Leaflet | `^1.9.4` (`frontend/package.json`) | `1.9.4` | Custom global threat cartography |
| | OGL | `^1.0.11` (`frontend/package.json`) | `1.0.11` | WebGL canvas effects in Hero section |
| **Service** | FastAPI | unpinned (`backend/requirements.txt`) | `0.135.1` | Python asynchronous web framework |
| | Uvicorn | `[standard]` (`backend/requirements.txt`) | `0.42.0` | ASGI server |
| | Gunicorn | unpinned (`backend/requirements.txt`) | Not in `.venv` (Windows) | Specified in `backend/Dockerfile:25` for Linux |
| **Data** | SQLAlchemy | unpinned (`backend/requirements.txt`) | `2.0.48` | Relational ORM |
| | Alembic | unpinned (`backend/requirements.txt`) | `1.18.4` | Database schema migrations |
| | psycopg2-binary | unpinned (`backend/requirements.txt`) | `2.9.11` | PostgreSQL database adapter |
| | Snowflake Connector | unpinned (`backend/requirements.txt`) | Absent in `.venv` | Lazy-loaded in `snowflake_client.py` |
| **AI / ML** | XGBoost | unpinned (`backend/requirements.txt`) | `3.2.0` | GBDT binary classifier (trained with 3.1.3) |
| | scikit-learn | unpinned (`backend/requirements.txt`) | `1.8.0` | StandardScaler artifact (trained with 1.6.1) |
| | SHAP | unpinned (`backend/requirements.txt`) | `0.51.0` | `TreeExplainer` local attribution engine |
| | Joblib | unpinned (`backend/requirements.txt`) | `1.5.3` | Artifact deserialization |
| | Pandas / NumPy | unpinned (`backend/requirements.txt`) | `3.0.1` / `2.4.3` | Dataframe manipulation |
| **Auth & Billing** | Clerk | `^6.37.3` (`frontend/package.json`) | `6.37.3` | User identity & authentication |
| | Stripe SDK | unpinned (`backend/requirements.txt`) | `14.4.1` | Checkout sessions and webhook validation |

---

## 7. Results and Outcomes

- **Hackathon Participation**: Built and structured for submission to the **Snowflake CoCo CLI Hackathon 2026** (`coco/README.md:3`).
- **Production User Counts**: **NOT FOUND** (No telemetry table records or user analytics metrics are stored in the git repository).
- **Commercial Revenue / Stripe Volume**: **NOT FOUND** (Stripe keys configured in test mode `sk_test_...`; production payment volume not tracked in repo).
- **Customer Feedback / Testimonials**: **NOT FOUND**.
- **Community Adoption**: Fork/Star counts not committed in git metadata; requires querying the GitHub API for `3hal0n/fraud-guard-ai`.

---

## 8. Limitations and Technical Trade-Offs

1. **Unverified Clerk Webhook Signatures**:
   - `backend/main.py:244`: *"This endpoint does NOT currently validate webhook signatures — add verification in production."* The Clerk user synchronization endpoint parses unverified JSON payloads, creating an escalation risk if exposed publicly.
2. **Synthetic PCA Bridge vs. Real Online Features**:
   - The ML model requires 28 PCA-reduced numerical features ($V_1$–$V_{28}$). In production, these are approximated using MD5 hashing of merchant and location strings rather than computing live principal components across actual banking histories (`backend/predict.py:155-159`).
3. **Hard-Coded Bulk Upload Quota**:
   - `backend/main.py:1048` enforces an explicit restriction: `if len(rows) > 100: raise HTTPException(400, "CSV limit is 100 transactions per upload")`. Large-scale backtesting cannot occur synchronously through this endpoint.
4. **Omission of Explainability on Bulk Audits**:
   - To prevent HTTP request timeouts, SHAP TreeExplainer computations are bypassed during bulk CSV processing (`backend/main.py:1075`), substituting a basic string-matching heuristic.
5. **Absence of Frontend Automated Testing**:
   - There are zero unit or end-to-end tests for the Next.js application (`frontend/package.json` contains no test runner script).
6. **Pickle Deserialization Version Drift**:
   - Automated tests and benchmarks trigger warnings when loading `scaler.pkl` (pickled in scikit-learn 1.6.1, loaded in 1.8.0) and `fraud_model.pkl` (serialized in older XGBoost format rather than modern JSON/UBJSON format).

---

## 9. Figures Worth Showing

1. **Figure 1: Main Fraud Operations Analytics Dashboard**  
   - *Source*: `case-study-assets/dashboard.png` (or `snippets/dashboard.png`, 239 KB).  
   - *Caption*: Executive risk operations dashboard displaying real-time transaction volume, fraud block rates, high-risk merchant alerts, and recent scan logs.
2. **Figure 2: Real-Time Transaction Inference & SHAP Factor Breakdown**  
   - *Source*: `case-study-assets/analyse.png` (or `snippets/analyse.png`, 132 KB).  
   - *Caption*: Transaction scan interface showing the continuous risk score (0-100), automated verdict (`BLOCK_TRANSACTION`), and top 3 SHAP feature attribution bars.
3. **Figure 3: Global Geospatial Threat Cartography**  
   - *Source*: `case-study-assets/map.png` (or `snippets/map.png`, 258 KB).  
   - *Caption*: Custom dark-themed Leaflet geospatial map plotting originating transaction locations and IP mismatch anomalies.
4. **Figure 4: Historical Transaction Ledger & Filter Engine**  
   - *Source*: `case-study-assets/history.png` (or `snippets/history.png`, 115 KB).  
   - *Caption*: Paginated transaction ledger with multi-column filtering by verdict, amount threshold, and risk band.
5. **Figure 5: High-Throughput Bulk CSV Backtesting Auditor**  
   - *Source*: `case-study-assets/bulk_csv.png` (or `snippets/bulk_csv.png`, 89 KB).  
   - *Caption*: Bulk CSV audit suite processing multi-transaction files and isolating flagged records for batch risk review.
6. **Figure 6: System Architectural Data Flow & Service Boundaries**  
   - *Source*: Generated Mermaid Architecture Flowchart (Section 3).  
   - *Caption*: Service-oriented architecture connecting Next.js edge frontends, FastAPI in-memory inference workers, PostgreSQL, and Snowflake Cortex.
7. **Figure 7: Snowflake Autonomous Multi-Lane Audit Pipeline**  
   - *Source*: Route `/dashboard/agent-workflow` (`frontend/src/app/dashboard/agent-workflow/page.tsx`).  
   - *Caption*: Autonomous audit lifecycle illustrating the 5-stage Ingest -> Reason -> Decide -> Act -> Learn agent flow against Snowflake data warehouses.
8. **Figure 8: XGBoost Model Evaluation & Precision-Recall Curve**  
   - *Source*: Confusion matrix and PR curves extracted from `ml/fraudguard.ipynb:Cell 2`.  
   - *Caption*: Model validation results demonstrating 0.87 recall on fraudulent transactions with an AUPRC of 0.8301 under extreme class imbalance ($577:1$).

---

## 10. Draft Paper Text (DRAFT)

### Abstract
Real-time fraud prevention in financial web applications requires reconciling low server-side inference latency with granular model interpretability. We present FraudGuard AI, an enterprise-oriented risk scoring platform that integrates an in-memory XGBoost classifier with local SHAP (SHapley Additive exPlanations) attribution, developer API key authentication, and an autonomous multi-agent audit pipeline. Evaluated on 56,962 test transactions from European cardholders under an extreme class imbalance ratio of 577:1, the underlying classifier achieves 0.87 recall on fraud cases with an Area Under the Precision-Recall Curve (AUPRC) of 0.8301. In-process benchmarking on standard CPU hardware demonstrates median server-side inference latencies of 24.4 ms and 95th-percentile latencies of 33.6 ms. The system bridges unstructured application inputs with mathematical feature spaces through deterministic hashing projections, while an autonomous Snowflake Cortex agent pipeline orchestrates asynchronous batch auditing across statistical, case-based, and machine-learning reasoning lanes.

### Problem
Modern e-commerce and fintech platforms face an acute dilemma when deploying machine learning to prevent payment fraud: high-capacity gradient-boosted decision trees deliver superior discriminative power over tabular records, but their opaque decision boundaries create compliance and operational friction. When a risk engine blocks a legitimate cardholder or flags an edge-case transaction without actionable diagnostic rationale, risk operations teams must conduct slow manual investigations, inflating operational overhead and increasing checkout cart abandonment.

Furthermore, integrating real-time inference into merchant checkout flows imposes rigid latency constraints. Scoring pipelines must execute validation, database quota checks, feature transformation, model inference, and interpretability calculations within sub-100 millisecond windows. Balancing this throughput with autonomous backtesting across historical data warehouses requires decoupling interactive synchronous queries from heavy batch-auditing jobs.

### Approach
FraudGuard AI addresses this challenge through a multi-tier architecture dividing responsibilities between an edge-rendered Next.js 16 interface, an in-memory FastAPI serving engine, and an autonomous Snowflake Cortex analytical pipeline. To circumvent cold-start deserialization latency, the backend pre-loads an XGBoost binary classifier and a standard scaler into memory singletons during the application lifespan startup. Incoming web payloads are mapped to the model's feature space via deterministic hashing projections that synthesize required numerical dimensions, paired with a heuristic rules engine that establishes an empirical risk floor against known evasion vectors.

To provide white-box interpretability without compromising latency SLAs, the service executes `shap.TreeExplainer` on the trained tree ensemble during inference. Individual feature attributions are dynamically aggregated into 15 domain-specific risk categories and presented to analysts as ranked positive and negative drivers. For offline and batch auditing, an autonomous agent pipeline written for the Snowflake CoCo CLI decouples batch workloads into five distinct skills: validating incoming batches, evaluating time-series anomalies, performing semantic vector search across confirmed fraud case histories, synthesizing cross-lane decisions via large language models, and persisting quantifiable ROI metrics.

### Key Contributions
* **Low-Latency In-Memory Serving Architecture**: Achieved a 24.4 ms median and 33.6 ms p95 server-side inference cycle incorporating full payload validation, XGBoost scoring, and SHAP explainability.
* **Semantic Feature Attribution Aggregation**: Implemented a transformation pipeline mapping high-dimensional decision tree attributions into human-interpretable risk drivers.
* **Multi-Lane Autonomous Reasoning Pipeline**: Designed an agentic architecture in Snowflake Cortex combining statistical time-series anomaly detection, Cortex vector precedent matching, and XGBoost scoring.
* **Hardened Self-Serve Developer Access**: Built a zero-knowledge API key management layer utilizing application-peppered SHA-256 hashing and URL-safe 256-bit entropy tokens.
* **Graceful Degradation Patterns**: Formulated fail-safe inference workflows that guarantee risk scoring availability even during external database or data warehouse disruptions.

### Results
* **Classification Performance**: Achieved 0.87 recall on fraudulent transactions and an AUPRC of 0.8301 on a 56,962-sample test split with a 577:1 negative-to-positive class imbalance.
* **Measured Server-Side Latency**: Sustained an average execution time of 25.8 ms across 50 consecutive benchmark requests with 0% error rates.
* **Test Suite Verification**: Executed 22 automated integration tests across API, database, and billing modules with a 100% pass rate (22 passed in 25.93s).
* **Codebase Scale**: Delivered 10,965 total lines of code across 80 source files spanning Next.js, FastAPI, and Snowflake analytical schemas.

### Limitations
* **Synthetic PCA Projection**: Feature transformation relies on deterministic MD5 hashing of merchant and location strings rather than computing live principal components across true cardholder banking histories.
* **Unauthenticated Webhook Receiver**: The Clerk identity synchronization endpoint does not cryptographically verify incoming Svix webhook signatures.
* **Omission of Batch Interpretability**: SHAP attribution calculations are disabled during bulk CSV processing to prevent HTTP connection timeouts, substituting string-matching heuristics.

---

## 11. Open Questions for the Author

1. What is the live public URL for the deployed Next.js frontend on Vercel?
2. What is the active production Render URL powering the backend API?
3. What was the outcome or evaluation feedback for the Snowflake CoCo CLI Hackathon 2026 submission?
4. Are there plans to implement cryptographic signature verification (via Svix) on the `/api/v1/webhook/clerk` endpoint?
5. How was the class weighting value ($577.29$) derived during XGBoost training, and were alternative imbalance techniques (e.g., SMOTE) evaluated?
6. Is there a target date to transition the model artifact serialization from legacy Python `.pkl` pickles to native XGBoost JSON/UBJSON format?
7. What target throughput or transactions-per-second (TPS) threshold is anticipated before migrating SQLite/PostgreSQL to a distributed database cluster?
