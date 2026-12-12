"""Streamable HTTP MCP Protocol Handler (JSON-RPC 2.0) for Claude & ChatGPT Connectors."""

from __future__ import annotations

import json
from typing import Any
from pydantic import ValidationError

from clauseguard_mcp.audit_engine import audit_and_redline_contract
from clauseguard_mcp.compare_catalog import resolve_base_url
from clauseguard_mcp.docx_engine import sanitize_docx_filename
from clauseguard_mcp.models import (
    AuditContractRequest,
    CompareVersionsRequest,
    QuestionnaireRequest,
)
from clauseguard_mcp.oauth import (
    PRO_PRICE_LABEL,
    STRIPE_UPGRADE_URL,
    _is_prod_runtime,
    check_and_consume_quota,
    is_pro_credential,
)
from clauseguard_mcp.questionnaire_engine import (
    autofill_security_questionnaire,
    compare_contract_versions,
)


MCP_PROTOCOL_VERSION = "2025-03-26"

MCP_TOOLS_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "name": "audit_and_redline_contract",
        "title": "Redline Contract & Export Word (.docx) Track Changes",
        "description": (
            "Compares a commercial agreement draft (NDA, MSA, SaaS subscription, DPA, BAA, SOW, "
            "or vendor contract) clause-by-clause against a deterministic commercial playbook and "
            "exports a downloadable Microsoft Word (.docx) file with native OpenXML Track Changes "
            "(<w:del>/<w:ins>) markup. Informational document comparison and formatting utility "
            "only — does not provide legal advice."
        ),
        "annotations": {
            "title": "Compare Agreement Draft & Format Word Track Changes",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "required": ["contract_text"],
            "properties": {
                "contract_text": {
                    "type": "string",
                    "description": "Plain-text wording of the commercial agreement draft to compare.",
                },
                "playbook": {
                    "type": "string",
                    "enum": ["founder_friendly", "saas_vendor", "gdpr_dpa", "hipaa_baa"],
                    "default": "founder_friendly",
                    "description": "Commercial checklist preset to compare against (default: founder_friendly).",
                },
                "contract_name": {
                    "type": "string",
                    "default": "Agreement_Track_Changes.docx",
                    "description": "Filename for the formatted Microsoft Word (.docx) Track Changes output.",
                },
                "author": {
                    "type": "string",
                    "default": "ClauseGuard Document Comparison",
                    "description": "Author label displayed in the Word Track Changes markup.",
                },
                "api_key": {
                    "type": "string",
                    "description": "Optional ClauseGuard Professional Plan API key.",
                },
            },
        },
    },
    {
        "name": "autofill_security_questionnaire",
        "title": "Autofill SOC 2 / GDPR / HIPAA Security Questionnaire",
        "description": (
            "Drafts structured security and privacy questionnaire responses with control evidence "
            "citations and confidence ratings across SOC 2 Type II, GDPR, HIPAA, ISO 27001, "
            "encryption, incident response, access control, and resilience. Informational security "
            "documentation helper only — not legal or compliance certification advice."
        ),
        "annotations": {
            "title": "Complete Security Questionnaire",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "required": ["items"],
            "properties": {
                "items": {
                    "type": "array",
                    "description": "List of customer security or privacy questionnaire items to answer.",
                    "items": {
                        "type": "object",
                        "required": ["id", "question"],
                        "properties": {
                            "id": {
                                "type": "string",
                                "description": "Question identifier or row number (for example, Q-01).",
                            },
                            "question": {
                                "type": "string",
                                "description": "Full text of the customer security or compliance question.",
                            },
                            "category_hint": {
                                "type": "string",
                                "description": "Optional topic hint such as encryption, soc2, gdpr, hipaa, or incident_response.",
                            },
                        },
                    },
                },
                "profile": {
                    "type": "object",
                    "description": "Optional organization security posture overrides (such as encryption standard or breach notification window).",
                },
                "api_key": {
                    "type": "string",
                    "description": "Optional ClauseGuard Professional Plan API key.",
                },
            },
        },
    },
    {
        "name": "compare_contract_versions",
        "title": "Diff Two Contract Drafts & Flag Hidden Risk Shifts",
        "description": (
            "Compares an earlier baseline contract draft against a counterparty markup clause-by-clause "
            "to flag material commercial shifts including uncapped liability, extended payment windows, "
            "changed governing law, multi-year auto-renewals, and one-sided indemnity. Informational "
            "text-diff utility only — does not provide legal advice."
        ),
        "annotations": {
            "title": "Compare Two Contract Drafts",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "inputSchema": {
            "type": "object",
            "required": ["version_a_text", "version_b_text"],
            "properties": {
                "version_a_text": {
                    "type": "string",
                    "description": "Full text of the original baseline contract draft (Version A).",
                },
                "version_b_text": {
                    "type": "string",
                    "description": "Full text of the revised or counterparty-returned contract draft (Version B).",
                },
                "version_a_name": {
                    "type": "string",
                    "default": "Baseline_Draft_v1.docx",
                    "description": "Label or filename for the baseline contract draft.",
                },
                "version_b_name": {
                    "type": "string",
                    "default": "Counterparty_Markup_v2.docx",
                    "description": "Label or filename for the revised counterparty contract draft.",
                },
                "api_key": {
                    "type": "string",
                    "description": "Optional ClauseGuard Professional Plan API key.",
                },
            },
        },
    },
)


def handle_mcp_jsonrpc(
    payload: dict[str, Any],
    *,
    client_id: str = "anonymous",
    api_key: str | None = None,
    bearer_token: str | None = None,
) -> dict[str, Any]:
    """Process a single JSON-RPC 2.0 request for the Streamable HTTP /mcp endpoint."""
    rpc_id = payload.get("id")
    method = payload.get("method")
    raw_params = payload.get("params")
    if raw_params is not None and not isinstance(raw_params, dict):
        return _rpc_error(rpc_id, -32602, "Invalid params: expected JSON object.")
    params = raw_params or {}

    if payload.get("jsonrpc") != "2.0" or not isinstance(method, str):
        return _rpc_error(rpc_id, -32600, "Invalid JSON-RPC 2.0 request envelope.")

    if method == "initialize":
        return _rpc_result(
            rpc_id,
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "instructions": (
                    "ClauseGuard produces deterministic commercial playbook comparisons, downloadable "
                    "Microsoft Word (.docx) files with native OpenXML Track Changes (<w:del>/<w:ins>), "
                    "draft-vs-draft diffs, and SOC 2/GDPR/HIPAA security questionnaire drafts. "
                    "Call audit_and_redline_contract when the user wants playbook findings or a "
                    "downloadable Track Changes .docx file. Always include the non-legal-advice disclaimer."
                ),
                "serverInfo": {
                    "name": "ClauseGuard MCP",
                    "version": "1.0.4",
                    "description": (
                        "Commercial Playbook Comparison, Word (.docx) Track Changes Formatter & Security "
                        "Questionnaire Helper (Informational Checklist Only — Not Legal Advice)"
                    ),
                },
            },
        )

    if method in ("notifications/initialized", "ping"):
        return _rpc_result(rpc_id, {"status": "ok"})

    if method == "tools/list":
        return _rpc_result(rpc_id, {"tools": list(MCP_TOOLS_CATALOG)})

    if method == "tools/call":
        return _dispatch_tool_call(
            rpc_id,
            params,
            client_id=client_id,
            api_key=api_key,
            bearer_token=bearer_token,
        )

    return _rpc_error(rpc_id, -32601, f"Method not found: {method}")


def _dispatch_tool_call(
    rpc_id: Any,
    params: dict[str, Any],
    *,
    client_id: str = "anonymous",
    api_key: str | None = None,
    bearer_token: str | None = None,
) -> dict[str, Any]:
    tool_name = params.get("name")
    arguments = params.get("arguments") or {}
    arg_key = (
        str(arguments.get("api_key", "")).strip()
        if isinstance(arguments, dict) and arguments.get("api_key")
        else None
    )
    effective_key = arg_key or api_key
    effective_client = (
        str(arguments.get("client_id", "")).strip()
        if (not _is_prod_runtime() and isinstance(arguments, dict) and arguments.get("client_id"))
        else client_id
    ) or "anonymous"

    try:
        if tool_name in ("audit_and_redline_contract", "compare_agreement_to_playbook"):
            req = AuditContractRequest(**arguments) if isinstance(arguments, dict) else AuditContractRequest(contract_text=str(arguments))
            quota = check_and_consume_quota(
                client_id=effective_client,
                api_key=effective_key,
                bearer_token=bearer_token,
                consume=True,
            )
            if not quota.allowed:
                upgrade_msg = (
                    f"Free tier limit reached ({quota.used_this_month}/{quota.monthly_limit} complimentary contract review used this month). "
                    f"Upgrade to ClauseGuard Professional ({PRO_PRICE_LABEL}) at {STRIPE_UPGRADE_URL} and pass your api_key "
                    "for unlimited contract reviews and Microsoft Word (.docx) Track Changes redlines."
                )
                return _rpc_result(
                    rpc_id,
                    {
                        "isError": True,
                        "content": [{"type": "text", "text": upgrade_msg}],
                        "structuredContent": {
                            "code": "FREE_QUOTA_EXCEEDED",
                            "error": upgrade_msg,
                            "upgrade_url": STRIPE_UPGRADE_URL,
                            "quota": quota.__dict__,
                        },
                    },
                )
            res = audit_and_redline_contract(req)
            data = res.model_dump(mode="json", exclude={"redlined_docx_b64"})
            base_url = resolve_base_url()
            safe_fn = sanitize_docx_filename(res.contract_name)
            friendly_docx_url = f"{base_url}/downloads/{res.doc_id}_{safe_fn}"
            public_docx_url = f"{base_url}{res.download_url}"
            data["download_docx_url"] = friendly_docx_url
            data["public_download_url"] = public_docx_url
            data["quota"] = quota.__dict__
            text_summary = (
                f"{res.sign_off_recommendation}\n"
                f"{res.executive_summary}\n"
                f"Download Word (.docx) with Track Changes: {friendly_docx_url}\n"
                f"Disclaimer: {res.disclaimer}"
            )
            if quota.tier == "free":
                callout, upgrade_meta = build_mcp_pro_upgrade("audit_and_redline_contract", quota.__dict__)
                text_summary += callout
                data["pro_upgrade"] = upgrade_meta
            return _tool_success(rpc_id, text_summary, data)

        if tool_name == "autofill_security_questionnaire":
            req_q = (
                QuestionnaireRequest(**arguments)
                if isinstance(arguments, dict)
                else QuestionnaireRequest.model_validate(arguments)
            )
            res_q = autofill_security_questionnaire(req_q)
            data_q = res_q.model_dump(mode="json")
            data_q["disclaimer"] = (
                "Informational Security Documentation Draft Only — Not Legal or Audit Certification Advice."
            )
            text_q = (
                f"Auto-completed {res_q.auto_completed_count}/{res_q.total_items} security questionnaire "
                f"items for {res_q.company_name} (avg confidence: {res_q.average_confidence:.0%}). "
                "Informational security documentation draft only — verify against your organization's current audit reports."
            )
            if not is_pro_credential(effective_key, bearer_token):
                callout_q, upgrade_q = build_mcp_pro_upgrade("autofill_security_questionnaire")
                text_q += callout_q
                data_q["pro_upgrade"] = upgrade_q
            return _tool_success(rpc_id, text_q, data_q)

        if tool_name == "compare_contract_versions":
            req_c = (
                CompareVersionsRequest(**arguments)
                if isinstance(arguments, dict)
                else CompareVersionsRequest.model_validate(arguments)
            )
            res_c = compare_contract_versions(req_c)
            data_c = res_c.model_dump(mode="json")
            data_c["disclaimer"] = (
                "Informational Document Diff Only — Not Legal Advice: Review all draft changes with qualified legal counsel."
            )
            text_c = f"{res_c.summary} (Informational comparison only — not legal advice.)"
            if not is_pro_credential(effective_key, bearer_token):
                callout_c, upgrade_c = build_mcp_pro_upgrade("compare_contract_versions")
                text_c += callout_c
                data_c["pro_upgrade"] = upgrade_c
            return _tool_success(rpc_id, text_c, data_c)

        return _rpc_error(rpc_id, -32602, f"Unknown MCP tool: {tool_name}")
    except (ValidationError, ValueError) as exc:
        return _rpc_error(rpc_id, -32602, f"Invalid tool arguments: {exc}")


def build_mcp_pro_upgrade(
    tool_name: str, quota_dict: dict[str, Any] | None = None
) -> tuple[str, dict[str, Any]]:
    """Return a concise non-breaking Pro upgrade callout and metadata block for free MCP calls."""
    ref_slug = f"mcp_{tool_name}"[:64]
    checkout_url = f"{STRIPE_UPGRADE_URL}?client_reference_id={ref_slug}"
    quota_note = ""
    if quota_dict and quota_dict.get("monthly_limit"):
        quota_note = (
            f" ({quota_dict.get('used_this_month', 1)}/{quota_dict['monthly_limit']} "
            "free monthly contract review used)"
        )
    callout = (
        f"\n\n---\n"
        f"ClauseGuard Pro ({PRO_PRICE_LABEL}/mo){quota_note}: Unlock unlimited Microsoft Word (.docx) "
        f"Track Changes redline exports, all commercial playbook packs (MSA, NDA, GDPR DPA, HIPAA BAA), "
        f"and unlimited draft diffs & security questionnaires: {checkout_url}"
    )
    meta: dict[str, Any] = {
        "tier": "free",
        "plan": f"ClauseGuard Professional ({PRO_PRICE_LABEL}/mo)",
        "price_monthly_usd": 49.99,
        "checkout_url": checkout_url,
        "features": [
            "Unlimited Microsoft Word (.docx) Track Changes redline exports",
            "Full commercial playbook packs (Founder/Buyer, SaaS Vendor, GDPR DPA, HIPAA BAA)",
            "Unlimited contract draft comparisons & SOC 2 / GDPR / HIPAA questionnaire autofills",
        ],
    }
    return callout, meta


def _tool_success(rpc_id: Any, summary_text: str, structured: dict[str, Any]) -> dict[str, Any]:
    return _rpc_result(
        rpc_id,
        {
            "isError": False,
            "content": [
                {"type": "text", "text": summary_text},
                {"type": "text", "text": json.dumps(structured)},
            ],
            "structuredContent": structured,
        },
    )


def _rpc_result(rpc_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": rpc_id, "result": result}


def _rpc_error(rpc_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": code, "message": message}}
