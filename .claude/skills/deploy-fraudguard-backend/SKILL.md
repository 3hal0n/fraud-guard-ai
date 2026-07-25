---
name: deploy-fraudguard-backend
description: Build and deploy the FraudGuard FastAPI backend to Google Cloud
  Run using backend/Dockerfile, including the Secret Manager wiring for
  DATABASE_URL/Stripe/Snowflake credentials. Use when the user asks to deploy,
  containerize, or ship the backend to Cloud Run.
---

# Deploy the backend to Cloud Run

Prerequisites: `gcloud` CLI authenticated (`gcloud auth login`), a target
GCP project set (`gcloud config set project <id>`), and
`backend/requirements.txt` up to date (this includes `snowflake-connector-python`
for the `agent_*` endpoints — see `backend/app/services/snowflake_client.py`).

## 1. Put secrets in Secret Manager (once)

Never pass real credentials via `--set-env-vars` — they're visible to
anyone with viewer IAM. Use `--set-secrets` instead:

```bash
echo -n "<value>" | gcloud secrets create fraudguard-db-url --data-file=-
echo -n "<value>" | gcloud secrets create fraudguard-stripe-key --data-file=-
echo -n "<value>" | gcloud secrets create fraudguard-sf-key --data-file=-
```

## 2. Deploy

```bash
gcloud run deploy fraudguard-backend \
  --source backend \
  --region us-central1 \
  --platform managed \
  --min-instances 1 \
  --max-instances 4 \
  --memory 2Gi \
  --cpu 2 \
  --timeout 120 \
  --set-secrets "DATABASE_URL=fraudguard-db-url:latest,STRIPE_SECRET_KEY=fraudguard-stripe-key:latest,SNOWFLAKE_PRIVATE_KEY_FILE=fraudguard-sf-key:latest" \
  --set-env-vars "SNOWFLAKE_ACCOUNT=<account>,SNOWFLAKE_USER=<svc-user>,SNOWFLAKE_ROLE=FRAUDGUARD_SVC" \
  --allow-unauthenticated
```

Notes:
- `--min-instances 1` avoids cold starts for the demo (the XGBoost/SHAP
  models load once at boot in the `lifespan` hook — a cold start pays that
  cost on the first request). This costs a always-on instance; drop it for
  non-demo environments.
- `--source backend` builds `backend/Dockerfile` directly — no separate
  `docker build`/`docker push` step needed.
- `--allow-unauthenticated` because the Next.js frontend calls this over
  plain HTTPS from the browser (`NEXT_PUBLIC_API_URL`). Do not remove this
  without also adding an authenticated proxy layer on the frontend side.
- `--timeout 120` — bulk CSV scoring plus a Snowflake round trip can run
  past gunicorn's 30s default; `backend/Dockerfile`'s gunicorn command
  already sets `--timeout 120` to match.

## 3. Verify

```bash
curl https://<service-url>/api/v1/ping
curl https://<service-url>/api/v1/db-status
curl https://<service-url>/api/v1/agent/runs   # should be [] if Snowflake isn't reachable yet, not a 500
```

If `/agent/runs` 500s instead of returning `[]`, that's a bug in
`app/services/snowflake_client.py`'s error handling, not a missing
Snowflake account — it's designed to degrade to an empty list.
