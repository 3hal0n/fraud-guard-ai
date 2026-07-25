# CLAUDE.md

Guidance for Claude Code sessions working in this repo. For product/feature
docs, see `Readme.md` and `docs/`. This file is about *how the codebase is
built*, not what it does.

## Repo shape

Monorepo, three independently-deployed pieces:

- `backend/` — FastAPI + SQLAlchemy/Postgres + XGBoost/SHAP. Deployed on
  Render (see `Readme.md`) or via `backend/Dockerfile` to Cloud Run.
- `frontend/` — Next.js 16 (App Router), TypeScript, Tailwind v4. Deployed
  on Vercel.
- `coco/` — Snowflake CoCo CLI (Cortex Code) agent pipeline: skills, SQL
  DDL, and the autonomous Ingest → Reason → Decide → Act → Learn workflow.
  This runs through `cortex`, entirely independent of the backend/frontend
  request cycle — see `coco/README.md` before touching anything in here.

## Backend conventions (`backend/`)

- **`main.py` is a single-file router** — every endpoint lives directly in
  `backend/main.py`, no `APIRouter` split. Follow that when adding routes;
  don't introduce a router module for one new endpoint.
- **Graceful degradation over 500s for reads.** Endpoints like
  `get_transactions`, `get_telemetry`, and the `agent_*` routes catch DB/
  external-service errors and return an empty list / safe default with a
  `logger.warning`, not a 500 — the frontend is built to render an empty
  state, not a global error boundary. Writes (`/analyze`, webhooks) still
  raise `HTTPException`.
- **Lazy-import optional integrations.** Stripe (`_get_stripe_client`) and
  Snowflake (`app/services/snowflake_client.py`) are imported inside a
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

## The CoCo pipeline (`coco/`)

The Snowflake CoCo CLI pipeline is a **separate system from the FastAPI
backend**, not a feature inside it. It's driven by a human or a scheduled
job running `cortex`, reads/writes its own Snowflake tables
(`coco/sql/001_schema.sql`), and only touches the backend to (a) reuse the
existing `/api/v1/analyze` scorer instead of reimplementing it, and (b)
POST to `/api/v1/agent/alert` for notifications. The backend's
`agent_*` GET endpoints (`/api/v1/agent/runs`, `/risk-breakdown`,
`/roi-ledger`) are read-only views over those Snowflake tables for
`frontend/src/app/dashboard/agent-workflow`. **Never** add code that shells
out to `cortex` from inside a FastAPI request handler — see
`coco/README.md` for why.

## Commands

```bash
# backend
cd backend && pytest -q
cd backend && uvicorn main:app --reload

# frontend
cd frontend && npm run lint
cd frontend && npx tsc --noEmit
cd frontend && npm run dev

# coco pipeline (requires a configured Snowflake connection)
cortex   # then: $fraud-audit-pipeline audit scripts/fraud_test.csv
```
