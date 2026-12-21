from contextlib import asynccontextmanager
from fastapi import BackgroundTasks, FastAPI, HTTPException, UploadFile, File, Header, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from predict import predict_fraud, predict_fraud_detail, load_models
from app.services.explainer import build_prediction_input, get_prediction_explanation
from app.services.agent_commerce import Initiator, evaluate as evaluate_initiator
from app.services.snowflake_client import query as sf_query, SnowflakeNotConfigured
import uuid
import os
import csv
import importlib
from typing import Literal
from datetime import datetime, timezone
from db import (
    SessionLocal,
    create_tables,
    get_user,
    get_user_by_api_key,
    get_user_telemetry_counts,
    increment_usage,
    save_transaction,
    save_transaction_detail,
    get_customer_history_rows,
    get_transaction_for_user,
    get_transaction_detail,
    set_outcome,
    get_outcome,
    get_case_file,
    upsert_case_file,
    count_case_files_today,
    count_agent_customers_last_hour,
    list_holes,
    list_rule_proposals,
    decide_rule_proposal,
    get_transaction_locations,
    save_or_update_payment,
    get_payment_history,
    get_subscription_by_stripe_subscription_id,
    get_subscription_by_user,
    create_project_api_key,
    list_user_api_keys,
    revoke_api_key,
    get_or_create_rules_engine_settings,
    update_rules_engine_settings,
    set_user_plan,
    upsert_subscription,
    Transaction as TxModel,
)
import logging

logger = logging.getLogger("fraudguard")
# Optional module-level Stripe override (used by tests and local stubs).
stripe = None


# NOTE: avoid creating DB tables at import-time to prevent startup failures

class TransactionRequest(BaseModel):
    """Validated payload from the Next.js frontend."""
    amount: float
    merchant: str
    category: str | None = None
    location: str | None = None
    time: str | None = None          # e.g. "2026-02-26 13:13"
    user_id: str | None = None
    customer_ref: str | None = None  # integrator-supplied hashed customer id
    initiator: Initiator | None = None  # set when an AI agent made the payment


class CheckoutSessionRequest(BaseModel):
    user_id: str


class ApiKeyCreateRequest(BaseModel):
    project_name: str


class RulesEngineSettingsUpdateRequest(BaseModel):
    profile: Literal["GENERAL", "CUSTOM"] = "GENERAL"
    review_threshold: int = Field(default=30, ge=0, le=99)
    block_threshold: int = Field(default=70, ge=1, le=100)
    block_on_location_mismatch: bool = False
    location_mismatch_min_score: int = Field(default=85, ge=1, le=100)


class AgentAlertPayload(BaseModel):
    """Posted by the CoCo `decide-and-act` skill (see coco/skills/decide-and-act)."""
    run_id: str
    action: Literal["block", "hold_summary"]
    txn_id: str | None = None
    user_id: str | None = None
    amount: float | None = None
    rationale: str | None = None
    count: int | None = None
    dollars: float | None = None

# ---------------------------------------------------------------------------
# Lifespan: load ML models + start background jobs once at startup
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs startup logic before the server starts accepting requests,
    and teardown logic when it shuts down."""
    # ---- startup ----
    try:
        create_tables()
        logger.info("Database tables verified")
    except Exception as exc:
        logger.warning("Table verification failed on startup: %s", exc)

    try:
        load_models()
        logger.info("ML models loaded successfully via lifespan")
    except Exception as exc:
        # Log but do NOT crash the server; /analyze will return 500 with a
        # clear message if the models are unavailable.
        logger.error("Failed to load ML models at startup: %s", exc)

    try:
        _schedule_daily_reset()
        logger.info("Scheduled daily usage-reset job")
    except Exception:
        logger.exception("Failed to start background jobs")

    yield  # <- server is live and handling requests

    # ---- shutdown (nothing to tear down currently) ----


app = FastAPI(title="FraudGuard AI - Backend", lifespan=lifespan)

_ALLOWED_ORIGINS = os.environ.get(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_stripe_client():
    secret_key = os.environ.get("STRIPE_SECRET_KEY")
    if not secret_key:
        raise HTTPException(status_code=500, detail="Stripe is not configured")

    stripe_module = stripe
    if stripe_module is None:
        try:
            stripe_module = importlib.import_module("stripe")
        except ModuleNotFoundError:
            raise HTTPException(status_code=500, detail="Stripe SDK is not installed on backend")

    stripe_module.api_key = secret_key
    return stripe_module


def _ts_to_datetime(value):
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(int(value), tz=timezone.utc)
    except Exception:
        return None


def _default_rules_engine_settings() -> dict:
    return {
        "profile": "GENERAL",
        "review_threshold": 30,
        "block_threshold": 70,
        "block_on_location_mismatch": False,
        "location_mismatch_min_score": 85,
    }


def _serialize_rules_engine_settings(row) -> dict:
    return {
        "profile": (row.profile or "GENERAL").upper(),
        "review_threshold": int(row.review_threshold),
        "block_threshold": int(row.block_threshold),
        "block_on_location_mismatch": bool(row.block_on_location_mismatch),
        "location_mismatch_min_score": int(row.location_mismatch_min_score),
    }


def _validate_rules_engine_thresholds(review_threshold: int, block_threshold: int):
    if int(review_threshold) >= int(block_threshold):
        raise HTTPException(status_code=400, detail="review_threshold must be lower than block_threshold")


def _has_location_mismatch_signal(risk_factors: list[dict]) -> bool:
    for factor in risk_factors or []:
        feature = str((factor or {}).get("feature", "")).lower()
        if "location" in feature and ("mismatch" in feature or "anomaly" in feature):
            return True
    return False


def _location_has_mismatch_keywords(location: str) -> bool:
    loc = (location or "").lower()
    risky = ["unknown", "vpn", "proxy", "tor", "offshore", "international"]
    return any(token in loc for token in risky)


def _status_from_rules(score: int, rules: dict, risk_factors: list[dict] | None = None) -> str:
    review_threshold = int(rules.get("review_threshold", 30))
    block_threshold = int(rules.get("block_threshold", 70))
    if score >= block_threshold:
        status = "BLOCK_TRANSACTION"
    elif score >= review_threshold:
        status = "PENDING_REVIEW"
    else:
        status = "APPROVED"

    if bool(rules.get("block_on_location_mismatch", False)):
        min_score = int(rules.get("location_mismatch_min_score", 85))
        if score >= min_score and _has_location_mismatch_signal(risk_factors or []):
            status = "BLOCK_TRANSACTION"

    return status


def _stripe_error_detail(exc: Exception, fallback: str) -> str:
    message = getattr(exc, "user_message", None) or getattr(exc, "message", None)
    if isinstance(message, str) and message.strip():
        return message.strip()

    error = getattr(exc, "error", None)
    if error is not None:
        error_message = getattr(error, "message", None)
        if isinstance(error_message, str) and error_message.strip():
            return error_message.strip()

    response = getattr(exc, "json_body", None)
    if isinstance(response, dict):
        err = response.get("error") or {}
        if isinstance(err, dict):
            error_message = err.get("message")
            if isinstance(error_message, str) and error_message.strip():
                return error_message.strip()

    fallback_message = str(exc).strip()
    if fallback_message:
        return fallback_message

    return fallback


@app.post("/api/v1/webhook/clerk")
async def clerk_webhook(request: dict):
    """Simple Clerk webhook receiver to create/sync users.
    Expected JSON shape: {"type":"user.created", "data": {"id": "user_...", "email": "..."}}
    This endpoint does NOT currently validate webhook signatures — add verification in production.
    """
    try:
        ev_type = request.get("type")
        data = request.get("data") or request.get("user") or {}
        if not data:
            raise HTTPException(status_code=400, detail="Missing user data")

        if ev_type and ev_type.startswith("user") or data.get("id"):
            user_id = data.get("id")
            email = data.get("email") or data.get("primary_email_address")
            if not user_id:
                raise HTTPException(status_code=400, detail="Missing user id")
            db = SessionLocal()
            try:
                # create or update user
                from db import create_user_if_not_exists
                u = create_user_if_not_exists(db, user_id, email)
                return {"ok": True, "user_id": u.id}
            finally:
                db.close()
        else:
            return {"ok": True, "message": "ignored event"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/create-checkout-session")
async def create_checkout_session(payload: CheckoutSessionRequest):
    """Create a Stripe Checkout Session for subscription upgrade."""
    user_id = (payload.user_id or "").strip()
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")

    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)

        if (user.plan or "FREE").upper() == "PRO":
            raise HTTPException(status_code=409, detail="User is already on the PRO plan")

        stripe_client = _get_stripe_client()
        price_id = os.environ.get("STRIPE_PRICE_ID")
        success_url = os.environ.get(
            "STRIPE_SUCCESS_URL",
            "http://localhost:3000/dashboard/billing?upgrade=success",
        )
        cancel_url = os.environ.get(
            "STRIPE_CANCEL_URL",
            "http://localhost:3000/dashboard/billing?upgrade=cancel",
        )

        if not price_id:
            raise HTTPException(status_code=500, detail="STRIPE_PRICE_ID is not configured")

        try:
            configured_price = stripe_client.Price.retrieve(price_id)
        except Exception as exc:
            detail = _stripe_error_detail(
                exc,
                "Stripe price could not be loaded. Check that STRIPE_SECRET_KEY and STRIPE_PRICE_ID belong to the same Stripe account.",
            )
            raise HTTPException(status_code=400, detail=detail)

        if not configured_price.get("recurring"):
            raise HTTPException(
                status_code=400,
                detail="Configured Stripe price is not recurring. Set STRIPE_PRICE_ID to a recurring monthly or annual price.",
            )

        try:
            session = stripe_client.checkout.Session.create(
                mode="subscription",
                line_items=[{"price": price_id, "quantity": 1}],
                success_url=success_url,
                cancel_url=cancel_url,
                client_reference_id=user_id,
                metadata={"user_id": user_id},
                allow_promotion_codes=True,
            )
        except Exception as exc:
            logger.exception("Stripe checkout session creation failed for user_id=%s", user_id)
            detail = _stripe_error_detail(
                exc,
                "Failed to create Stripe checkout session. Verify that STRIPE_SECRET_KEY and STRIPE_PRICE_ID are valid for the same Stripe account.",
            )
            raise HTTPException(status_code=400, detail=detail)

        checkout_url = session.get("url")
        if not checkout_url:
            raise HTTPException(status_code=502, detail="Stripe did not return a checkout URL")

        return {"checkout_url": checkout_url}
    except HTTPException:
        raise
    finally:
        db.close()

@app.post("/api/v1/webhook/stripe")
async def stripe_webhook(request: Request, stripe_signature: str | None = Header(default=None, alias="Stripe-Signature")):
    """Handle Stripe events and upgrade users after successful checkout."""
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET")
    if not webhook_secret:
        raise HTTPException(status_code=500, detail="Stripe webhook is not configured")
    if not stripe_signature:
        raise HTTPException(status_code=400, detail="Missing Stripe-Signature header")

    payload = await request.body()
    stripe_client = _get_stripe_client()

    try:
        event = stripe_client.Webhook.construct_event(payload, stripe_signature, webhook_secret)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid webhook payload")
    except Exception as exc:
        # Handle signature verification differences across Stripe SDK versions.
        if exc.__class__.__name__ == "SignatureVerificationError":
            raise HTTPException(status_code=400, detail="Invalid Stripe signature")
        raise
    event_type = event.get("type")
    if event_type == "checkout.session.completed":
        session_obj = event.get("data", {}).get("object", {})
        user_id = (
            (session_obj.get("metadata") or {}).get("user_id")
            or session_obj.get("client_reference_id")
        )

        if not user_id:
            logger.warning("checkout.session.completed without user_id metadata")
            return {"received": True, "ignored": True}

        db = SessionLocal()
        try:
            user = get_user(db, user_id)
            if not user:
                from db import create_user_if_not_exists
                user = create_user_if_not_exists(db, user_id)
            set_user_plan(db, user, "PRO")

            stripe_subscription_id = session_obj.get("subscription")
            stripe_customer_id = session_obj.get("customer")
            period_end = None
            sub_status = "active"
            cancel_at_period_end = False
            if stripe_subscription_id:
                try:
                    sub = stripe_client.Subscription.retrieve(stripe_subscription_id)
                    period_end = _ts_to_datetime(sub.get("current_period_end"))
                    sub_status = (sub.get("status") or "active").lower()
                    cancel_at_period_end = bool(sub.get("cancel_at_period_end"))
                except Exception as sub_exc:
                    logger.warning("Failed to fetch Stripe subscription details: %s", sub_exc)

            upsert_subscription(
                db,
                user_id=user_id,
                stripe_customer_id=stripe_customer_id,
                stripe_subscription_id=stripe_subscription_id,
                status=sub_status,
                current_period_end=period_end,
                cancel_at_period_end=cancel_at_period_end,
            )

            amount_total = (session_obj.get("amount_total") or 0) / 100.0
            currency = (session_obj.get("currency") or "usd").lower()
            save_or_update_payment(
                db,
                user_id=user_id,
                amount=amount_total,
                currency=currency,
                status="paid",
                paid_at=datetime.now(timezone.utc),
                stripe_invoice_id=session_obj.get("invoice"),
                stripe_payment_intent_id=session_obj.get("payment_intent"),
            )
        finally:
            db.close()

    elif event_type in {"invoice.payment_succeeded", "invoice.payment_failed"}:
        invoice = event.get("data", {}).get("object", {})
        stripe_subscription_id = invoice.get("subscription")
        db = SessionLocal()
        try:
            sub_row = None
            if stripe_subscription_id:
                sub_row = get_subscription_by_stripe_subscription_id(db, stripe_subscription_id)
            user_id = sub_row.user_id if sub_row else None
            if not user_id:
                logger.warning("Invoice webhook could not map subscription to user")
                return {"received": True, "ignored": True}

            paid = event_type == "invoice.payment_succeeded"
            save_or_update_payment(
                db,
                user_id=user_id,
                amount=(invoice.get("amount_paid") or invoice.get("amount_due") or 0) / 100.0,
                currency=(invoice.get("currency") or "usd").lower(),
                status="paid" if paid else "failed",
                paid_at=_ts_to_datetime(invoice.get("status_transitions", {}).get("paid_at")) if paid else datetime.now(timezone.utc),
                stripe_invoice_id=invoice.get("id"),
                stripe_payment_intent_id=invoice.get("payment_intent"),
            )

            period_end = _ts_to_datetime(invoice.get("lines", {}).get("data", [{}])[0].get("period", {}).get("end"))
            upsert_subscription(
                db,
                user_id=user_id,
                stripe_customer_id=invoice.get("customer"),
                stripe_subscription_id=stripe_subscription_id,
                status="active" if paid else "past_due",
                current_period_end=period_end,
                cancel_at_period_end=False,
            )
            user = get_user(db, user_id)
            if user:
                set_user_plan(db, user, "PRO" if paid else "FREE")
        finally:
            db.close()

    elif event_type in {"customer.subscription.updated", "customer.subscription.deleted"}:
        sub_obj = event.get("data", {}).get("object", {})
        stripe_subscription_id = sub_obj.get("id")
        status = (sub_obj.get("status") or "inactive").lower()
        db = SessionLocal()
        try:
            sub_row = get_subscription_by_stripe_subscription_id(db, stripe_subscription_id)
            if not sub_row:
                logger.warning("Subscription webhook received for unknown subscription id")
                return {"received": True, "ignored": True}

            period_end = _ts_to_datetime(sub_obj.get("current_period_end"))
            cancel_at_period_end = bool(sub_obj.get("cancel_at_period_end"))
            upsert_subscription(
                db,
                user_id=sub_row.user_id,
                stripe_customer_id=sub_obj.get("customer"),
                stripe_subscription_id=stripe_subscription_id,
                status=status,
                current_period_end=period_end,
                cancel_at_period_end=cancel_at_period_end,
            )

            plan = "PRO" if status in {"active", "trialing", "past_due"} else "FREE"
            user = get_user(db, sub_row.user_id)
            if user:
                set_user_plan(db, user, plan)
        finally:
            db.close()

    return {"received": True}


@app.get("/api/v1/billing/{user_id}")
async def get_billing_overview(user_id: str, limit: int = 20):
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)

        subscription = get_subscription_by_user(db, user_id)
        history = get_payment_history(db, user_id, limit=min(max(limit, 1), 100))
        now = datetime.now(timezone.utc)

        next_payment_at = subscription.current_period_end if subscription else None
        if next_payment_at and next_payment_at.tzinfo is None:
            next_payment_at = next_payment_at.replace(tzinfo=timezone.utc)
        subscription_status = (subscription.status if subscription else "inactive")
        is_active = bool(
            subscription
            and subscription.status in {"active", "trialing", "past_due"}
            and (next_payment_at is None or next_payment_at >= now)
        )

        if user.plan == "PRO" and not is_active:
            set_user_plan(db, user, "FREE")
            user = get_user(db, user_id)

        return {
            "user_id": user_id,
            "plan": (user.plan or "FREE").upper(),
            "subscription": {
                "status": subscription_status,
                "cancel_at_period_end": bool(subscription.cancel_at_period_end) if subscription else False,
                "current_period_end": next_payment_at.isoformat() if next_payment_at else None,
                "next_payment_at": next_payment_at.isoformat() if next_payment_at else None,
                "stripe_subscription_id": subscription.stripe_subscription_id if subscription else None,
            },
            "history": [
                {
                    "id": p.id,
                    "invoice_id": p.stripe_invoice_id,
                    "amount": float(p.amount),
                    "currency": p.currency,
                    "status": p.status,
                    "paid_at": p.paid_at.isoformat() if p.paid_at else None,
                    "created_at": p.created_at.isoformat() if p.created_at else None,
                }
                for p in history
            ],
        }
    finally:
        db.close()


def _seconds_until_next_utc_midnight():
    from datetime import datetime, timedelta
    now = datetime.utcnow()
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((tomorrow - now).total_seconds())


def _schedule_daily_reset():
    import threading
    def _reset_and_reschedule():
        db = SessionLocal()
        try:
            from db import reset_daily_usage_all
            reset_daily_usage_all(db)
            logger.info("daily_usage reset performed")
        except Exception as e:
            logger.exception("Failed to reset daily usage: %s", e)
        finally:
            db.close()
        # schedule next run
        t = threading.Timer(24 * 3600, _reset_and_reschedule)
        t.daemon = True
        t.start()

    # initial schedule to next midnight UTC
    initial = _seconds_until_next_utc_midnight()
    t0 = threading.Timer(initial, _reset_and_reschedule)
    t0.daemon = True
    t0.start()


@app.get("/")
async def root():
    return {"message": "FraudGuard AI backend is running"}


@app.get("/api/v1/ping")
async def keep_awake():
    """Lightweight endpoint used by external cron services to prevent free-tier
    Render instances from sleeping. This endpoint performs zero logic and is
    safe to ping frequently (every 14 minutes recommended).
    """
    return {"status": "FraudGuard AI is awake"}


@app.get("/api/v1/db-status")
async def db_status():
    """Check DB connectivity and return status."""
    try:
        from check_db import test_connection
        ok, msg = test_connection()
        if ok:
            return {"db": "ok", "message": msg}
        else:
            raise HTTPException(status_code=500, detail=f"DB error: {msg}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/user/{user_id}")
async def get_user_info(user_id: str):
    """Return plan and daily_usage for a given user.

    Falls back to a default FREE-plan stub when the DB is unreachable
    so the frontend can still render without a 500 error.
    """
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)
        daily_limit = 5 if (user.plan or "FREE").upper() == "FREE" else None
        return {
            "user_id": user.id,
            "email": user.email,
            "plan": user.plan or "FREE",
            "daily_usage": user.daily_usage or 0,
            "daily_limit": daily_limit,
            "db_available": True,
        }
    except HTTPException:
        raise
    except Exception as e:
        # DB unreachable — return a safe default so the frontend doesn't break
        logger.warning("get_user_info DB error for %s: %s", user_id, e)
        return {
            "user_id": user_id,
            "email": None,
            "plan": "FREE",
            "daily_usage": 0,
            "daily_limit": 5,
            "db_available": False,
        }
    finally:
        try:
            db.close()
        except Exception:
            pass


@app.get("/api/v1/user/{user_id}/rules-engine")
async def get_rules_engine_settings(user_id: str):
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)

        row = get_or_create_rules_engine_settings(db, user_id)
        can_edit = (user.plan or "FREE").upper() == "PRO"
        return {
            "user_id": user_id,
            **_serialize_rules_engine_settings(row),
            "can_edit": can_edit,
        }
    finally:
        db.close()


@app.put("/api/v1/user/{user_id}/rules-engine")
async def put_rules_engine_settings(user_id: str, payload: RulesEngineSettingsUpdateRequest):
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)

        if (user.plan or "FREE").upper() != "PRO":
            raise HTTPException(status_code=403, detail="Rules Engine customization is available on the PRO plan")

        _validate_rules_engine_thresholds(payload.review_threshold, payload.block_threshold)

        row = update_rules_engine_settings(
            db,
            user_id=user_id,
            profile=payload.profile,
            review_threshold=payload.review_threshold,
            block_threshold=payload.block_threshold,
            block_on_location_mismatch=payload.block_on_location_mismatch,
            location_mismatch_min_score=payload.location_mismatch_min_score,
        )

        return {
            "user_id": user_id,
            **_serialize_rules_engine_settings(row),
            "can_edit": True,
        }
    finally:
        db.close()


@app.get("/api/v1/transactions/{user_id}")
async def get_transactions(user_id: str, limit: int = 20):
    """Return recent transactions for a user, newest first.

    Returns an empty list when DB is unreachable so the frontend
    renders gracefully instead of crashing.
    """
    db = SessionLocal()
    try:
        txns = (
            db.query(TxModel)
            .filter(TxModel.user_id == user_id)
            .order_by(TxModel.created_at.desc())
            .limit(limit)
            .all()
        )
        location_map = get_transaction_locations(db, [str(t.id) for t in txns])
        decision_map: dict[str, str | None] = {}
        outcome_map: dict[str, str] = {}
        try:
            for t in txns:
                d = get_transaction_detail(db, str(t.id))
                decision_map[str(t.id)] = d.status if d else None
                o = get_outcome(db, str(t.id))
                if o:
                    outcome_map[str(t.id)] = o.label
        except Exception as extra_exc:
            logger.warning("get_transactions extras unavailable: %s", extra_exc)

        return [
            {
                "id": t.id,
                "amount": float(t.amount),
                "risk_score": float(t.risk_score),  # already 0-1 in DB
                "status": "risk" if float(t.risk_score) >= 0.50 else "safe",
                "timestamp": t.created_at.isoformat() if t.created_at else None,
                "location": location_map.get(str(t.id)),
                "decision": decision_map.get(str(t.id)),
                "outcome": outcome_map.get(str(t.id)),
            }
            for t in txns
        ]
    except Exception as e:
        logger.warning("get_transactions DB error for %s: %s", user_id, e)
        return []  # empty list — frontend handles this gracefully
    finally:
        try:
            db.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Agentic AI: outcomes + Investigator (docs/AgenticAI.md, phases 1-2)
# ---------------------------------------------------------------------------

class OutcomeRequest(BaseModel):
    user_id: str
    label: Literal["fraud", "legit"]


def _investigations_per_day() -> int:
    try:
        return int(os.environ.get("INVESTIGATIONS_PER_DAY", "20"))
    except ValueError:
        return 20


def _serialize_case_file(row) -> dict:
    import json as _json

    if row is None:
        return {"status": "none", "case_file": None}
    body = None
    if row.body:
        try:
            body = _json.loads(row.body)
        except ValueError:
            body = None
    return {
        "status": row.status,
        "recommendation": row.recommendation,
        "case_file": body,
        "model": row.model,
        "error": row.error,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@app.post("/api/v1/transactions/{tx_id}/outcome")
async def record_outcome(tx_id: str, payload: OutcomeRequest):
    """Record whether a transaction turned out to be fraud (training signal)."""
    db = SessionLocal()
    try:
        if get_transaction_for_user(db, tx_id, payload.user_id) is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        set_outcome(db, tx_id, payload.label)
        return {"tx_id": tx_id, "label": payload.label}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("record_outcome failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to record outcome")
    finally:
        db.close()


@app.post("/api/v1/transactions/{tx_id}/investigate", status_code=202)
async def investigate(tx_id: str, user_id: str, background_tasks: BackgroundTasks):
    """Queue an Investigator run for a held transaction. Advisory only."""
    from app.services import investigator

    if not investigator.is_configured():
        raise HTTPException(status_code=503, detail="Investigator is not configured (GROQ_API_KEY)")
    db = SessionLocal()
    try:
        if get_transaction_for_user(db, tx_id, user_id) is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        existing = get_case_file(db, tx_id)
        if existing is not None and existing.status == "pending":
            return {"status": "pending"}
        if existing is None and count_case_files_today(db, user_id) >= _investigations_per_day():
            raise HTTPException(status_code=429, detail="Daily investigation limit reached")
        upsert_case_file(db, tx_id, user_id, status="pending", error=None)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("investigate enqueue failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to start investigation")
    finally:
        db.close()

    background_tasks.add_task(investigator.investigate_transaction, SessionLocal, tx_id, user_id)
    return {"status": "pending"}


@app.get("/api/v1/transactions/{tx_id}/case-file")
async def get_transaction_case_file(tx_id: str, user_id: str):
    """Return the Investigator case file, or an empty state on any error."""
    db = SessionLocal()
    try:
        if get_transaction_for_user(db, tx_id, user_id) is None:
            return {"status": "none", "case_file": None}
        return _serialize_case_file(get_case_file(db, tx_id))
    except Exception as exc:
        logger.warning("get_case_file error for %s: %s", tx_id, exc)
        return {"status": "none", "case_file": None}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Sparring Loop (docs/AgenticAI.md, tier 3): PRO-only, human-approved rules
# ---------------------------------------------------------------------------

class ProposalDecisionRequest(BaseModel):
    user_id: str
    decision: Literal["approve", "reject", "shadow"]


def _require_pro(db, user_id: str):
    user = get_user(db, user_id)
    if user is None or (user.plan or "FREE").upper() != "PRO":
        raise HTTPException(status_code=403, detail="Sparring Loop requires the PRO plan")
    return user


@app.post("/api/v1/sparring/run")
def run_sparring_loop(user_id: str):
    """Attack this tenant's own configuration, then propose backtested fixes. Sync: runs in the threadpool."""
    from app.sparring.engine import run_sparring

    db = SessionLocal()
    try:
        _require_pro(db, user_id)
        review = _default_rules_engine_settings()["review_threshold"]
        try:
            review = int(_serialize_rules_engine_settings(get_or_create_rules_engine_settings(db, user_id))["review_threshold"])
        except Exception as rules_exc:
            logger.warning("Sparring using default review threshold: %s", rules_exc)
        return run_sparring(db, user_id, review_threshold=review)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Sparring run failed: %s", exc)
        raise HTTPException(status_code=500, detail="Sparring run failed")
    finally:
        db.close()


@app.get("/api/v1/sparring/{user_id}")
async def get_sparring_state(user_id: str):
    import json as _json

    db = SessionLocal()
    try:
        holes = [
            {
                "id": h.id, "key": h.key, "title": h.title, "attempts": h.attempts,
                "bypasses": h.bypasses, "exposure": float(h.exposure),
                "example": _json.loads(h.example) if h.example else None,
            }
            for h in list_holes(db, user_id)
        ]
        proposals = [
            {
                "id": p.id, "hole_key": p.hole_key, "description": p.description, "status": p.status,
                "rule": _json.loads(p.rule), "backtest": _json.loads(p.backtest) if p.backtest else None,
            }
            for p in list_rule_proposals(db, user_id)
        ]
        return {"holes": holes, "proposals": proposals}
    except Exception as exc:
        logger.warning("get_sparring_state error for %s: %s", user_id, exc)
        return {"holes": [], "proposals": []}
    finally:
        db.close()


@app.post("/api/v1/sparring/proposals/{proposal_id}/decision")
async def decide_sparring_proposal(proposal_id: int, payload: ProposalDecisionRequest):
    db = SessionLocal()
    try:
        _require_pro(db, payload.user_id)
        status = {"approve": "approved", "reject": "rejected", "shadow": "shadow"}[payload.decision]
        row = decide_rule_proposal(db, payload.user_id, proposal_id, status)
        if row is None:
            raise HTTPException(status_code=404, detail="Proposal not found")
        return {"id": row.id, "status": row.status}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("decide proposal failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to record decision")
    finally:
        db.close()


@app.get("/api/v1/telemetry/{user_id}")
async def get_telemetry(user_id: str):
    """Return telemetry counters sourced from the transactions table."""
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            create_user_if_not_exists(db, user_id)
        counts = get_user_telemetry_counts(db, user_id)
        return {
            "user_id": user_id,
            "total_scans": counts["total_scans"],
            "high_risk_detected": counts["high_risk_detected"],
            "db_available": True,
        }
    except Exception as e:
        logger.warning("get_telemetry DB error for %s: %s", user_id, e)
        return {
            "user_id": user_id,
            "total_scans": 0,
            "high_risk_detected": 0,
            "db_available": False,
        }
    finally:
        try:
            db.close()
        except Exception:
            pass


@app.get("/api/v1/user/{user_id}/api-key")
async def get_user_api_key(user_id: str):
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)
        if (user.plan or "FREE").upper() != "PRO":
            raise HTTPException(status_code=403, detail="API keys are available on the PRO plan")
        keys = list_user_api_keys(db, user_id)
        active = [k for k in keys if k.is_active]
        latest = active[0] if active else None
        return {
            "user_id": user.id,
            "api_key": None,
            "has_api_key": bool(active),
            "latest_key_prefix": latest.key_prefix if latest else None,
            "keys": [
                {
                    "id": k.id,
                    "project_name": k.project_name,
                    "key_prefix": k.key_prefix,
                    "is_active": bool(k.is_active),
                    "created_at": k.created_at.isoformat() if k.created_at else None,
                    "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
                    "revoked_at": k.revoked_at.isoformat() if k.revoked_at else None,
                }
                for k in keys
            ],
        }
    finally:
        db.close()


@app.post("/api/v1/user/{user_id}/api-key")
async def generate_user_api_key(user_id: str, payload: ApiKeyCreateRequest | None = None):
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)

        if (user.plan or "FREE").upper() != "PRO":
            raise HTTPException(status_code=403, detail="API keys are available on the PRO plan")

        project_name = (payload.project_name if payload else "Default").strip() if payload else "Default"
        if not project_name:
            raise HTTPException(status_code=400, detail="project_name is required")
        if len(project_name) > 100:
            raise HTTPException(status_code=400, detail="project_name must be 100 characters or fewer")

        created, raw_key = create_project_api_key(db, user_id=user.id, project_name=project_name)
        return {
            "user_id": user.id,
            "api_key": raw_key,
            "project_name": created.project_name,
            "key_id": created.id,
            "key_prefix": created.key_prefix,
            "generated": True,
        }
    finally:
        db.close()


@app.get("/api/v1/user/{user_id}/api-keys")
async def list_api_keys(user_id: str):
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)
        if (user.plan or "FREE").upper() != "PRO":
            raise HTTPException(status_code=403, detail="API keys are available on the PRO plan")

        keys = list_user_api_keys(db, user_id)
        return {
            "user_id": user.id,
            "keys": [
                {
                    "id": k.id,
                    "project_name": k.project_name,
                    "key_prefix": k.key_prefix,
                    "is_active": bool(k.is_active),
                    "created_at": k.created_at.isoformat() if k.created_at else None,
                    "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
                    "revoked_at": k.revoked_at.isoformat() if k.revoked_at else None,
                }
                for k in keys
            ],
        }
    finally:
        db.close()


@app.post("/api/v1/user/{user_id}/api-keys/{key_id}/revoke")
async def revoke_user_api_key(user_id: str, key_id: int):
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        if (user.plan or "FREE").upper() != "PRO":
            raise HTTPException(status_code=403, detail="API keys are available on the PRO plan")

        row = revoke_api_key(db, key_id=key_id, user_id=user_id)
        if not row:
            raise HTTPException(status_code=404, detail="API key not found")

        return {
            "user_id": user_id,
            "key_id": row.id,
            "revoked": True,
            "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        }
    finally:
        db.close()


@app.post("/api/v1/analyze")
async def analyze(
    transaction: TransactionRequest,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
):
    # SessionLocal() is lazy — the actual TCP connection happens on first query.
    # We therefore wrap individual DB operations (not SessionLocal) in try/except.
    db = SessionLocal()
    try:
        user_id = transaction.user_id
        db_ok = True
        user = None

        # Accept direct API usage via X-API-Key for automation clients.
        if x_api_key:
            try:
                user = get_user_by_api_key(db, x_api_key)
                if not user:
                    raise HTTPException(status_code=401, detail="Invalid API key")
                user_id = user.id
            except HTTPException:
                raise
            except Exception as key_exc:
                logger.warning("API key lookup failed: %s", key_exc)
                raise HTTPException(status_code=500, detail="Failed to validate API key")

        # ── Guardrail (requires DB) ─────────────────────────────────────────
        if user_id:
            try:
                user = user or get_user(db, user_id)
                if not user:
                    # Auto-create the user row on first scan (Clerk is the auth
                    # source of truth; we just need a DB record for quota tracking)
                    from db import create_user_if_not_exists
                    user = create_user_if_not_exists(db, user_id)
                if (user.plan or "FREE").upper() == "FREE" and (user.daily_usage or 0) >= 5:
                    raise HTTPException(status_code=402, detail="Daily usage limit exceeded for FREE plan")
            except HTTPException:
                raise  # propagate 402 as intended
            except Exception as guard_exc:
                # DB unreachable — skip guardrail, log, continue with inference
                logger.warning("Guardrail DB lookup failed; skipping: %s", guard_exc)
                db_ok = False

        # ── Inference ───────────────────────────────────────────────────────
        history: list[dict] = []
        if db_ok and user_id and transaction.customer_ref:
            try:
                history = get_customer_history_rows(db, user_id, transaction.customer_ref)
            except Exception as hist_exc:
                db.rollback()
                logger.warning("Customer history unavailable; scoring without it: %s", hist_exc)

        detail = predict_fraud_detail(
            amount=transaction.amount,
            merchant=transaction.merchant,
            location=transaction.location or "",
            time_str=transaction.time or "",
            category=transaction.category or "",
            history=history,
        )
        score, is_fraud = detail["risk_score"], detail["is_fraud"]

        shadow_hits: list[str] = []
        if db_ok and user_id:
            try:
                from app.sparring import rules_dsl
                import json as _json
                import predict as _predict
                from app.services.features import parse_ts

                live, shadow = [], []
                for prop in list_rule_proposals(db, user_id, statuses=("approved", "shadow")):
                    (live if prop.status == "approved" else shadow).append(rules_dsl.parse_rule(_json.loads(prop.rule)))
                if live or shadow:
                    kw = dict(
                        amount=transaction.amount, merchant=transaction.merchant,
                        location=transaction.location or "", ts=parse_ts(transaction.time),
                        history=history, heuristic_fn=_predict._heuristic_score,
                    )
                    floor, live_hits = rules_dsl.apply_rules(live, **kw)
                    _, shadow_hits = rules_dsl.apply_rules(shadow, **kw)
                    if floor > score:
                        score = floor
                        is_fraud = score >= 50
                    detail["rule_hits"] = list(detail["rule_hits"]) + live_hits
            except Exception as rule_exc:
                logger.warning("Tenant rules skipped: %s", rule_exc)

        mandate_flags: list[str] = []
        if transaction.initiator is not None and transaction.initiator.type == "agent":
            try:
                from app.services.features import parse_ts as _parse_ts

                agent_customers = 0
                if db_ok and user_id and transaction.initiator.agent_id:
                    try:
                        agent_customers = count_agent_customers_last_hour(db, user_id, transaction.initiator.agent_id)
                        if transaction.customer_ref:
                            agent_customers += 1  # include this payment's customer
                    except Exception as agent_exc:
                        db.rollback()
                        logger.warning("Agent velocity unavailable: %s", agent_exc)
                floor, mandate_flags = evaluate_initiator(
                    transaction.initiator,
                    amount=transaction.amount,
                    merchant=transaction.merchant,
                    ts=_parse_ts(transaction.time),
                    customers_last_hour=agent_customers,
                )
                if floor > score:
                    score = floor
                    is_fraud = score >= 50
                detail["rule_hits"] = list(detail["rule_hits"]) + mandate_flags
            except Exception as mandate_exc:
                logger.warning("Mandate evaluation skipped: %s", mandate_exc)

        rules = _default_rules_engine_settings()
        if user and (user.plan or "FREE").upper() == "PRO":
            try:
                rules_row = get_or_create_rules_engine_settings(db, user.id)
                rules = _serialize_rules_engine_settings(rules_row)
            except Exception as rules_exc:
                logger.warning("Failed to load rules engine settings; using defaults: %s", rules_exc)

        # ── Persist (best-effort; failure must not mask the result) ─────────
        tx_id = None
        if db_ok:
            try:
                tx_id = str(uuid.uuid4())
                save_transaction(
                    db,
                    tx_id,
                    user_id,
                    float(transaction.amount),
                    int(score),
                    transaction.location,
                )
                if user_id:
                    user = user or get_user(db, user_id)
                    increment_usage(db, user, 1)
            except Exception as persist_exc:
                logger.warning("Failed to persist transaction: %s", persist_exc)

        risk_factors = []
        try:
            explanation_input = build_prediction_input(
                amount=transaction.amount,
                merchant=transaction.merchant,
                location=transaction.location or "",
                time_str=transaction.time or "",
                category=transaction.category or "",
                history=history,
            )
            risk_factors = get_prediction_explanation(explanation_input, risk_score=score)
        except Exception as explainer_exc:
            logger.warning("Failed to compute prediction explanation: %s", explainer_exc)

        status = _status_from_rules(int(score), rules, risk_factors)

        if db_ok and tx_id:
            try:
                save_transaction_detail(
                    db,
                    tx_id,
                    transaction.merchant,
                    transaction.category,
                    transaction.customer_ref,
                    transaction.time,
                    detail["ml_score"],
                    detail["rule_hits"],
                    status,
                    transaction.initiator.type if transaction.initiator else None,
                    transaction.initiator.agent_id if transaction.initiator else None,
                )
            except Exception as detail_exc:
                db.rollback()
                logger.warning("Failed to persist transaction detail: %s", detail_exc)

        return {
            "transaction_id": tx_id,
            "risk_score": int(score),
            "is_fraud": is_fraud,
            "status": status,
            "db_available": db_ok,
            "applied_rules": rules,
            "risk_factors": risk_factors,
            "ml_score": detail["ml_score"],
            "rule_hits": detail["rule_hits"],
            "shadow_rule_hits": shadow_hits,
            "mandate_flags": mandate_flags,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error in /api/v1/analyze: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try:
            db.close()
        except Exception:
            pass


@app.post("/api/v1/analyze/bulk-csv")
async def analyze_bulk_csv(user_id: str = Form(...), file: UploadFile = File(...)):
    """Process up to 100 transactions from CSV and return only flagged rows."""
    db = SessionLocal()
    try:
        user = get_user(db, user_id)
        if not user:
            from db import create_user_if_not_exists
            user = create_user_if_not_exists(db, user_id)

        if (user.plan or "FREE").upper() != "PRO":
            raise HTTPException(status_code=403, detail="Bulk CSV audit is available on the PRO plan")

        raw = await file.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded")

        reader = csv.DictReader(text.splitlines())
        if not reader.fieldnames:
            raise HTTPException(status_code=400, detail="CSV is missing a header row")

        required_columns = {"amount", "merchant"}
        missing = [col for col in required_columns if col not in set(reader.fieldnames)]
        if missing:
            raise HTTPException(status_code=400, detail=f"CSV missing required columns: {', '.join(missing)}")

        rows = list(reader)
        if len(rows) == 0:
            return {
                "processed_rows": 0,
                "flagged_rows": [],
            }
        if len(rows) > 100:
            raise HTTPException(status_code=400, detail="CSV limit is 100 transactions per upload")

        flagged_rows = []
        processed = 0
        rules = _default_rules_engine_settings()
        try:
            rules_row = get_or_create_rules_engine_settings(db, user_id)
            rules = _serialize_rules_engine_settings(rules_row)
        except Exception as rules_exc:
            logger.warning("Failed to load rules engine settings for bulk audit; using defaults: %s", rules_exc)

        for idx, row in enumerate(rows, start=1):
            try:
                amount = float(row.get("amount", "").strip())
                merchant = (row.get("merchant") or "").strip()
                if not merchant:
                    raise ValueError("merchant is required")

                location = (row.get("location") or "").strip()
                time_str = (row.get("time") or "").strip()

                score, is_fraud = predict_fraud(
                    amount=amount,
                    merchant=merchant,
                    location=location,
                    time_str=time_str,
                )
                synthetic_factors = []
                if _location_has_mismatch_keywords(location):
                    synthetic_factors.append({"feature": "Location/merchant mismatch", "contribution": 0.0})
                status = _status_from_rules(int(score), rules, synthetic_factors)
                processed += 1

                tx_id = str(uuid.uuid4())
                try:
                    save_transaction(db, tx_id, user_id, amount, int(score), location)
                except Exception as persist_exc:
                    logger.warning("Bulk persist failed for row %s: %s", idx, persist_exc)

                normalized_score = int(score)
                # Keep behavior: return flagged rows for transactions that the
                # model considers fraudulent (is_fraud True)
                if is_fraud:
                    flagged_rows.append(
                        {
                            "row_number": idx,
                            "amount": amount,
                            "merchant": merchant,
                            "location": location,
                            "time": time_str or None,
                            "risk_score": normalized_score,
                            "status": status,
                        }
                    )
            except Exception as row_exc:
                flagged_rows.append(
                    {
                        "row_number": idx,
                        "status": "invalid",
                        "error": str(row_exc),
                    }
                )

        try:
            increment_usage(db, user, processed)
        except Exception as usage_exc:
            logger.warning("Bulk usage increment failed for %s: %s", user_id, usage_exc)

        return {
            "processed_rows": processed,
            "total_rows": len(rows),
            "flagged_rows": flagged_rows,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unhandled error in /api/v1/analyze/bulk-csv: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        try:
            db.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Agent workflow endpoints — read Snowflake tables the CoCo CLI pipeline
# writes to (coco/sql/001_schema.sql) and relay alerts on its behalf.
# The pipeline itself runs entirely through `cortex`, not through this
# backend; these routes exist for the dashboard and for
# coco/skills/decide-and-act/scripts/send_alert.py.
# ---------------------------------------------------------------------------

async def _dispatch_agent_alert(payload: AgentAlertPayload):
    """Best-effort fan-out to Slack via an incoming webhook, if configured.
    Never raises — a failed notification must not fail the pipeline step
    that triggered it."""
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")
    if payload.action == "block":
        text = (
            f":rotating_light: *Auto-blocked* txn `{payload.txn_id}` "
            f"(user `{payload.user_id}`, ${payload.amount}) — run `{payload.run_id}`\n"
            f"{payload.rationale or ''}"
        )
    else:
        text = (
            f":mag: {payload.count} transaction(s) held for review "
            f"(${payload.dollars}) — run `{payload.run_id}`"
        )

    logger.info("agent_alert[%s]: %s", payload.action, text)
    if not webhook_url:
        return

    try:
        import httpx
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(webhook_url, json={"text": text})
    except Exception as exc:
        logger.warning("Failed to deliver agent alert to Slack: %s", exc)


@app.post("/api/v1/agent/alert")
async def agent_alert(payload: AgentAlertPayload):
    """Called by the CoCo decide-and-act skill for auto-block / hold-summary events."""
    await _dispatch_agent_alert(payload)
    return {"received": True, "action": payload.action, "run_id": payload.run_id}


@app.get("/api/v1/agent/runs")
async def agent_runs(limit: int = 20):
    """Recent CoCo pipeline runs, for the agent-workflow dashboard timeline."""
    try:
        rows = sf_query(
            """
            SELECT run_id, status, row_count, reject_count,
                   block_count, hold_count, clear_count,
                   started_at, finished_at
            FROM FRAUDGUARD.ANALYTICS.pipeline_runs
            ORDER BY started_at DESC
            LIMIT %s
            """,
            (min(max(limit, 1), 100),),
        )
        return rows
    except SnowflakeNotConfigured as exc:
        logger.warning("agent_runs: Snowflake not configured: %s", exc)
        return []
    except Exception as exc:
        logger.warning("agent_runs: Snowflake query failed: %s", exc)
        return []


@app.get("/api/v1/agent/risk-breakdown")
async def agent_risk_breakdown(limit: int = 20):
    """Block/hold/clear counts per run, for the dashboard breakdown chart."""
    try:
        rows = sf_query(
            """
            SELECT run_id, started_at, block_count, hold_count, clear_count
            FROM FRAUDGUARD.ANALYTICS.pipeline_runs
            WHERE status IN ('decided', 'reported')
            ORDER BY started_at DESC
            LIMIT %s
            """,
            (min(max(limit, 1), 100),),
        )
        return list(reversed(rows))
    except SnowflakeNotConfigured as exc:
        logger.warning("agent_risk_breakdown: Snowflake not configured: %s", exc)
        return []
    except Exception as exc:
        logger.warning("agent_risk_breakdown: Snowflake query failed: %s", exc)
        return []


@app.get("/api/v1/agent/roi-ledger")
async def agent_roi_ledger(limit: int = 20):
    """ROI ledger entries written by the report-impact skill."""
    try:
        rows = sf_query(
            """
            SELECT run_id, dollars_blocked, dollars_held,
                   analyst_minutes_saved, false_positive_rate, reported_at
            FROM FRAUDGUARD.ANALYTICS.roi_ledger
            ORDER BY reported_at ASC
            LIMIT %s
            """,
            (min(max(limit, 1), 100),),
        )
        return rows
    except SnowflakeNotConfigured as exc:
        logger.warning("agent_roi_ledger: Snowflake not configured: %s", exc)
        return []
    except Exception as exc:
        logger.warning("agent_roi_ledger: Snowflake query failed: %s", exc)
        return []
