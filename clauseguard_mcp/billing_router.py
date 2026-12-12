"""Fail-closed Stripe webhook fulfillment & safe-GET / POST single-use Pro key delivery."""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import os
import re
import time
from typing import Any
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from clauseguard_mcp.analytics import record_event
from clauseguard_mcp.oauth import PRO_PRICE_LABEL, _is_prod_runtime, issue_pro_api_key
from clauseguard_mcp.persistence import (
    claim_session_key_once,
    get_session_claim_status,
    has_explicit_persistent_db_path,
    record_paid_stripe_session,
    revoke_stripe_session,
)

billing_router = APIRouter()

_WEBHOOK_TOLERANCE_SECONDS = 300
_STRIPE_SESSION_RE = re.compile(r"^cs_(?:live|test)_[a-zA-Z0-9_]{8,128}$")


def verify_stripe_signature(
    raw_body: bytes,
    sig_header: str,
    webhook_secret: str,
    *,
    now: float | None = None,
) -> tuple[bool, str]:
    """Verify Stripe-Signature HMAC-SHA256 header with <= 300s replay drift tolerance."""
    if not webhook_secret:
        return False, "webhook_secret_missing"
    if not sig_header:
        return False, "signature_header_missing"

    timestamp_str = ""
    v1_sigs: list[str] = []
    for part in sig_header.split(","):
        if "=" not in part:
            continue
        k, v = part.strip().split("=", 1)
        if k == "t":
            timestamp_str = v.strip()
        elif k == "v1":
            v1_sigs.append(v.strip())

    if not timestamp_str.isdigit() or not v1_sigs:
        return False, "malformed_signature_header"

    ts = int(timestamp_str)
    current = time.time() if now is None else now
    if abs(current - ts) > _WEBHOOK_TOLERANCE_SECONDS:
        return False, "timestamp_out_of_tolerance"

    signed_payload = f"{timestamp_str}.".encode("utf-8") + raw_body
    expected = hmac.new(
        webhook_secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    for candidate in v1_sigs:
        if hmac.compare_digest(candidate, expected):
            return True, "ok"
    return False, "signature_mismatch"


@billing_router.post("/webhooks/stripe")
async def stripe_webhook_endpoint(request: Request) -> JSONResponse:
    """Fail-closed Stripe webhook handler for instant Pro API key provisioning & refund revocation."""
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
    if not webhook_secret:
        return JSONResponse(
            status_code=503,
            content={"error": "Stripe webhook verification is not configured on this server."},
        )
    if _is_prod_runtime() and not has_explicit_persistent_db_path():
        return JSONResponse(
            status_code=503,
            content={"error": "Persistent CLAUSEGUARD_DB_PATH is required for Stripe fulfillment in production."},
        )

    raw_body = await request.body()
    sig_header = request.headers.get("stripe-signature", "")
    ok, reason = verify_stripe_signature(raw_body, sig_header, webhook_secret)
    if not ok:
        return JSONResponse(status_code=400, content={"error": f"Invalid Stripe signature ({reason})."})

    try:
        event: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Malformed JSON payload."})

    if not isinstance(event, dict):
        return JSONResponse(status_code=400, content={"error": "Expected JSON object."})

    event_id = str(event.get("id", "")).strip()
    event_type = str(event.get("type", "")).strip()
    raw_data = event.get("data")
    data_obj = raw_data.get("object") if isinstance(raw_data, dict) else None
    if not event_id or not isinstance(data_obj, dict):
        return JSONResponse(status_code=400, content={"error": "Missing Stripe event id or data.object."})

    if event_type in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        payment_status = str(data_obj.get("payment_status", "")).lower()
        session_id = str(data_obj.get("id", "")).strip()
        payment_intent = str(data_obj.get("payment_intent") or "").strip()
        currency = str(data_obj.get("currency") or "").strip().lower()
        raw_amount = data_obj.get("amount_total")
        try:
            amount_total = -1 if isinstance(raw_amount, bool) or raw_amount is None else int(raw_amount)
        except (TypeError, ValueError):
            amount_total = -1
        if payment_status != "paid" or not session_id or currency != "usd" or amount_total < 4999:
            return JSONResponse(
                status_code=200,
                content={"received": True, "ignored": "unpaid_or_underpaid_or_non_usd"},
            )
        try:
            api_key = issue_pro_api_key("stripe", register_in_memory=False)
        except RuntimeError as exc:
            return JSONResponse(status_code=503, content={"error": str(exc)})

        newly_recorded = record_paid_stripe_session(
            session_id=session_id,
            event_id=event_id,
            api_key=api_key,
            payment_intent=payment_intent,
        )
        if not newly_recorded:
            return JSONResponse(status_code=200, content={"received": True, "duplicate": True})

        record_event(
            event_type="pro_unlock",
            source="Stripe Webhook",
            detail=event_type,
        )
        return JSONResponse(status_code=200, content={"received": True, "provisioned": True})

    if event_type in ("charge.refunded", "charge.dispute.created", "checkout.session.expired"):
        if event_type == "charge.refunded" and data_obj.get("refunded") is False:
            return JSONResponse(status_code=200, content={"received": True, "ignored": "partial_refund"})
        session_id = str(
            data_obj.get("checkout_session")
            or (data_obj.get("metadata") or {}).get("checkout_session_id")
            or (data_obj.get("id") if event_type == "checkout.session.expired" else "")
            or ""
        ).strip()
        payment_intent = str(data_obj.get("payment_intent") or "").strip()
        revoked = revoke_stripe_session(session_id=session_id, payment_intent=payment_intent)
        return JSONResponse(status_code=200, content={"received": True, "revoked": revoked})

    return JSONResponse(status_code=200, content={"received": True, "ignored": event_type})


def _render_checkout_page(title: str, body_html: str, *, extra_actions_html: str = "") -> HTMLResponse:
    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="color-scheme" content="light" />
  <title>{html.escape(title)} — ClauseGuard Pro</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #f9f9f9; color: #1f201d; margin: 0; padding: 2rem 1rem; }}
    .card {{ max-width: 640px; margin: 2rem auto; background: #ffffff; border: 1px solid #e2e4df; border-radius: 18px; padding: 2rem; box-shadow: 0 2px 12px rgba(0,0,0,0.04); }}
    h1 {{ margin-top: 0; font-size: 1.55rem; color: #1f201d; }}
    .key-box {{ background: #f1f5f4; border: 1px solid #b8d8d4; border-radius: 10px; padding: 1rem; font-family: ui-monospace, SFMono-Regular, monospace; word-break: break-all; font-size: 0.95rem; margin: 1rem 0; color: #0f4f49; }}
    .btn-row {{ display: flex; flex-wrap: wrap; gap: 0.75rem; margin-top: 1.25rem; align-items: center; }}
    .btn {{ display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: 0.65rem 1.2rem; border-radius: 10px; background: #1b6e66; color: #ffffff; text-decoration: none; font-weight: 600; font-size: 0.95rem; border: 1px solid transparent; cursor: pointer; font-family: inherit; }}
    .btn.secondary {{ background: #ffffff; color: #1f201d; border-color: #cbd0c8; }}
    .btn:focus-visible {{ outline: 2px solid #1b6e66; outline-offset: 3px; }}
    form {{ margin: 0; }}
    p {{ color: #4b4d47; line-height: 1.6; }}
  </style>
</head>
<body>
  <main class="card">
    <h1>{html.escape(title)}</h1>
    {body_html}
    <div class="btn-row">
      {extra_actions_html}
      <a class="btn secondary" href="/">Open ClauseGuard Web Desk →</a>
    </div>
  </main>
</body>
</html>"""
    return HTMLResponse(
        content=page,
        headers={"Cache-Control": "no-store, max-age=0", "Pragma": "no-cache"},
    )


@billing_router.get("/checkout/success", response_class=HTMLResponse)
def checkout_success_page(session_id: str = "") -> HTMLResponse:
    """Safe read-only status page for Stripe Checkout redirect (never burns keys on GET/prefetch)."""
    sid = session_id.strip()
    if not _STRIPE_SESSION_RE.fullmatch(sid):
        return _render_checkout_page(
            "Invalid Checkout Session",
            "<p>A valid Stripe Checkout session ID is required to claim your ClauseGuard Pro API key.</p>",
        )

    state = get_session_claim_status(sid)
    safe_sid = html.escape(sid, quote=True)
    if state == "ready":
        return _render_checkout_page(
            f"ClauseGuard Pro ({PRO_PRICE_LABEL}) Ready",
            (
                "<p>Your payment is confirmed. Click below to reveal your ClauseGuard Professional API key "
                "(displayed <strong>once</strong> for security).</p>"
            ),
            extra_actions_html=(
                f"<form method='post' action='/checkout/claim'>"
                f"<input type='hidden' name='session_id' value='{safe_sid}' />"
                f"<button type='submit' class='btn'>Reveal My Pro API Key</button>"
                f"</form>"
            ),
        )
    if state == "already_claimed":
        return _render_checkout_page(
            "API Key Already Claimed",
            "<p>This checkout session's Pro API key has already been revealed once. If you misplaced it, email "
            "<strong>mulak1@gmail.com</strong> with your Stripe receipt for a replacement key.</p>",
        )
    if state == "revoked":
        return _render_checkout_page(
            "Session Revoked",
            "<p>This checkout session is no longer active (refunded or expired).</p>",
        )
    return _render_checkout_page(
        "Confirming Payment",
        (
            "<p>We are waiting for Stripe's signed payment confirmation webhook. Click below in a few seconds "
            "to check activation status.</p>"
        ),
        extra_actions_html=f"<a class='btn' href='/checkout/success?session_id={safe_sid}'>Check Activation Status</a>",
    )


@billing_router.post("/checkout/claim", response_class=HTMLResponse)
async def checkout_claim_endpoint(request: Request) -> HTMLResponse:
    """Explicit POST endpoint to reveal and burn the single-use Pro API key."""
    raw = (await request.body()).decode("utf-8", errors="replace")
    parsed = parse_qs(raw, keep_blank_values=False)
    sid = (parsed.get("session_id", [""])[0] or "").strip()
    if not _STRIPE_SESSION_RE.fullmatch(sid):
        return _render_checkout_page(
            "Invalid Checkout Session",
            "<p>A valid Stripe Checkout session ID is required to claim your ClauseGuard Pro API key.</p>",
        )

    result = claim_session_key_once(sid)
    state = result.get("state")
    if state == "claimed":
        safe_key = html.escape(str(result["api_key"]))
        return _render_checkout_page(
            f"ClauseGuard Pro ({PRO_PRICE_LABEL}) Activated",
            (
                "<p>Save your ClauseGuard Professional API key below. For security, this key is displayed "
                "<strong>once</strong> and cleared from temporary claim storage.</p>"
                f"<div class='key-box'>{safe_key}</div>"
                "<p>Paste this key into the ClauseGuard Web Desk membership drawer, or pass it as "
                "<code>api_key</code> when calling ClauseGuard tools inside ChatGPT or Claude for unlimited "
                "playbook redlines, Word (.docx) Track Changes exports, draft diffs, and security questionnaires.</p>"
            ),
        )
    if state == "already_claimed":
        return _render_checkout_page(
            "API Key Already Claimed",
            "<p>This checkout session's Pro API key has already been revealed once. If you misplaced it, email "
            "<strong>mulak1@gmail.com</strong> with your Stripe receipt for a replacement key.</p>",
        )
    if state == "revoked":
        return _render_checkout_page(
            "Session Revoked",
            "<p>This checkout session is no longer active (refunded or expired).</p>",
        )
    safe_sid = html.escape(sid, quote=True)
    return _render_checkout_page(
        "Confirming Payment",
        "<p>Payment confirmation is still pending. Please check activation status again in a moment.</p>",
        extra_actions_html=f"<a class='btn' href='/checkout/success?session_id={safe_sid}'>Check Activation Status</a>",
    )
