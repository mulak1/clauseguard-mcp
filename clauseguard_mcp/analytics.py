"""Privacy-safe real-time telemetry & analytics for Claude, ChatGPT, and Web Studio usage.

Zero confidential contract text or customer PII is ever stored — only aggregate counters
and anonymized event metadata (timestamp, platform, tool name, playbook).
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import html
import re
from typing import Any

from clauseguard_mcp.persistence import increment_metrics, load_all_metrics


_SAFE_REF_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")

_DEFAULT_COUNTERS: dict[str, int] = {
    "total_events": 0,
    "mcp_connections": 0,
    "tool_calls_total": 0,
    "docx_downloads": 0,
    "web_page_views": 0,
    "pro_unlocks": 0,
}

_DEFAULT_BY_SOURCE: dict[str, int] = {
    "Claude": 0,
    "ChatGPT": 0,
    "Web Desk": 0,
    "Stripe Webhook": 0,
    "Other MCP Client": 0,
}

_DEFAULT_BY_TOOL: dict[str, int] = {
    "audit_and_redline_contract": 0,
    "autofill_security_questionnaire": 0,
    "compare_contract_versions": 0,
}

_DEFAULT_BY_PLAYBOOK: dict[str, int] = {
    "founder_friendly": 0,
    "saas_vendor": 0,
    "gdpr_dpa": 0,
    "hipaa_baa": 0,
}

_COUNTERS = _DEFAULT_COUNTERS
_BY_SOURCE = _DEFAULT_BY_SOURCE
_BY_TOOL = _DEFAULT_BY_TOOL
_BY_PLAYBOOK = _DEFAULT_BY_PLAYBOOK
_BY_REF: dict[str, int] = {}
_MAX_TRACKED_REFS = 200

_RECENT_EVENTS: deque[dict[str, str]] = deque(maxlen=50)


def detect_source(user_agent: str, path: str = "", client_name: str = "") -> str:
    """Classify the request caller as Claude, ChatGPT, Web Desk, or Other MCP Client."""
    ua = (user_agent or "").lower()
    cn = (client_name or "").lower()
    if "claude" in ua or "anthropic" in ua or "claude" in cn or "anthropic" in cn:
        return "Claude"
    if "chatgpt" in ua or "openai" in ua or "gpt" in cn or "/chatgpt" in path:
        return "ChatGPT"
    if path.startswith("/mcp"):
        return "Claude" if not ua or "python" not in ua else "Other MCP Client"
    return "Web Desk"


def record_event(
    *,
    event_type: str,
    source: str,
    tool_name: str = "-",
    detail: str = "",
    ref: str = "",
) -> None:
    """Record a privacy-safe telemetry event in SQLite (single transaction) + recent ring buffer."""
    src_bucket = source if source in _DEFAULT_BY_SOURCE else "Other MCP Client"
    updates: list[tuple[str, str, int]] = [
        ("counters", "total_events", 1),
        ("by_source", src_bucket, 1),
    ]

    if event_type == "mcp_connect":
        updates.append(("counters", "mcp_connections", 1))
    elif event_type == "tool_call":
        updates.append(("counters", "tool_calls_total", 1))
        if tool_name in _DEFAULT_BY_TOOL:
            updates.append(("by_tool", tool_name, 1))
        if detail in _DEFAULT_BY_PLAYBOOK:
            updates.append(("by_playbook", detail, 1))
    elif event_type == "docx_download":
        updates.append(("counters", "docx_downloads", 1))
    elif event_type == "page_view":
        updates.append(("counters", "web_page_views", 1))
    elif event_type == "pro_unlock":
        updates.append(("counters", "pro_unlocks", 1))

    clean_ref = (ref or "").strip()
    if clean_ref and _SAFE_REF_RE.fullmatch(clean_ref):
        existing_refs = load_all_metrics().get("by_ref", {})
        ref_key = clean_ref if (clean_ref in existing_refs or len(existing_refs) < _MAX_TRACKED_REFS) else "other"
        updates.append(("by_ref", ref_key, 1))

    increment_metrics(updates)

    safe_tool = str(tool_name or "-")[:80]
    safe_detail = str(detail or "-")[:80]
    _RECENT_EVENTS.appendleft(
        {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "source": str(source)[:80],
            "event": str(event_type)[:80],
            "tool": safe_tool,
            "detail": safe_detail,
        }
    )


def get_analytics_snapshot() -> dict[str, Any]:
    """Return persisted telemetry counters (single SQLite read) and recent anonymized events."""
    persisted = load_all_metrics()
    counters = dict(_DEFAULT_COUNTERS)
    counters.update({k: v for k, v in persisted.get("counters", {}).items() if k in counters})
    by_source = dict(_DEFAULT_BY_SOURCE)
    by_source.update({k: v for k, v in persisted.get("by_source", {}).items() if k in by_source})
    by_tool = dict(_DEFAULT_BY_TOOL)
    by_tool.update({k: v for k, v in persisted.get("by_tool", {}).items() if k in by_tool})
    by_playbook = dict(_DEFAULT_BY_PLAYBOOK)
    by_playbook.update({k: v for k, v in persisted.get("by_playbook", {}).items() if k in by_playbook})
    by_ref = dict(persisted.get("by_ref", {}))
    return {
        "counters": counters,
        "by_source": by_source,
        "by_tool": by_tool,
        "by_playbook": by_playbook,
        "by_ref": by_ref,
        "recent_events": list(_RECENT_EVENTS),
    }


def render_analytics_html() -> str:
    """Render the live HTML Analytics Dashboard for ClauseGuard across Claude, ChatGPT, and Web."""
    snap = get_analytics_snapshot()
    c = snap["counters"]
    src = snap["by_source"]
    tools = snap["by_tool"]
    pbs = snap["by_playbook"]
    rows = "".join(
        f"<tr><td>{html.escape(str(ev['timestamp']), quote=True)}</td>"
        f"<td><strong>{html.escape(str(ev['source']), quote=True)}</strong></td>"
        f"<td>{html.escape(str(ev['event']), quote=True)}</td>"
        f"<td><code>{html.escape(str(ev['tool']), quote=True)}</code></td>"
        f"<td>{html.escape(str(ev['detail']), quote=True)}</td></tr>"
        for ev in snap["recent_events"]
    ) or '<tr><td colspan="5" style="color:#666;">No events recorded yet in this container session.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Live Analytics (Claude, ChatGPT &amp; Web) — ClauseGuard</title>
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Instrument+Serif:wght@400&display=swap" rel="stylesheet">
  <style>
    body {{ font-family:'Instrument Sans',system-ui,sans-serif; background:#f9f9f9; color:#1f201d; margin:0; padding:2.5rem 1.5rem; line-height:1.6; }}
    main {{ max-width:980px; margin:0 auto; background:#ffffff; border-radius:22px; padding:2.5rem; }}
    h1 {{ font-family:'Instrument Serif',Georgia,serif; font-size:2.3rem; font-weight:400; margin:0 0 0.35rem; }}
    h2 {{ font-size:1.1rem; margin:2rem 0 0.75rem; color:#1b6e66; }}
    .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin-top:1rem; }}
    .card {{ background:#f9f9f9; border-radius:16px; padding:1.1rem 1.25rem; }}
    .val {{ font-size:1.85rem; font-weight:600; color:#1b6e66; font-variant-numeric:tabular-nums; }}
    .lbl {{ font-size:0.86rem; color:#63645e; }}
    table {{ width:100%; border-collapse:collapse; margin-top:0.5rem; font-size:0.9rem; }}
    th, td {{ text-align:left; padding:0.6rem 0.75rem; border-bottom:1px solid #e7e7e5; }}
    th {{ background:#f9f9f9; color:#1b6e66; font-weight:600; }}
    code {{ background:#f2f2f0; padding:0.15rem 0.4rem; border-radius:6px; font-size:0.84rem; }}
    a {{ color:#1b6e66; text-decoration:none; font-weight:500; }}
  </style>
</head>
<body>
  <main>
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:1rem;">
      <a href="/">← Return to ClauseGuard Review Desk</a>
      <a href="/analytics">↻ Refresh Live Telemetry</a>
    </div>
    <h1>ClauseGuard Live Analytics</h1>
    <p style="color:#63645e;margin-top:0;">Real-time, privacy-safe usage telemetry across <strong>Claude Connectors</strong>, <strong>ChatGPT</strong>, and the <strong>Web Review Desk</strong> (zero contract text stored).</p>

    <div class="grid">
      <div class="card"><div class="val">{src.get('Claude', 0)}</div><div class="lbl">Claude MCP Events</div></div>
      <div class="card"><div class="val">{src.get('ChatGPT', 0)}</div><div class="lbl">ChatGPT Events</div></div>
      <div class="card"><div class="val">{src.get('Web Desk', 0)}</div><div class="lbl">Web Studio Events</div></div>
      <div class="card"><div class="val">{c.get('tool_calls_total', 0)}</div><div class="lbl">Total Tool Runs</div></div>
      <div class="card"><div class="val">{c.get('docx_downloads', 0)}</div><div class="lbl">Word (.docx) Downloads</div></div>
      <div class="card"><div class="val">{c.get('pro_unlocks', 0)}</div><div class="lbl">Pro Plan Activations</div></div>
    </div>

    <h2>Tool Breakdown</h2>
    <div class="grid">
      <div class="card"><div class="val">{tools.get('audit_and_redline_contract', 0)}</div><div class="lbl">Review &amp; Redline Contract</div></div>
      <div class="card"><div class="val">{tools.get('autofill_security_questionnaire', 0)}</div><div class="lbl">Security Questionnaire</div></div>
      <div class="card"><div class="val">{tools.get('compare_contract_versions', 0)}</div><div class="lbl">Compare Contract Drafts</div></div>
    </div>

    <h2>Playbook Popularity</h2>
    <div class="grid">
      <div class="card"><div class="val">{pbs.get('founder_friendly', 0)}</div><div class="lbl">Founder-Friendly</div></div>
      <div class="card"><div class="val">{pbs.get('saas_vendor', 0)}</div><div class="lbl">SaaS Vendor</div></div>
      <div class="card"><div class="val">{pbs.get('gdpr_dpa', 0)}</div><div class="lbl">GDPR DPA</div></div>
      <div class="card"><div class="val">{pbs.get('hipaa_baa', 0)}</div><div class="lbl">HIPAA BAA</div></div>
    </div>

    <h2>Recent Activity Feed (Last 50 Events)</h2>
    <table>
      <thead>
        <tr><th>Timestamp</th><th>Platform</th><th>Event</th><th>Tool</th><th>Playbook / Detail</th></tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>
  </main>
</body>
</html>"""
