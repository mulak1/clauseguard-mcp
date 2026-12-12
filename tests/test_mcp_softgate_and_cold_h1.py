"""Tests for cold-traffic H1, forgiving MCP aliases, and inline free-tier MCP Pro soft-gate."""

from __future__ import annotations

from pathlib import Path
import re
import time

from fastapi.testclient import TestClient
import pytest

from clauseguard_mcp import oauth
from clauseguard_mcp.app import create_app
from clauseguard_mcp.oauth import PRO_PRICE_LABEL, STRIPE_UPGRADE_URL
from clauseguard_mcp.studio_client_js import STUDIO_CLIENT_JS
from clauseguard_mcp.studio_pages import render_terms_html
from clauseguard_mcp.studio_ui import render_studio_html

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_p0_forgiving_cold_call_coercion_and_downloads_link() -> None:
    client = TestClient(create_app())
    cold_q1 = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 901,
            "method": "tools/call",
            "params": {
                "name": "autofill_security_questionnaire",
                "arguments": {
                    "items": [
                        {
                            "question_id": "Q1",
                            "question_text": "Do you encrypt data at rest?",
                        }
                    ],
                    "vendor_profile": {"company": "Acme Cloud"},
                },
            },
        },
    )
    assert cold_q1.status_code == 200
    q1_data = cold_q1.json()
    assert "error" not in q1_data
    assert q1_data["result"]["structuredContent"]["total_items"] == 1
    assert q1_data["result"]["structuredContent"]["answers"][0]["id"] == "Q1"

    cold_q2 = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 902,
            "method": "tools/call",
            "params": {
                "name": "autofill_security_questionnaire",
                "arguments": {"items": ["Do you encrypt data at rest?"]},
            },
        },
    )
    assert cold_q2.status_code == 200
    q2_data = cold_q2.json()
    assert "error" not in q2_data
    assert q2_data["result"]["structuredContent"]["total_items"] == 1
    assert "AES-256" in q2_data["result"]["structuredContent"]["answers"][0]["answer"]

    cold_audit = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 903,
            "method": "tools/call",
            "params": {
                "name": "audit_and_redline_contract",
                "arguments": {
                    "filename": "Cold_Reviewer_MSA.docx",
                    "text": "1. Customer liability shall be uncapped and unlimited for all claims.",
                },
            },
        },
    )
    assert cold_audit.status_code == 200
    audit_res = cold_audit.json()["result"]
    dl_url = audit_res["structuredContent"]["download_docx_url"]
    assert dl_url.startswith("https://clauseguard-mcp-production.up.railway.app/downloads/")
    assert dl_url in audit_res["content"][0]["text"]

    dl_path = "/downloads/" + dl_url.split("/downloads/", 1)[1]
    dl_resp = client.get(dl_path)
    assert dl_resp.status_code == 200
    assert dl_resp.content[:2] == b"PK"
    assert client.get("/downloads/nonexistent_file.docx").status_code == 404

    cold_diff = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 904,
            "method": "tools/call",
            "params": {
                "name": "compare_contract_versions",
                "arguments": {
                    "draft_a": "1. Liability is capped at 12 months of fees.",
                    "draft_b": "1. Customer liability shall be uncapped and unlimited.",
                },
            },
        },
    )
    assert cold_diff.status_code == 200
    assert "error" not in cold_diff.json()


def test_zero_innerhtml_and_pricing_consistency() -> None:
    """Guard against DOM XSS (innerHTML) and $49/$49.99 pricing drift across all surfaces."""
    assert "innerHTML" not in STUDIO_CLIENT_JS
    assert PRO_PRICE_LABEL == "$49.99"
    claude_manifest = (ROOT_DIR / "claude-connector-manifest.json").read_text(encoding="utf-8")
    for surface in (STUDIO_CLIENT_JS, render_terms_html(), render_studio_html(), claude_manifest):
        assert "$49.99" in surface
        assert re.search(r"\$49(?!\.99)\b", surface) is None


def test_oauth_fail_closed_and_entitlement_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify OAuth tokens do not grant free Pro tier and prod fails closed without signing secret."""
    code_verifier = "test_pkce_verifier_string_1234567890"
    challenge = oauth.compute_s256_challenge(code_verifier)
    grant = oauth.issue_authorization_code(
        client_id="client-a",
        redirect_uri="https://example.com/cb",
        code_challenge=challenge,
        code_challenge_method="S256",
    )
    tok = oauth.exchange_code_for_token(
        code=grant["code"],
        code_verifier=code_verifier,
        client_id="client-a",
        redirect_uri="https://example.com/cb",
    )
    assert oauth.is_pro_credential(None, tok["access_token"]) is False

    oauth._ACCESS_TOKENS[tok["access_token"]]["tier"] = "pro"
    oauth._ACCESS_TOKENS[tok["access_token"]]["expires_at"] = time.time() - 5
    assert oauth.is_pro_credential(None, tok["access_token"]) is False
    assert tok["access_token"] not in oauth._ACCESS_TOKENS

    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")
    monkeypatch.delenv("CLAUSEGUARD_PRO_SECRET", raising=False)
    assert oauth._get_pro_key_secret() is None
    assert oauth._verify_signed_pro_key("cg_pro_any_1234567890abcdef_0123456789abcdef") is False
    with pytest.raises(RuntimeError):
        oauth.issue_pro_api_key("prod-test")


def test_free_mcp_tools_append_inline_pro_upgrade_without_nagging_pro_callers() -> None:
    """Free MCP tool responses include non-breaking $49.99/mo Pro upgrade block; Pro responses omit it."""
    client = TestClient(create_app())
    pro_key = oauth.issue_pro_api_key("mcp-test")

    calls = [
        (
            "audit_and_redline_contract",
            {"contract_text": "1. Customer liability shall be uncapped and unlimited."},
        ),
        (
            "autofill_security_questionnaire",
            {"items": [{"id": "Q1", "question": "Do you maintain SOC 2 Type II?"}]},
        ),
        (
            "compare_contract_versions",
            {
                "version_a_text": "1. Liability capped at 12 months fees.",
                "version_b_text": "1. Liability shall be uncapped and unlimited.",
            },
        ),
    ]

    for idx, (tool_name, args) in enumerate(calls, start=1):
        free_resp = client.post(
            "/mcp",
            headers={"X-Client-Id": f"free-mcp-softgate-{idx}"},
            json={
                "jsonrpc": "2.0",
                "id": idx,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": args},
            },
        ).json()["result"]
        assert free_resp["isError"] is False
        assert "$49.99/mo" in free_resp["content"][0]["text"]
        assert STRIPE_UPGRADE_URL in free_resp["content"][0]["text"]
        upgrade = free_resp["structuredContent"]["pro_upgrade"]
        assert upgrade["price_monthly_usd"] == 49.99
        assert upgrade["checkout_url"].startswith(f"{STRIPE_UPGRADE_URL}?client_reference_id=mcp_")

        pro_resp = client.post(
            "/mcp",
            headers={"X-Client-Id": f"pro-mcp-softgate-{idx}", "X-ClauseGuard-Key": pro_key},
            json={
                "jsonrpc": "2.0",
                "id": idx + 100,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": args},
            },
        ).json()["result"]
        assert pro_resp["isError"] is False
        assert "pro_upgrade" not in pro_resp["structuredContent"]
        assert STRIPE_UPGRADE_URL not in pro_resp["content"][0]["text"]


def test_stripe_webhook_rejects_underpaid_and_non_usd_sessions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Shared-account sibling webhooks (< $49.99 or non-USD) must never provision ClauseGuard Pro keys."""
    import hashlib
    import hmac
    import json
    from clauseguard_mcp.persistence import get_session_claim_status

    secret = "whsec_r1_amount_currency_guard"
    monkeypatch.setenv("CLAUSEGUARD_PRO_SECRET", "test-pro-hmac-secret-r1")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", secret)
    client = TestClient(create_app())
    ts = int(time.time())

    bad_sessions = [
        ("cs_test_underpaid_100_abc123", {"id": "cs_test_underpaid_100_abc123", "payment_status": "paid", "currency": "usd", "amount_total": 100}),
        ("cs_test_non_usd_eur_abc1234", {"id": "cs_test_non_usd_eur_abc1234", "payment_status": "paid", "currency": "eur", "amount_total": 4999}),
        ("cs_test_missing_amt_abc1234", {"id": "cs_test_missing_amt_abc1234", "payment_status": "paid", "currency": "usd"}),
    ]
    for idx, (sid, obj) in enumerate(bad_sessions, start=1):
        raw = json.dumps({"id": f"evt_bad_{idx}", "type": "checkout.session.completed", "data": {"object": obj}}).encode()
        sig = hmac.new(secret.encode("utf-8"), f"{ts}.".encode("utf-8") + raw, hashlib.sha256).hexdigest()
        resp = client.post("/webhooks/stripe", content=raw, headers={"Stripe-Signature": f"t={ts},v1={sig}"})
        assert resp.status_code == 200
        assert resp.json().get("provisioned") is not True
        assert get_session_claim_status(sid) != "ready"

