# FraudGuard AI — Architecture Overview

This document describes the architecture of the FraudGuard AI application, the main components, the tech choices, and the AI fraud-detection pipeline (training, serving, and explainability). It explains how data flows through the system and provides recommendations for production hardening, monitoring, and model lifecycle management.

---

## 1. System Summary

FraudGuard AI is a full-stack web application that provides real-time fraud scoring and explainability for payment / transaction events. It contains:
- A modern Next.js frontend for marketing pages and an authenticated dashboard.
- A Python FastAPI backend that exposes REST endpoints for inference, audit history, and admin operations.
- An XGBoost scorer (v2: named, calibrated features; legacy model kept as fallback) served in-process for fast prediction.
- Explainability (SHAP TreeExplainer) to provide per-transaction feature attributions returned to the UI.
- An advisory AI Investigator (Groq LLM) for held payments, and a Sparring Loop that attacks each tenant's own rules and proposes human-approved fixes.
- A small relational database (SQLAlchemy-managed + Alembic migrations) for users, transactions and audit trail.

Key design goals: low-latency inference, reproducible model behavior, explainable predictions, and a developer-friendly frontend.

---

## 2. High-level Components

### Frontend
- Framework: Next.js 16 (app router), React 19
- UI: TypeScript, Tailwind-like utility classes, Framer Motion for micro-interactions
- Auth: Clerk for authentication + hosted sign-in/up flows
- Charts: Recharts for dashboards (ComposedChart / Bar + Line)
- Responsibilities:
  - Marketing pages (public)
  - Auth-protected dashboard (analyze, history, billing, API hub)
  - Calls backend endpoints for model inference and transaction history
  - Renders `risk_factors` & Shap-driven explanations in the "Why was this flagged?" UI

### Backend
- Framework: FastAPI (Python)
- Model artifact loading: joblib / native XGBoost load (artifact stored in repo `ml-models/` or external storage)
- Data access: SQLAlchemy + Alembic migrations (DB configurable, typically Postgres in production)
- Services:
  - /api/v1/analyze — accepts transaction payload, returns `risk_score`, `status`, and `risk_factors`
  - Transaction and audit APIs — create/read historical scan results
  - Explainer service (loaded alongside model) — computes SHAP TreeExplainer values with real feature names (v2) and returns the top 3 drivers
  - Investigator (`app/services/investigator.py`) — Groq tool-calling agent with read-only, tenant-scoped tools; output is schema-validated and every claim must cite a recorded tool call; runs in a background task
  - Sparring Loop (`app/sparring/`) — attack library, referee, defender candidates, backtest, closed rule DSL, approve/shadow/reject; optional nightly run (`SPARRING_NIGHTLY=1`)
  - Agent payments (`app/services/agent_commerce.py`) — `initiator` mandate checks that only raise scores

### ML Components
- Model v2: XGBoost on 11 named features (`app/services/features.py`), isotonic-calibrated, trained by `ml/train.py` on the simulated Sparkov dataset with a time-ordered split. Artifacts: `backend/ml-models/fraud_model_v2.json`, `calibrator.pkl`, `categories.json`, `metrics.json`.
- Legacy model: ULB-trained XGBoost fed hashed merchant/location features; used only if v2 artifacts are missing or `FRAUD_MODEL_VERSION=legacy`.
- One feature function builds features for training and serving, so training/serving skew cannot recur; `tests/test_predict_parity.py` guards the legacy scaler order.
- Explainability: SHAP TreeExplainer over the active model.
- Training gate: `python ml/train.py --gate` fails if a retrain reopens a Sparring hole that the standard fixes close.

### Data & Storage
- Primary DB: relational DB (SQLAlchemy) for users, transactions, transaction details (merchant, category, customer_ref, initiator), outcomes (analyst labels), case files, Sparring holes and rule proposals, API keys
- ML artifacts: stored in `ml-models/` in repo for dev; production should use object storage (S3, Azure Blob) with versioning
- Logs & metrics: application logs, structured events, and metrics (Prometheus / Grafana recommended)

---

## 3. AI Fraud-Detection Pipeline (detailed)

```
every transaction -> TIER 1 scorer (~16 ms median, 19 ms p95 in-process)
    features.build_features(txn, customer history) -> XGBoost -> isotonic calibration
    score = max(model, keyword rules, approved tenant rules, agent mandate flags)
    status from the tenant's review/block thresholds
                 | PENDING_REVIEW, analyst clicks "Run AI investigation"
TIER 2 investigator (seconds): tools -> case file -> analyst decides (advisory)
                 |
TIER 3 sparring loop (on demand / nightly): attacker -> referee -> defender -> backtest -> approve | shadow | reject
```

1. Request. `/api/v1/analyze` accepts amount, merchant, location, time and optional `category`, `customer_ref`, `initiator`.
2. Features. With a `customer_ref`, history is read from `transaction_details` (prior transactions only). Missing history is NaN.
3. Scoring. v2 probability is calibrated to a 0-100 score. Keyword rules are reported separately as `rule_hits`. Approved tenant rules (Sparring) and mandate flags can only raise the score; shadow rules are logged in `shadow_rule_hits`.
4. Explainability. SHAP on the active model returns the top 3 drivers as `risk_factors`.
5. Persistence. The scan, its details and decision are stored (best effort; a DB failure never blocks the response).
6. Investigation. Read-only tools (`get_customer_history`, `get_merchant_stats`, `get_model_explanation`, `run_counterfactual`) feed a Groq LLM; the result is validated and stored in `case_files`. Failures leave the payment in the normal queue.
7. Sparring. Fixed attack transforms are replayed by plain code; fixes are closed-DSL rules (`normalize_keywords`, `velocity`, `high_amount`, `night_amount`) backtested on 720 benign transactions with a 1% false-hold budget, then approved by a person.
8. Feedback. Analysts label outcomes (`outcomes`); labelled frauds from a tenant seed its Sparring attacks. Retrain with `ml/train.py`.

Benchmark (same 60,000-row Sparkov test sample): v2 PR-AUC 0.785, recall at 1% review rate 0.905; previous pipeline 0.006 / 0.004. Sparkov is simulated, so this validates the pipeline, not real-world catch rates.

---

## 4. Operational Concerns & Best Practices

- Model reproducibility
  - Keep the `FEATURE_COLUMNS` and preprocessing pipeline versioned and stored with each model artifact.
  - Tag model artifacts with semantic versioning and training dataset identifiers.

- Latency & scaling
  - Keep model in-process for very low-latency inference.
  - For heavy load, use a dedicated model-serving layer (TF-Serving, TorchServe, or a containerized microservice) and autoscale.

- Explainability cost
  - SHAP for tree models is efficient but still has CPU cost — cache or sample SHAP computations if throughput is very high, or compute full SHAP only for user-triggered requests.

- Security
  - Use Clerk for authentication and secure sessions.
  - Validate input on the backend and rate-limit inference APIs to prevent abuse.
  - Store API keys and secrets in environment variables or a secrets store (Key Vault / AWS Secrets Manager).

- Observability
  - Metrics: request latency, model inference time, SHAP computation time, traffic, error rates.
  - Logging: structured JSON logs containing request id, user id, transaction id, model version, and score (avoid logging PII).
  - Alerts: high error rate, model drift indicators (e.g., sudden change in score distribution), high latency.

- Testing
  - Unit tests for preprocessing, API contract tests for `/api/v1/analyze`.
  - Integration tests for end-to-end inference & SHAP output (existing pytest suite covers backend basics).

---

## 5. Deployment & CI/CD

- Frontend: Next.js app (Vercel) — deploy static pages and server components via Vercel, Netlify, or containerized Node server.
- Backend: Containerize the FastAPI service (Docker) and deploy to Kubernetes / AWS ECS / Azure Container Instances with environment-specific config.
- Model artifacts: store in an artifact registry or object storage and pull at deployment time.
- CI/CD pipeline should run linting, tests, build artifacts, and publish the frontend and backend images.

---

## 6. Suggested Improvements & Roadmap

- Productionize the model lifecycle:
  - Introduce a model registry (e.g., MLflow or a simple artifact naming scheme).
  - Automate retraining, validation, and canary rollout of new model versions.

- Observability & drift detection:
  - Track input feature distributions and label distributions to detect drift.
  - Run offline calibration and performance tracking dashboards.

- Feature store / feature pipelines:
  - Centralize feature transformations in a feature store to ensure parity between training and serving.

- Scalability:
  - If inference throughput grows, move SHAP computation to async workers or provide a sampled explainability endpoint for on-demand deep explainability.

- Security & compliance:
  - Add data retention policies and encryption-at-rest for the DB and model artifacts.
  - Add audit trails for model changes and approvals.

---

## 7. Files & Entry Points (important repo locations)
- Frontend: `frontend/src/` (Next.js app)
- Backend: `backend/main.py` (API), `backend/app/services/explainer.py` (SHAP explainer service)
- ML: `ml/train.py` (training, `--gate`), `backend/ml-models/` (served artifacts), `backend/app/services/features.py`
- Agents: `backend/app/services/investigator.py`, `backend/app/sparring/`, `backend/app/services/agent_commerce.py`
- Design notes: `docs/AgenticAI.md`, `docs/MODEL_CARD.md`, `docs/TestingGuide.md`
- DB migrations: `backend/alembic/` and `alembic.ini`
- Tests: `backend/tests/` (pytest)

---

## 8. Contact & Ownership
- Engineering: application owners and ML engineers should share ownership of model validation, deployment, and monitoring.
- Security & compliance: ensure legal/regulatory review for data retention and explainability features when used in production.

---

This document is a living artifact — update it as architecture or operational practices change.
