"""FastAPI Application & Entrypoint for ClauseGuard MCP on Port 8792."""

from __future__ import annotations

import hmac
import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from fastapi import FastAPI, Header, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import ValidationError
import uvicorn

from clauseguard_mcp.analytics import detect_source, get_analytics_snapshot, record_event, render_analytics_html
from clauseguard_mcp.audit_engine import audit_and_redline_contract, build_custom_redlined_docx
from clauseguard_mcp.billing_router import billing_router
from clauseguard_mcp.compare_catalog import resolve_base_url, sanitize_ref
from clauseguard_mcp.compare_router import compare_router
from clauseguard_mcp.docx_engine import extract_text_from_b64_docx, get_docx_artifact, get_docx_by_filename
from clauseguard_mcp.mcp_protocol import MCP_PROTOCOL_VERSION, MCP_TOOLS_CATALOG, handle_mcp_jsonrpc
from clauseguard_mcp.models import AuditContractRequest, CompareVersionsRequest, CustomDocxRequest, QuestionnaireRequest
from clauseguard_mcp.oauth import (
    PRO_PRICE_LABEL, STRIPE_UPGRADE_URL, _is_prod_runtime,
    check_and_consume_quota, exchange_code_for_token, get_oauth_metadata, issue_authorization_code,
)
from clauseguard_mcp.openapi_schema import build_chatgpt_openapi_spec
from clauseguard_mcp.playbooks import SAMPLE_CONTRACTS, SAMPLE_DIFF_VERSIONS, SAMPLE_QUESTIONNAIRE
from clauseguard_mcp.questionnaire_engine import autofill_security_questionnaire, compare_contract_versions
from clauseguard_mcp.studio_pages import render_about_html, render_docs_html, render_privacy_html, render_terms_html
from clauseguard_mcp.studio_styles import FAVICON_SVG
from clauseguard_mcp.studio_ui import render_studio_html

ROOT_DIR = Path(__file__).resolve().parent.parent
_OPENAI_CHALLENGE_STATE: dict[str, str] = {
    "token": os.environ.get("OPENAI_APPS_CHALLENGE", "jDYn4kfcZr0xfWceFTluiSzrrbhKoQiuKn3d_MPUPNE").strip()
}


def _resolve_caller_cid(request: Request, prefix: str, header_fallback: str = "") -> str:
    """Derive a trusted IP-scoped client_id in production (ignoring untrusted headers)."""
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[-1].strip()
    cf_ip = (request.headers.get("cf-connecting-ip") or "").strip() if os.environ.get("TRUST_CF_HEADERS") == "1" else ""
    caller_ip = cf_ip or forwarded or (request.client.host if request.client else "anonymous")
    if _is_prod_runtime():
        return f"{prefix}-{caller_ip}"
    raw_cid = (header_fallback or request.headers.get("x-client-id") or "").strip()
    return raw_cid or f"{prefix}-{caller_ip}"


def create_app() -> FastAPI:
    """Create and configure the ClauseGuard MCP FastAPI application."""
    app = FastAPI(
        title="ClauseGuard MCP",
        version="1.0.4",
        docs_url="/openapi-docs",
        description=(
            "Commercial Playbook Comparison, Microsoft Word (.docx) Track Changes Formatter, "
            "Draft Comparison & Security Questionnaire Desk (Informational Checklist Only — Not Legal Advice)."
        ),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS", "HEAD"],
        allow_headers=["*"],
    )

    _SECURITY_HEADERS = {
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Content-Security-Policy": "base-uri 'self'; object-src 'none'; frame-ancestors 'none'",
    }

    @app.middleware("http")
    async def security_headers_and_size_cap_middleware(
        request: Request, call_next: Any
    ) -> Response:
        cl_header = request.headers.get("content-length")
        if cl_header and cl_header.isdigit() and int(cl_header) > 5_000_000:
            resp: Response = JSONResponse(
                status_code=413, content={"error": "Payload too large"}
            )
            for k, v in _SECURITY_HEADERS.items():
                resp.headers[k] = v
            return resp
        if request.method == "HEAD":
            request.state.is_head = True
            request.scope["method"] = "GET"
            response = await call_next(request)
            if hasattr(response, "body_iterator"):
                await response.body_iterator.aclose()
            response = Response(status_code=response.status_code, headers=dict(response.headers))
        else:
            response = await call_next(request)
        for k, v in _SECURITY_HEADERS.items():
            response.headers[k] = v
        return response

    @app.get("/", response_class=HTMLResponse)
    def get_studio(request: Request) -> HTMLResponse:
        if not getattr(request.state, "is_head", False):
            ref = sanitize_ref(request.query_params.get("ref") or request.headers.get("x-clauseguard-ref"))
            record_event(event_type="page_view", source="Web Desk", detail="/", ref=ref)
        return HTMLResponse(content=render_studio_html())

    @app.get("/analytics", response_class=HTMLResponse)
    def get_analytics_page() -> HTMLResponse:
        return HTMLResponse(content=render_analytics_html())

    @app.get("/api/analytics")
    def get_analytics_json() -> dict[str, Any]:
        return get_analytics_snapshot()

    @app.get("/about", response_class=HTMLResponse)
    def get_about() -> HTMLResponse:
        return HTMLResponse(content=render_about_html())

    @app.get("/docs", response_class=HTMLResponse)
    @app.get("/documentation", response_class=HTMLResponse)
    def get_public_docs() -> HTMLResponse:
        return HTMLResponse(content=render_docs_html())

    @app.get("/privacy", response_class=HTMLResponse)
    def get_privacy() -> HTMLResponse:
        return HTMLResponse(content=render_privacy_html())

    @app.get("/terms", response_class=HTMLResponse)
    def get_terms() -> HTMLResponse:
        return HTMLResponse(content=render_terms_html())

    @app.get("/health")
    def get_health() -> dict[str, Any]:
        return {"status": "healthy", "service": "ClauseGuard MCP", "port": 8792}

    @app.get("/favicon.svg")
    def get_favicon_svg() -> Response:
        return Response(content=FAVICON_SVG, media_type="image/svg+xml")

    @app.get("/favicon.ico")
    def get_favicon_ico() -> Response:
        ico_path = ROOT_DIR / "openai_plugin_package" / "assets" / "favicon.ico"
        if ico_path.exists():
            return Response(content=ico_path.read_bytes(), media_type="image/x-icon")
        return get_favicon_svg()

    @app.get("/icon.png")
    @app.get("/apple-touch-icon.png")
    def get_icon_png() -> Response:
        png_path = ROOT_DIR / "openai_plugin_package" / "assets" / "icon.png"
        return Response(content=png_path.read_bytes(), media_type="image/png")

    @app.get("/.well-known/openai-apps-challenge", response_class=PlainTextResponse)
    def get_openai_challenge() -> PlainTextResponse:
        token = _OPENAI_CHALLENGE_STATE.get("token") or os.environ.get("OPENAI_APPS_CHALLENGE", "").strip()
        return PlainTextResponse(content=token)

    @app.post("/api/admin/openai-challenge")
    async def set_openai_challenge(request: Request) -> JSONResponse:
        expected_secret = os.environ.get("ADMIN_API_SECRET", "").strip()
        auth_header = (request.headers.get("authorization") or "").strip()
        bearer_secret = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
        provided_secret = (request.headers.get("x-admin-secret") or bearer_secret or "").strip()
        if not expected_secret or not hmac.compare_digest(provided_secret, expected_secret):
            return JSONResponse(status_code=403, content={"error": "Forbidden: valid admin secret required"})
        try:
            raw = await request.json()
            if not isinstance(raw, dict):
                return JSONResponse(status_code=400, content={"error": "Expected JSON object"})
        except Exception:
            return JSONResponse(status_code=400, content={"error": "Malformed JSON payload"})
        token = str(raw.get("token", "")).strip()
        _OPENAI_CHALLENGE_STATE["token"] = token
        return JSONResponse(status_code=200, content={"success": True, "token": token})

    @app.get("/openai-plugin.zip")
    def download_openai_plugin_zip() -> Response:
        zip_path = ROOT_DIR / "clauseguard-openai-plugin.zip"
        if not zip_path.exists():
            return JSONResponse(status_code=404, content={"error": "ZIP not found"})
        return Response(
            content=zip_path.read_bytes(), media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="clauseguard-openai-plugin.zip"'},
        )

    @app.get("/.well-known/oauth-authorization-server")
    def oauth_discovery(request: Request) -> Response:
        base_url = str(request.base_url).rstrip("/")
        if (request.headers.get("x-forwarded-proto") == "https" or "railway.app" in base_url) and request.query_params.get("oauth") != "1":
            return JSONResponse(status_code=404, content={"detail": "No authentication required for this MCP server."})
        return JSONResponse(status_code=200, content=get_oauth_metadata(base_url))

    @app.get("/oauth/authorize")
    def oauth_authorize(
        response_type: str = Query(default="code"), client_id: str = Query(...),
        redirect_uri: str = Query(...), code_challenge: str = Query(...),
        code_challenge_method: str = Query(default="S256"), scope: str = Query(default="mcp:tools"),
        state: str | None = Query(default=None),
    ) -> JSONResponse:
        if response_type != "code":
            return JSONResponse(status_code=400, content={"error": "unsupported_response_type", "error_description": "Use response_type=code"})
        try:
            grant = issue_authorization_code(
                client_id=client_id, redirect_uri=redirect_uri, code_challenge=code_challenge,
                code_challenge_method=code_challenge_method, scope=scope, state=state,
            )
            return JSONResponse(status_code=200, content=grant)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"error": "invalid_request", "error_description": str(exc)})

    @app.post("/oauth/token")
    async def oauth_token(request: Request) -> JSONResponse:
        raw_body = (await request.body()).decode("utf-8", errors="replace").strip()
        content_type = request.headers.get("content-type", "")
        params: dict[str, str] = {}
        if "application/json" in content_type or raw_body.startswith("{"):
            try:
                parsed_json = json.loads(raw_body)
                if isinstance(parsed_json, dict):
                    params = {str(k): str(v) for k, v in parsed_json.items() if v is not None}
            except Exception:
                params = {}
        else:
            qs = parse_qs(raw_body, keep_blank_values=True)
            params = {k: v[0] for k, v in qs.items() if v}
        if params.get("grant_type") != "authorization_code":
            return JSONResponse(status_code=400, content={"error": "unsupported_grant_type"})
        try:
            token_data = exchange_code_for_token(
                code=params.get("code", ""), code_verifier=params.get("code_verifier", ""),
                client_id=params.get("client_id", ""), redirect_uri=params.get("redirect_uri", ""),
            )
            return JSONResponse(status_code=200, content=token_data)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"error": "invalid_grant", "error_description": str(exc)})

    @app.get("/mcp")
    def mcp_stream_info() -> dict[str, Any]:
        return {
            "name": "ClauseGuard MCP",
            "version": "1.0.4",
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "transport": "streamable-http",
            "endpoint": "/mcp",
            "auth": "none",
            "tools": [t["name"] for t in MCP_TOOLS_CATALOG],
        }

    @app.post("/mcp")
    async def mcp_jsonrpc_endpoint(request: Request) -> Response:
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse(
                status_code=200,
                content={"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
            )
        caller_client_id = _resolve_caller_cid(request, "mcp")
        caller_api_key = request.headers.get("x-clauseguard-key") or request.headers.get("x-api-key")
        caller_bearer = request.headers.get("authorization")

        if isinstance(payload, list):
            results = []
            for item in payload:
                if isinstance(item, dict) and item.get("id") is None and str(item.get("method", "")).startswith("notifications/"):
                    continue
                if isinstance(item, dict):
                    results.append(handle_mcp_jsonrpc(item, client_id=caller_client_id, api_key=caller_api_key, bearer_token=caller_bearer))
            return Response(status_code=202) if not results else JSONResponse(status_code=200, content=results)

        if not isinstance(payload, dict):
            return JSONResponse(
                status_code=200,
                content={"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}},
            )
        method = str(payload.get("method", ""))
        raw_params = payload.get("params")
        params = raw_params if isinstance(raw_params, dict) else {}
        raw_ci = params.get("clientInfo")
        client_info = raw_ci if isinstance(raw_ci, dict) else {}
        src = detect_source(request.headers.get("user-agent", ""), path="/mcp", client_name=str(client_info.get("name", "")))
        ref = sanitize_ref(request.headers.get("x-clauseguard-ref"))
        if method in ("initialize", "tools/list"):
            record_event(event_type="mcp_connect", source=src, detail=method, ref=ref)
        elif method == "tools/call":
            t_name = str(params.get("name", "-"))
            t_args = params.get("arguments") or {}
            pb = str(t_args.get("playbook", "")) if isinstance(t_args, dict) else ""
            record_event(event_type="tool_call", source=src, tool_name=t_name, detail=pb or "MCP tool", ref=ref)

        if payload.get("id") is None and method.startswith("notifications/"):
            return Response(status_code=202)
        return JSONResponse(status_code=200, content=handle_mcp_jsonrpc(payload, client_id=caller_client_id, api_key=caller_api_key, bearer_token=caller_bearer))

    @app.get("/api/samples")
    def get_samples() -> dict[str, Any]:
        return {"contracts": SAMPLE_CONTRACTS, "questionnaire": list(SAMPLE_QUESTIONNAIRE), "diff_versions": SAMPLE_DIFF_VERSIONS}

    @app.get("/api/quota")
    def get_quota_status(
        x_client_id: str = Header(default="anonymous"),
        x_clauseguard_key: str | None = Header(default=None),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        return check_and_consume_quota(client_id=x_client_id, api_key=x_clauseguard_key, bearer_token=authorization, consume=False).__dict__

    @app.post("/api/extract-docx")
    async def api_extract_docx(request: Request) -> JSONResponse:
        try:
            raw = await request.json()
            if not isinstance(raw, dict):
                return JSONResponse(status_code=400, content={"success": False, "error": "Expected JSON object"})
            b64 = str(raw.get("docx_base64", "")).strip()
            text = extract_text_from_b64_docx(b64)
            return JSONResponse(status_code=200, content={"success": True, "text": text})
        except Exception as exc:
            return JSONResponse(status_code=422, content={"success": False, "error": str(exc)})

    @app.post("/api/docx/custom")
    async def api_custom_docx(request: Request) -> JSONResponse:
        try:
            raw = await request.json()
            if not isinstance(raw, dict):
                return JSONResponse(status_code=400, content={"success": False, "error": "Expected JSON object"})
            req = CustomDocxRequest(**raw)
            out = build_custom_redlined_docx(req)
            return JSONResponse(status_code=200, content={"success": True, **out})
        except (ValidationError, ValueError, TypeError) as exc:
            return JSONResponse(status_code=422, content={"success": False, "error": str(exc)})

    @app.post("/api/audit")
    async def api_audit_contract(
        request: Request,
        x_client_id: str = Header(default="anonymous"),
        x_clauseguard_key: str | None = Header(default=None),
        authorization: str | None = Header(default=None),
    ) -> JSONResponse:
        try:
            raw = await request.json()
            if not isinstance(raw, dict):
                return JSONResponse(status_code=400, content={"success": False, "error": "Expected JSON object", "code": "INVALID_JSON"})
            audit_req = AuditContractRequest(**raw)
        except (ValidationError, ValueError, TypeError) as exc:
            return JSONResponse(status_code=422, content={"success": False, "error": str(exc), "code": "VALIDATION_ERROR"})

        raw_text = (audit_req.contract_text or "").strip()
        is_sample = bool(raw_text) and any(
            raw_text == str(v.get("text", "") if isinstance(v, dict) else v).strip()
            for v in SAMPLE_CONTRACTS.values()
        )
        caller_cid = _resolve_caller_cid(request, "web", header_fallback=x_client_id)
        quota = check_and_consume_quota(
            client_id=caller_cid, api_key=x_clauseguard_key, bearer_token=authorization, consume=not is_sample
        )
        if not is_sample and not quota.allowed:
            return JSONResponse(
                status_code=402,
                content={
                    "success": False,
                    "code": "FREE_QUOTA_EXCEEDED",
                    "error": (
                        f"You have used your 1 complimentary agreement review for this month. "
                        f"Switch to the Professional Plan ({PRO_PRICE_LABEL}) for unlimited agreement "
                        "reviews, custom redline exports, and security questionnaire responses."
                    ),
                    "quota": quota.__dict__,
                },
            )

        res = audit_and_redline_contract(audit_req)
        src = detect_source(request.headers.get("user-agent", ""), path="/api/audit")
        ref = sanitize_ref(request.headers.get("x-clauseguard-ref"))
        record_event(event_type="tool_call", source=src, tool_name="audit_and_redline_contract", detail=audit_req.playbook, ref=ref)
        audit_dict = res.model_dump(mode="json")
        audit_dict["public_download_url"] = f"{resolve_base_url()}{res.download_url}"
        return JSONResponse(status_code=200, content={"success": True, "quota": quota.__dict__, "audit": audit_dict})

    @app.post("/api/questionnaire")
    async def api_questionnaire(request: Request) -> JSONResponse:
        try:
            raw = await request.json()
            if not isinstance(raw, dict):
                return JSONResponse(status_code=400, content={"success": False, "error": "Expected JSON object"})
            q_req = QuestionnaireRequest(**raw)
            res = autofill_security_questionnaire(q_req)
            src = detect_source(request.headers.get("user-agent", ""), path="/api/questionnaire")
            record_event(event_type="tool_call", source=src, tool_name="autofill_security_questionnaire", detail=f"{len(q_req.items)} items")
            return JSONResponse(status_code=200, content={"success": True, "result": res.model_dump(mode="json")})
        except (ValidationError, ValueError, TypeError) as exc:
            return JSONResponse(status_code=422, content={"success": False, "error": str(exc)})

    @app.post("/api/compare")
    async def api_compare(request: Request) -> JSONResponse:
        try:
            raw = await request.json()
            if not isinstance(raw, dict):
                return JSONResponse(status_code=400, content={"success": False, "error": "Expected JSON object"})
            c_req = CompareVersionsRequest(**raw)
            res = compare_contract_versions(c_req)
            src = detect_source(request.headers.get("user-agent", ""), path="/api/compare")
            record_event(event_type="tool_call", source=src, tool_name="compare_contract_versions", detail="draft diff")
            return JSONResponse(status_code=200, content={"success": True, "result": res.model_dump(mode="json")})
        except (ValidationError, ValueError, TypeError) as exc:
            return JSONResponse(status_code=422, content={"success": False, "error": str(exc)})

    @app.get("/api/docx/{doc_id}")
    def download_docx(doc_id: str, request: Request) -> Response:
        artifact = get_docx_artifact(doc_id)
        if artifact is None:
            return JSONResponse(status_code=404, content={"error": "Document artifact not found"})
        filename, docx_bytes = artifact
        src = detect_source(request.headers.get("user-agent", ""), path="/api/docx")
        record_event(event_type="docx_download", source=src, tool_name="download_docx", detail=filename)
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.get("/downloads/{filename}")
    def download_docx_by_name(filename: str, request: Request) -> Response:
        artifact = get_docx_by_filename(filename)
        if artifact is None:
            return JSONResponse(status_code=404, content={"error": "Document artifact not found"})
        safe_name, docx_bytes = artifact
        src = detect_source(request.headers.get("user-agent", ""), path="/downloads")
        record_event(event_type="docx_download", source=src, tool_name="download_docx", detail=safe_name)
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
        )

    @app.get("/manifests/claude")
    def get_claude_manifest() -> JSONResponse:
        path = ROOT_DIR / "claude-connector-manifest.json"
        return JSONResponse(content=json.loads(path.read_text(encoding="utf-8")))

    @app.get("/manifests/openai")
    def get_openai_manifest() -> JSONResponse:
        path = ROOT_DIR / "openai-mcp-app.json"
        return JSONResponse(content=json.loads(path.read_text(encoding="utf-8")))

    @app.post("/api/chatgpt/audit")
    async def api_chatgpt_audit(request: Request) -> JSONResponse:
        try:
            raw = await request.json()
            if not isinstance(raw, dict):
                return JSONResponse(status_code=400, content={"success": False, "error": "Expected JSON object"})
            audit_req = AuditContractRequest(**raw)
        except (ValidationError, ValueError, TypeError) as exc:
            return JSONResponse(status_code=422, content={"success": False, "error": str(exc)})
        caller_cid = _resolve_caller_cid(request, "chatgpt")
        api_key = str(raw.get("api_key", "")).strip() or request.headers.get("x-clauseguard-key") or request.headers.get("x-api-key")
        quota = check_and_consume_quota(
            client_id=caller_cid, api_key=api_key, bearer_token=request.headers.get("authorization"), consume=True
        )
        if not quota.allowed:
            return JSONResponse(
                status_code=402,
                content={
                    "success": False,
                    "code": "FREE_QUOTA_EXCEEDED",
                    "error": (
                        f"Complimentary review limit reached ({quota.used_this_month}/{quota.monthly_limit} this month). "
                        f"Upgrade to ClauseGuard Professional ({PRO_PRICE_LABEL}) at {STRIPE_UPGRADE_URL} for unlimited reviews."
                    ),
                    "quota": quota.__dict__,
                },
            )
        res = audit_and_redline_contract(audit_req)
        record_event(event_type="tool_call", source="ChatGPT", tool_name="audit_and_redline_contract", detail=audit_req.playbook)
        base_url = resolve_base_url()
        audit_dict = res.model_dump(mode="json", exclude={"redlined_docx_b64"})
        audit_dict["public_download_url"] = f"{base_url}{res.download_url}"
        audit_dict["web_review_desk_url"] = base_url
        return JSONResponse(status_code=200, content={"success": True, "quota": quota.__dict__, "audit": audit_dict})

    @app.get("/chatgpt-openapi.json")
    def get_chatgpt_openapi() -> JSONResponse:
        return JSONResponse(content=build_chatgpt_openapi_spec())

    app.include_router(billing_router)
    app.include_router(compare_router)
    return app


app = create_app()


if __name__ == "__main__":  # pragma: no cover
    uvicorn.run("clauseguard_mcp.app:app", host="0.0.0.0", port=8792, reload=False)
