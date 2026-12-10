"""OAuth 2.1 with S256 PKCE authentication & Free/Pro tier quota enforcement."""

from __future__ import annotations

import base64
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import os
import secrets
import time
from typing import Any

from clauseguard_mcp.persistence import get_persisted_key_status

MAX_STORE_SIZE = 4096


def _bounded_set(store: "OrderedDict[str, Any]", key: str, value: Any) -> None:
    if key in store:
        store.move_to_end(key)
    store[key] = value
    while len(store) > MAX_STORE_SIZE:
        store.popitem(last=False)


def _is_prod_runtime() -> bool:
    return bool(
        os.environ.get("RAILWAY_ENVIRONMENT", "").strip()
        or os.environ.get("RAILWAY_PROJECT_ID", "").strip()
        or os.environ.get("PUBLIC_BASE_URL", "").strip()
    )


@dataclass(frozen=True)
class AuthorizationGrant:
    code: str
    client_id: str
    redirect_uri: str
    code_challenge: str
    code_challenge_method: str
    scope: str
    created_at: float


@dataclass(frozen=True)
class QuotaStatus:
    client_id: str
    tier: str
    used_this_month: int
    monthly_limit: int | None
    remaining: int | None
    allowed: bool


# Bounded registries keyed by code / token / client_id
_AUTH_CODES: "OrderedDict[str, AuthorizationGrant]" = OrderedDict()
_ACCESS_TOKENS: "OrderedDict[str, dict[str, Any]]" = OrderedDict()
_FREE_USAGE_COUNTS: "OrderedDict[str, int]" = OrderedDict()
_EPHEMERAL_DEV_SECRET: bytes = secrets.token_bytes(32)
_AUTH_CODE_TTL_SECONDS = 300
_ACCESS_TOKEN_TTL_SECONDS = 3600


def _get_pro_key_secret() -> bytes | None:
    """Return signing secret; fail closed (None) in production if CLAUSEGUARD_PRO_SECRET is unset."""
    env_secret = os.environ.get("CLAUSEGUARD_PRO_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    if _is_prod_runtime():
        return None
    return _EPHEMERAL_DEV_SECRET


_TEST_FIXTURE_PRO_KEYS: frozenset[str] = frozenset({
    "cg_pro_enterprise_2026",
    "cg_pro_live_key",
    "cg_pro_directory_reviewer_2026",
})
_VALID_PRO_KEYS: set[str] = {
    k.strip()
    for k in os.environ.get("CLAUSEGUARD_PRO_KEYS", "").split(",")
    if k.strip()
}

FREE_MONTHLY_LIMIT = 1
FREE_MCP_SHARED_IP_MONTHLY_LIMIT = 25
PRO_PRICE_LABEL = "$49.99"
STRIPE_UPGRADE_URL = "https://buy.stripe.com/3cI7sL5hz4JVccl4k2fAc00"


def issue_pro_api_key(label: str = "pro", *, register_in_memory: bool = True) -> str:
    """Mint an HMAC-SHA256 signed ClauseGuard Pro API key."""
    secret = _get_pro_key_secret()
    if secret is None:
        raise RuntimeError("CLAUSEGUARD_PRO_SECRET must be set in production to issue Pro API keys.")
    nonce = secrets.token_hex(8)
    mac = hmac.new(secret, f"cg_pro:{label}:{nonce}".encode("ascii"), hashlib.sha256).hexdigest()[:16]
    key = f"cg_pro_{label}_{nonce}_{mac}"
    if register_in_memory:
        _VALID_PRO_KEYS.add(key)
    return key


def _verify_signed_pro_key(key: str) -> bool:
    """Verify whether a cg_pro_<label>_<nonce>_<mac> key carries a valid HMAC-SHA256 signature."""
    secret = _get_pro_key_secret()
    if secret is None:
        return False
    parts = key.split("_")
    if len(parts) != 5 or parts[0] != "cg" or parts[1] != "pro":
        return False
    _, _, label, nonce, provided_mac = parts
    expected_mac = hmac.new(secret, f"cg_pro:{label}:{nonce}".encode("ascii"), hashlib.sha256).hexdigest()[:16]
    return hmac.compare_digest(provided_mac, expected_mac)


def get_oauth_metadata(base_url: str = "http://localhost:8792") -> dict[str, Any]:
    """Return RFC 8414 / OAuth 2.1 Authorization Server Metadata with S256 PKCE required."""
    clean_base = base_url.rstrip("/")
    return {
        "issuer": clean_base,
        "authorization_endpoint": f"{clean_base}/oauth/authorize",
        "token_endpoint": f"{clean_base}/oauth/token",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none", "client_secret_post"],
        "scopes_supported": ["mcp:tools", "contracts:audit", "questionnaires:autofill"],
        "service_documentation": f"{clean_base}/",
    }


def issue_authorization_code(
    *,
    client_id: str,
    redirect_uri: str,
    code_challenge: str,
    code_challenge_method: str = "S256",
    scope: str = "mcp:tools",
    state: str | None = None,
) -> dict[str, Any]:
    """Validate OAuth 2.1 S256 PKCE parameters and issue a short-lived authorization code."""
    if code_challenge_method != "S256":
        raise ValueError("OAuth 2.1 requires code_challenge_method='S256'.")
    if not code_challenge or len(code_challenge.strip()) < 16:
        raise ValueError("Invalid S256 code_challenge: minimum length is 16 characters.")
    if not client_id.strip() or not redirect_uri.strip():
        raise ValueError("Both client_id and redirect_uri are required.")

    code = f"cg_code_{secrets.token_urlsafe(24)}"
    _bounded_set(
        _AUTH_CODES,
        code,
        AuthorizationGrant(
            code=code,
            client_id=client_id.strip(),
            redirect_uri=redirect_uri.strip(),
            code_challenge=code_challenge.strip(),
            code_challenge_method="S256",
            scope=scope,
            created_at=time.time(),
        ),
    )
    resp: dict[str, Any] = {
        "code": code,
        "client_id": client_id.strip(),
        "redirect_uri": redirect_uri.strip(),
        "code_challenge_method": "S256",
    }
    if state is not None:
        resp["state"] = state
    return resp


def exchange_code_for_token(
    *,
    code: str,
    code_verifier: str,
    client_id: str,
    redirect_uri: str,
) -> dict[str, Any]:
    """Verify S256 PKCE code_verifier against stored code_challenge and issue Bearer token."""
    grant = _AUTH_CODES.pop(code, None)
    if grant is None or (time.time() - grant.created_at) > _AUTH_CODE_TTL_SECONDS:
        raise ValueError("Invalid or expired authorization_code.")
    if grant.client_id != client_id.strip() or grant.redirect_uri != redirect_uri.strip():
        raise ValueError("client_id or redirect_uri mismatch for authorization_code.")
    if not code_verifier or len(code_verifier) < 16:
        raise ValueError("Invalid PKCE code_verifier.")

    computed_challenge = compute_s256_challenge(code_verifier)
    if not secrets.compare_digest(computed_challenge, grant.code_challenge):
        raise ValueError("PKCE S256 verification failed: code_verifier does not match code_challenge.")

    access_token = f"cg_oauth_{secrets.token_urlsafe(28)}"
    expires_at = time.time() + _ACCESS_TOKEN_TTL_SECONDS
    token_record = {
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": _ACCESS_TOKEN_TTL_SECONDS,
        "expires_at": expires_at,
        "scope": grant.scope,
        "client_id": grant.client_id,
        "tier": "free",
    }
    _bounded_set(_ACCESS_TOKENS, access_token, token_record)
    return {k: v for k, v in token_record.items() if k != "expires_at"}


def compute_s256_challenge(code_verifier: str) -> str:
    """Compute BASE64URL-ENCODE(SHA256(ASCII(code_verifier))) without '=' padding."""
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def is_pro_credential(api_key: str | None, bearer_token: str | None) -> bool:
    """Check whether the caller provided a verified Pro tier API key or entitled OAuth token."""
    is_prod = _is_prod_runtime()
    now = time.time()
    for candidate in (api_key, bearer_token):
        if not candidate:
            continue
        cleaned = candidate.replace("Bearer ", "").strip()
        persisted_status = get_persisted_key_status(cleaned)
        if persisted_status == "revoked":
            continue
        if persisted_status == "active":
            return True
        # Stripe-provisioned keys must be active in persistent pro_keys (never resurrect after DB wipe)
        if cleaned.startswith("cg_pro_stripe_"):
            continue
        tok = _ACCESS_TOKENS.get(cleaned)
        if tok is not None:
            if tok.get("expires_at", 0) <= now:
                _ACCESS_TOKENS.pop(cleaned, None)
            elif tok.get("tier") == "pro":
                return True
        if (
            cleaned in _VALID_PRO_KEYS
            or _verify_signed_pro_key(cleaned)
            or (not is_prod and cleaned in _TEST_FIXTURE_PRO_KEYS)
        ):
            return True
    return False


def check_and_consume_quota(
    client_id: str,
    api_key: str | None = None,
    bearer_token: str | None = None,
    consume: bool = True,
) -> QuotaStatus:
    """Evaluate Free tier (UTC monthly bucketed) vs Pro tier ($49.99/mo unlimited) quota."""
    safe_client = (client_id or "anonymous").strip()[:80]
    month_key = f"{datetime.now(timezone.utc).strftime('%Y-%m')}:{safe_client}"
    if is_pro_credential(api_key, bearer_token):
        used = _FREE_USAGE_COUNTS.get(month_key, 0)
        return QuotaStatus(
            client_id=safe_client,
            tier="pro",
            used_this_month=used,
            monthly_limit=None,
            remaining=None,
            allowed=True,
        )

    is_shared_mcp_proxy = _is_prod_runtime() and (
        safe_client.startswith("mcp-") or safe_client.startswith("chatgpt-")
    )
    limit = FREE_MCP_SHARED_IP_MONTHLY_LIMIT if is_shared_mcp_proxy else FREE_MONTHLY_LIMIT

    current_used = _FREE_USAGE_COUNTS.get(month_key, 0)
    if current_used >= limit:
        return QuotaStatus(
            client_id=safe_client,
            tier="free",
            used_this_month=current_used,
            monthly_limit=limit,
            remaining=0,
            allowed=False,
        )

    new_used = current_used + (1 if consume else 0)
    if consume:
        _bounded_set(_FREE_USAGE_COUNTS, month_key, new_used)
    return QuotaStatus(
        client_id=safe_client,
        tier="free",
        used_this_month=new_used,
        monthly_limit=limit,
        remaining=max(0, limit - new_used),
        allowed=True,
    )
