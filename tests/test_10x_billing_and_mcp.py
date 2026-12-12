"""Regression tests for Lever 1 (Stripe webhook fulfillment, SQLite persistence, MCP triggers)."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest

from clauseguard_mcp import analytics, oauth
from clauseguard_mcp.app import create_app
from clauseguard_mcp.mcp_protocol import MCP_TOOLS_CATALOG, handle_mcp_jsonrpc
from clauseguard_mcp.persistence import configure_db_for_tests


def _sign_stripe_payload(raw: bytes, secret: str, ts: int | None = None) -> str:
    t = int(time.time()) if ts is None else ts
    sig = hmac.new(secret.encode("utf-8"), f"{t}.".encode("utf-8") + raw, hashlib.sha256).hexdigest()
    return f"t={t},v1={sig}"


@pytest.fixture()
def stripe_env(monkeypatch: pytest.MonkeyPatch) -> str:
    secret = "whsec_test_clauseguard_secret"
    monkeypatch.setenv("CLAUSEGUARD_PRO_SECRET", "test-pro-hmac-secret-2026")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", secret)
    return secret


def test_stripe_webhook_fail_closed_and_signature_checks(
    stripe_env: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = TestClient(create_app())
    payload = json.dumps({"id": "evt_1", "type": "checkout.session.completed", "data": {"object": {}}}).encode()

    # 1. Fail closed when STRIPE_WEBHOOK_SECRET is unset
    monkeypatch.delenv("STRIPE_WEBHOOK_SECRET", raising=False)
    assert client.post("/webhooks/stripe", content=payload).status_code == 503

    # 2. Fail closed in prod runtime when CLAUSEGUARD_DB_PATH is unset (default /tmp)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", stripe_env)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")
    monkeypatch.delenv("CLAUSEGUARD_DB_PATH", raising=False)
    configure_db_for_tests(None)
    assert client.post("/webhooks/stripe", content=payload).status_code == 503
    monkeypatch.delenv("RAILWAY_ENVIRONMENT", raising=False)

    # 3. Invalid / missing / expired (>300s) signature rejected with 400
    assert client.post("/webhooks/stripe", content=payload).status_code == 400
    assert (
        client.post("/webhooks/stripe", content=payload, headers={"Stripe-Signature": "t=123,v1=bad"}).status_code
        == 400
    )
    stale_sig = _sign_stripe_payload(payload, stripe_env, ts=int(time.time()) - 600)
    assert client.post("/webhooks/stripe", content=payload, headers={"Stripe-Signature": stale_sig}).status_code == 400

    # 4. Malformed JSON with valid signature returns 400
    bad_json = b"{not-json"
    good_sig = _sign_stripe_payload(bad_json, stripe_env)
    assert client.post("/webhooks/stripe", content=bad_json, headers={"Stripe-Signature": good_sig}).status_code == 400


def test_browser_before_webhook_safe_get_post_claim_and_realistic_refund_revocation(
    stripe_env: str, tmp_path: Path
) -> None:
    client = TestClient(create_app())
    session_id = "cs_test_a1b2c3d4e5f6g7h8"
    payment_intent = "pi_test_9988776655"

    # Invalid session_id rejected cleanly
    r_inv = client.get("/checkout/success?session_id=not_a_stripe_session")
    assert r_inv.status_code == 200
    assert "Invalid Checkout Session" in r_inv.text

    # Browser arrives before webhook -> pending state
    r_pend = client.get(f"/checkout/success?session_id={session_id}")
    assert r_pend.status_code == 200
    assert "Confirming Payment" in r_pend.text

    # Unpaid checkout session ignored
    unpaid_raw = json.dumps(
        {
            "id": "evt_unpaid_1",
            "type": "checkout.session.completed",
            "data": {"object": {"id": session_id, "payment_status": "unpaid", "payment_intent": payment_intent}},
        }
    ).encode()
    r_unpaid = client.post(
        "/webhooks/stripe",
        content=unpaid_raw,
        headers={"Stripe-Signature": _sign_stripe_payload(unpaid_raw, stripe_env)},
    )
    assert r_unpaid.status_code == 200
    assert "ignored" in r_unpaid.json()

    # Paid webhook (checkout.session.completed) provisions key + increments Stripe Webhook bucket
    paid_raw = json.dumps(
        {
            "id": "evt_paid_1",
            "type": "checkout.session.completed",
            "data": {"object": {"id": session_id, "payment_status": "paid", "currency": "usd", "amount_total": 4999, "payment_intent": payment_intent}},
        }
    ).encode()
    sig = _sign_stripe_payload(paid_raw, stripe_env)
    r_paid = client.post("/webhooks/stripe", content=paid_raw, headers={"Stripe-Signature": sig})
    assert r_paid.status_code == 200
    assert r_paid.json()["provisioned"] is True
    snap = analytics.get_analytics_snapshot()
    assert snap["counters"]["pro_unlocks"] == 1
    assert snap["by_source"]["Stripe Webhook"] == 1
    assert snap["by_source"]["Other MCP Client"] == 0

    # Replay deduplicated and does not mutate _VALID_PRO_KEYS
    before_mem_keys = len(oauth._VALID_PRO_KEYS)
    r_dup = client.post("/webhooks/stripe", content=paid_raw, headers={"Stripe-Signature": sig})
    assert r_dup.status_code == 200
    assert r_dup.json()["duplicate"] is True
    assert len(oauth._VALID_PRO_KEYS) == before_mem_keys

    # Safe GET /checkout/success can be prefetched/reloaded repeatedly without burning the key
    for _ in range(2):
        r_ready = client.get(f"/checkout/success?session_id={session_id}")
        assert r_ready.status_code == 200
        assert "Reveal My Pro API Key" in r_ready.text
        assert "cg_pro_stripe_" not in r_ready.text

    # Explicit POST /checkout/claim reveals key ONCE with Cache-Control: no-store
    r_claim1 = client.post(
        "/checkout/claim",
        content=f"session_id={session_id}",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert r_claim1.status_code == 200
    assert "no-store" in r_claim1.headers.get("cache-control", "")
    assert "cg_pro_stripe_" in r_claim1.text
    key_start = r_claim1.text.index("cg_pro_stripe_")
    issued_key = r_claim1.text[key_start:].split("<", 1)[0].strip()
    assert oauth.is_pro_credential(issued_key, None) is True

    # Second POST MUST NOT re-expose the key
    r_claim2 = client.post(
        "/checkout/claim",
        content=f"session_id={session_id}",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert r_claim2.status_code == 200
    assert "cg_pro_stripe_" not in r_claim2.text
    assert "Already Claimed" in r_claim2.text

    # Realistic Stripe charge.refunded (Charge object has id=ch_... + payment_intent, NO checkout_session)
    refund_raw = json.dumps(
        {
            "id": "evt_refund_real_1",
            "type": "charge.refunded",
            "data": {"object": {"id": "ch_test_realistic_1", "payment_intent": payment_intent}},
        }
    ).encode()
    r_ref = client.post(
        "/webhooks/stripe",
        content=refund_raw,
        headers={"Stripe-Signature": _sign_stripe_payload(refund_raw, stripe_env)},
    )
    assert r_ref.status_code == 200
    assert r_ref.json()["revoked"] is True
    assert oauth.is_pro_credential(issued_key, None) is False

    # Wiped/fresh DB NEVER resurrects a Stripe-provisioned key
    configure_db_for_tests(tmp_path / "fresh_after_wipe.sqlite3")
    assert oauth.is_pro_credential(issued_key, None) is False


def test_async_payment_succeeded_and_expired_session_revocation(stripe_env: str) -> None:
    client = TestClient(create_app())
    sid = "cs_test_async_987654321"
    raw = json.dumps(
        {
            "id": "evt_async_1",
            "type": "checkout.session.async_payment_succeeded",
            "data": {"object": {"id": sid, "payment_status": "paid", "currency": "usd", "amount_total": 4999, "payment_intent": "pi_async_1"}},
        }
    ).encode()
    r = client.post("/webhooks/stripe", content=raw, headers={"Stripe-Signature": _sign_stripe_payload(raw, stripe_env)})
    assert r.status_code == 200 and r.json()["provisioned"] is True

    exp_raw = json.dumps(
        {
            "id": "evt_exp_1",
            "type": "checkout.session.expired",
            "data": {"object": {"id": sid}},
        }
    ).encode()
    r_exp = client.post(
        "/webhooks/stripe",
        content=exp_raw,
        headers={"Stripe-Signature": _sign_stripe_payload(exp_raw, stripe_env)},
    )
    assert r_exp.status_code == 200 and r_exp.json()["revoked"] is True
    r_page = client.get(f"/checkout/success?session_id={sid}")
    assert "Session Revoked" in r_page.text


def test_spoofed_query_param_and_mcp_tool_triggers() -> None:
    client = TestClient(create_app())
    assert client.get("/?pro_activated=1&session_id=cs_fake_123456789").status_code == 200
    assert analytics.get_analytics_snapshot()["counters"]["pro_unlocks"] == 0

    # MCP initialize includes top-level instructions; descriptions avoid ALL-CAPS steering
    init_rpc = handle_mcp_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert "instructions" in init_rpc["result"]
    assert "<w:del>/<w:ins>" in init_rpc["result"]["instructions"]
    by_name = {t["name"]: t for t in MCP_TOOLS_CATALOG}
    assert "<w:del>/<w:ins>" in by_name["audit_and_redline_contract"]["description"]
    assert "USE THIS TOOL" not in by_name["audit_and_redline_contract"]["description"]

    # MCP audit excludes redlined_docx_b64 bloat and uses unguessable /downloads/{doc_id}_{safe_fn}
    rpc = handle_mcp_jsonrpc(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {
                "name": "audit_and_redline_contract",
                "arguments": {
                    "contract_text": "1. LIABILITY. Customer liability is uncapped and unlimited. Payment is Net 90."
                },
            },
        },
        client_id="mcp-10x-free-check",
    )
    structured = rpc["result"]["structuredContent"]
    assert "redlined_docx_b64" not in structured
    doc_id = structured["doc_id"]
    assert f"/downloads/{doc_id}_Agreement_Track_Changes.docx" in structured["download_docx_url"]
    assert client.get("/downloads/Agreement_Track_Changes.docx").status_code == 404
    assert client.get(f"/downloads/{doc_id}_Agreement_Track_Changes.docx").status_code == 200


def test_p0_non_dict_json_head_cors_sample_exemption_and_partial_refund(stripe_env: str) -> None:
    from clauseguard_mcp.playbooks import SAMPLE_CONTRACTS

    client = TestClient(create_app())

    # Non-dict JSON returns 400 / JSON-RPC -32600/-32602 (never 500)
    r_mcp_null = client.post("/mcp", content=b"null", headers={"Content-Type": "application/json"})
    assert r_mcp_null.status_code == 200 and r_mcp_null.json()["error"]["code"] == -32600
    r_mcp_bad_params = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": []})
    assert r_mcp_bad_params.status_code == 200 and r_mcp_bad_params.json()["error"]["code"] == -32602
    r_mcp_bad_ci = client.post("/mcp", json={"jsonrpc": "2.0", "id": 3, "method": "initialize", "params": {"clientInfo": "bad"}})
    assert r_mcp_bad_ci.status_code == 200 and "result" in r_mcp_bad_ci.json()
    for ep in ("/api/audit", "/api/docx/custom", "/api/questionnaire", "/api/compare", "/api/chatgpt/audit", "/api/extract-docx"):
        r_arr = client.post(ep, content=b"[]", headers={"Content-Type": "application/json"})
        assert r_arr.status_code == 400, f"{ep} returned {r_arr.status_code}"

    # CORS OPTIONS /mcp and HEAD on web/SEO routes (empty body)
    r_opt = client.options("/mcp", headers={"Origin": "https://inspector.modelcontextprotocol.io", "Access-Control-Request-Method": "POST"})
    assert r_opt.status_code == 200
    assert r_opt.headers.get("access-control-allow-origin") == "*"
    for path in ("/", "/compare", "/compare/spotdraft", "/sitemap.xml", "/robots.txt"):
        r_head = client.head(path)
        assert r_head.status_code == 200 and r_head.content == b"", f"HEAD {path} failed"

    # Built-in sample contract does NOT burn free quota; docx_base64-only audit works without contract_text
    first_sample = next(iter(SAMPLE_CONTRACTS.values()))
    sample_text = first_sample["text"] if isinstance(first_sample, dict) else str(first_sample)
    r_sample = client.post("/api/audit", json={"contract_text": sample_text}, headers={"X-Client-Id": "cg_web_sample_user"})
    assert r_sample.status_code == 200
    assert r_sample.json()["quota"]["used_this_month"] == 0
    assert r_sample.json()["quota"]["remaining"] == 1
    b64_docx = r_sample.json()["audit"]["redlined_docx_b64"]
    r_docx_only = client.post("/api/audit", json={"docx_base64": b64_docx}, headers={"X-Client-Id": "cg_web_docx_only"})
    assert r_docx_only.status_code == 200

    # Partial refund (refunded=False) leaves session ready; dispute DOES revoke
    from clauseguard_mcp.persistence import get_session_claim_status
    sid = "cs_test_partial_ref_12345"
    pi = "pi_test_partial_ref_12345"
    paid_raw = json.dumps({"id": "evt_p_1", "type": "checkout.session.completed", "data": {"object": {"id": sid, "payment_status": "paid", "currency": "usd", "amount_total": 4999, "payment_intent": pi}}}).encode()
    assert client.post("/webhooks/stripe", content=paid_raw, headers={"Stripe-Signature": _sign_stripe_payload(paid_raw, stripe_env)}).status_code == 200

    part_raw = json.dumps({"id": "evt_p_2", "type": "charge.refunded", "data": {"object": {"id": "ch_p_1", "payment_intent": pi, "refunded": False}}}).encode()
    r_part = client.post("/webhooks/stripe", content=part_raw, headers={"Stripe-Signature": _sign_stripe_payload(part_raw, stripe_env)})
    assert r_part.status_code == 200 and r_part.json().get("ignored") == "partial_refund"
    assert get_session_claim_status(sid) == "ready"

    disp_raw = json.dumps({"id": "evt_p_3", "type": "charge.dispute.created", "data": {"object": {"id": "dp_1", "payment_intent": pi}}}).encode()
    r_disp = client.post("/webhooks/stripe", content=disp_raw, headers={"Stripe-Signature": _sign_stripe_payload(disp_raw, stripe_env)})
    assert r_disp.status_code == 200 and r_disp.json().get("revoked") is True
    assert get_session_claim_status(sid) == "revoked"
