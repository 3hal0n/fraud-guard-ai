# CLAUDE.md

Guidance for Claude Code sessions working in this repo. For product/feature
docs, see `Readme.md` and `docs/`. This file is about *how the codebase is
built*, not what it does.

## Repo shape

Monorepo: two independently-deployed pieces plus offline ML tooling:

- `backend/` — FastAPI + SQLAlchemy/Postgres + XGBoost/SHAP. Deployed on
  Render (see `Readme.md`) or via `backend/Dockerfile` to Cloud Run.
- `frontend/` — Next.js 16 (App Router), TypeScript, Tailwind v4. Deployed
  on Vercel.
- `ml/` — offline training (`ml/train.py`, Sparkov data in git-ignored `ml/data/`).

## Backend conventions (`backend/`)

- **`main.py` is a single-file router** — every endpoint lives directly in
  `backend/main.py`, no `APIRouter` split. Follow that when adding routes;
  don't introduce a router module for one new endpoint.
- **Graceful degradation over 500s for reads.** Endpoints like
  `get_transactions`, `get_telemetry`, and the Sparring/case-file reads catch DB/
  external-service errors and return an empty list / safe default with a
  `logger.warning`, not a 500 — the frontend is built to render an empty
  state, not a global error boundary. Writes (`/analyze`, webhooks) still
  raise `HTTPException`.
- **Lazy-import optional integrations.** Stripe (`_get_stripe_client`), httpx
  (Groq calls in `app/services/investigator.py`) and xgboost/joblib v2 loading
  are imported inside a
  function, not at module top level, so the app still boots and the test
  suite still collects when those packages/credentials aren't configured.
  Follow this pattern for any new external service.
- **`db.py`** holds every SQLAlchemy model and every query helper — plain
  functions taking a `Session`, not a repository class. `DATABASE_URL`
  drives SQLite-vs-Postgres branching (`IS_SQLITE`) for local dev/tests.
- **Tests**: `backend/tests/conftest.py` patches `db.engine`/`SessionLocal`
  to an in-memory SQLite `StaticPool` *before* `main` is imported — always
  keep that import order if you add fixtures. Run with `pytest -q` from
  `backend/`.
- Model artifacts (`backend/ml-models/*.pkl`) load once in the FastAPI
  `lifespan` hook (`load_models()`); `predict.py` and
  `app/services/explainer.py` (SHAP) both read the same module-level
  `MODEL`/`SCALER` globals — don't reload per-request.

## Frontend conventions (`frontend/`)

- **Dark theme only** — there is no light mode. Cards are
  `bg-[#0A0A0A] border border-white/5 rounded-3xl`, page background
  `bg-[#050505]`, positive/safe state is `cyan-400`, negative/blocked is
  `red-400`/`red-500`, muted text is `slate-400`/`slate-500`. Match this
  exactly rather than introducing new colors or a light-mode variant.
- **Every dashboard page is `"use client"`**, wrapped in
  `<AppLayout>`, and uses the `clerkEnabled` runtime guard before calling
  `useUser()` (see `frontend/src/app/dashboard/page.tsx`) so the app still
  renders when Clerk isn't configured (CI/forks). Data loads via
  `useEffect` + the typed client in `frontend/src/lib/api.ts`, not server
  components — stay consistent even though the App Router supports both.
- **`frontend/src/lib/api.ts`** is the only place that calls the backend.
  One `request<T>()` wrapper, one exported `async function` + response
  `interface` per endpoint. Add new backend routes here before using them
  in a page.
- Nav items live in `frontend/src/components/AppLayout.tsx`
  (`baseNavItems` / `proNavItems` — the latter gated on `plan === "PRO"`).
- Charts use Recharts; see the `dataviz` skill before adding a new chart —
  status colors (cyan/amber/red here) are for *state* (cleared/held/
  blocked), never reused for arbitrary categorical series.

## Agentic AI (see `docs/AgenticAI.md`)

- **Scoring** (`predict.py`): v2 model (named features from
  `app/services/features.py`, calibrated) is used when its artifacts exist in
  `ml-models/`; legacy model + keyword rules are the fallback
  (`FRAUD_MODEL_VERSION=legacy` forces it). Features must only be built by
  `features.build_features` so training and serving cannot drift.
- **Investigator** (`app/services/investigator.py`): Groq LLM, read-only tools
  scoped to one transaction and tenant, schema-validated output, every claim
  must cite a real tool call. Runs in a background task, never in `/analyze`.
  Merchant/location text is untrusted data.
- **Sparring Loop** (`app/sparring/`): attack library -> referee (plain code)
  -> defender candidates -> backtest -> human approval. Rules are a closed DSL
  (`rules_dsl.py`) and can only raise a score. Never let an LLM output execute.
- **Agent payments** (`app/services/agent_commerce.py`): `initiator` mandate
  checks that only raise scores.
- New tables are created by `create_tables()` at startup and mirrored in
  alembic (`0005`, `0006`).

## Commands

```bash
# backend
cd backend && pytest -q          # use backend/.venv
cd backend && uvicorn main:app --reload

# train v2 (needs Sparkov CSVs in ml/data/)
python ml/train.py --train ml/data/fraudTrain.csv --test ml/data/fraudTest.csv --max-rows 300000

# frontend
cd frontend && npm run lint
cd frontend && npx tsc --noEmit
cd frontend && npm run dev

```
