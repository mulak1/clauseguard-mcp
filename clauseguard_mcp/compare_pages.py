"""Server-side HTML renderers for /compare, /compare/<slug>, and 404 pages."""

from __future__ import annotations

import html
import json
from typing import Any

from clauseguard_mcp.oauth import PRO_PRICE_LABEL, STRIPE_UPGRADE_URL


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _safe_json_ld(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")


def _brand_svg() -> str:
    return (
        '<svg width="38" height="38" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<rect width="48" height="48" rx="11" fill="#09221F" stroke="#1B6E66" stroke-width="2"/>'
        '<path d="M24 6L38 10.5V24.5C38 33.5 32 39.5 24 43C16 39.5 10 33.5 10 24.5V10.5L24 6Z" '
        'fill="#134E4A" stroke="#5ED4C6" stroke-width="1.5"/>'
        '<rect x="14" y="11" width="20" height="24" rx="3" fill="#F8FAFC"/>'
        '<rect x="16.5" y="14" width="10" height="2" rx="1" fill="#0F172A"/>'
        '<rect x="16.5" y="18" width="15" height="4" rx="1.5" fill="#FEE2E2"/>'
        '<rect x="16.5" y="23.5" width="15" height="4" rx="1.5" fill="#D1FAE5"/>'
        '<circle cx="33.5" cy="33.5" r="6.5" fill="#10B981" stroke="#F8FAFC" stroke-width="1.5"/>'
        '<path d="M30.8 33.6L32.6 35.4L36.4 31.6" stroke="#FFFFFF" stroke-width="1.8" '
        'fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )


def _header_html(slug: str) -> str:
    upgrade_href = _esc(f"{STRIPE_UPGRADE_URL}?client_reference_id=compare-{slug}")
    return f"""<header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="/?ref=compare-{_esc(slug)}" data-compare-cta="1">
        <span class="brand-mark" aria-hidden="true">{_brand_svg()}</span>
        <span>
          <span class="brand-title" style="display:block;">ClauseGuard MCP</span>
          <span class="brand-sub" style="display:block;">Playbook Redlines, Word Track Changes (.docx) &amp; Security Desk</span>
        </span>
      </a>
      <nav class="trust-strip" aria-label="Primary navigation">
        <a href="/?ref=compare-{_esc(slug)}" data-compare-cta="1">Review Desk</a>
        <a href="/compare">Comparisons</a>
        <a href="/docs">Documentation</a>
        <a href="/privacy">Privacy Policy</a>
        <a href="/terms">Terms</a>
        <a href="{upgrade_href}" target="_blank" rel="noopener">Upgrade ({_esc(PRO_PRICE_LABEL)}) →</a>
      </nav>
    </div>
  </header>"""


def _footer_html(slug: str) -> str:
    return f"""<footer class="legal-footer">
    <p>ClauseGuard provides automated commercial contract analysis and redline drafting, not formal legal representation or an attorney-client relationship.</p>
    <div class="footer-links">
      <a href="/?ref=compare-{_esc(slug)}" data-compare-cta="1">Open Review Desk</a>
      <a href="/compare">All Comparisons</a>
      <a href="/about">About</a>
      <a href="/docs">Documentation</a>
      <a href="/privacy">Privacy Policy</a>
      <a href="/terms">Terms &amp; Disclaimer</a>
    </div>
  </footer>"""


def _grader_section_html(slug: str, default_preset: str) -> str:
    cta_href = _esc(f"/?ref=compare-{slug}")
    return f"""<section id="cg-trojan-grader" class="trojan-shell" data-default-preset="{_esc(default_preset)}" aria-labelledby="cg-grader-heading">
      <div class="trojan-head">
        <div>
          <span class="hero-kicker">Ungated Interactive Micro-Tool · Zero Login · Zero Quota Used</span>
          <h2 id="cg-grader-heading" style="font-family:var(--serif);font-size:26px;font-weight:400;">Free Commercial Clause Risk Grader</h2>
          <p style="font-size:0.94rem;color:var(--muted);max-width:68ch;margin-top:0.25rem;">
            Runs ClauseGuard's deterministic playbook rules directly in your browser (your 1 complimentary .docx export/month stays untouched). Informational commercial checklist only — not legal advice.
          </p>
        </div>
        <a id="cg-grader-powered-link" class="cg-btn" href="{cta_href}" data-compare-cta="1">Powered by ClauseGuard — Open Full .docx Review Desk →</a>
      </div>

      <div class="preset-row" role="group" aria-label="Sample contract presets">
        <button type="button" class="preset-pill" data-preset="predatory_msa" aria-pressed="false">Uncapped Indemnity &amp; Liability</button>
        <button type="button" class="preset-pill" data-preset="supercap_renewal" aria-pressed="false">Super-Cap &amp; 120d Auto-Renewal</button>
        <button type="button" class="preset-pill" data-preset="gdpr_dpa" aria-pressed="false">Silent Subprocessor &amp; 30d Breach</button>
        <button type="button" class="preset-pill" data-preset="balanced_msa" aria-pressed="false">Balanced MSA Standard</button>
      </div>

      <div class="grader-controls">
        <div>
          <label class="grader-label" for="cg-grader-playbook">Commercial Playbook Standard</label>
          <select id="cg-grader-playbook" class="grader-select">
            <option value="founder_friendly">Balanced Buyer &amp; Founder Standard</option>
            <option value="saas_vendor">Software Provider Commercial Standard</option>
            <option value="gdpr_dpa">Data Privacy &amp; Subprocessor Standard (GDPR DPA)</option>
            <option value="hipaa_baa">Healthcare Privacy Standard (HIPAA BAA)</option>
          </select>
        </div>
      </div>

      <label class="grader-label" for="cg-grader-input">Agreement Clause Text (Paste any MSA, NDA, or DPA excerpt)</label>
      <textarea id="cg-grader-input" class="grader-textarea" placeholder="Paste at least 20 characters (4+ words) of commercial contract language..."></textarea>

      <div id="cg-grader-alert" class="grader-alert" role="alert" hidden></div>

      <div class="grader-score-bar">
        <div class="badge-row">
          <strong style="font-size:1.15rem;">Variance Score: <span id="cg-grader-score-val">--/100</span></strong>
          <span id="cg-grader-level-badge" class="sev-pill sev-MODERATE">READY</span>
        </div>
        <span style="font-size:0.85rem;color:var(--muted);">Deterministic 7-rule playbook + missing-protection scan</span>
      </div>

      <div id="cg-grader-findings" class="grader-findings"></div>

      <label class="grader-label" for="cg-grader-output" style="margin-top:0.9rem;">Copyable Redline Talking Points (Watermarked)</label>
      <pre id="cg-grader-output" class="grader-pre"></pre>
      <div class="copy-row">
        <button type="button" id="cg-grader-copy-btn" class="cg-btn secondary">Copy Redline Talking Points</button>
        <a class="cg-btn" href="{cta_href}" data-compare-cta="1">Generate Word (.docx) Track Changes →</a>
        <span id="cg-grader-copy-status" class="copy-status" role="status" aria-live="polite"></span>
      </div>
    </section>"""


def _head_html(
    *,
    title: str,
    description: str,
    canonical_url: str | None,
    og_type: str,
    json_ld: Any | None = None,
    noindex: bool = False,
) -> str:
    canonical_tag = f'<link rel="canonical" href="{_esc(canonical_url)}" />' if canonical_url else ""
    robots_tag = '<meta name="robots" content="noindex, nofollow" />' if noindex else ""
    og_tags = ""
    if canonical_url and not noindex:
        og_tags = (
            f'<meta property="og:type" content="{_esc(og_type)}" />\n'
            f'  <meta property="og:title" content="{_esc(title)}" />\n'
            f'  <meta property="og:description" content="{_esc(description)}" />\n'
            f'  <meta property="og:url" content="{_esc(canonical_url)}" />\n'
            f'  <meta name="twitter:card" content="summary" />'
        )
    ld_tag = f'<script type="application/ld+json">{_safe_json_ld(json_ld)}</script>' if json_ld is not None else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(title)}</title>
  <meta name="description" content="{_esc(description)}" />
  {robots_tag}
  {canonical_tag}
  {og_tags}
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="icon" type="image/png" href="/icon.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Instrument+Serif:wght@400&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="/static/compare.css" />
  {ld_tag}
  <script src="/static/compare_attribution.js" defer></script>
  <script src="/static/clause_grader.js" defer></script>
</head>"""


def render_compare_hub_html(catalog: dict[str, Any], site_url: str) -> str:
    """Render SSR /compare hub page listing all competitors + embedded Commercial Clause Risk Grader."""
    base = site_url.rstrip("/")
    canonical = f"{base}/compare"
    title = "ClauseGuard Alternatives & Comparisons | vs. Spellbook, Ironclad, Harvey AI, SpotDraft & More"
    desc = (
        f"Compare ClauseGuard ({PRO_PRICE_LABEL} Pro, 1 free review/mo) against 10 top contract AI & CLM "
        "tools including Spellbook, Ironclad, Harvey AI, and SpotDraft."
    )
    competitors = catalog["competitors"]
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "ClauseGuard", "item": f"{base}/"},
                {"@type": "ListItem", "position": 2, "name": "Comparisons", "item": canonical},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": "ClauseGuard Alternative Comparisons",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx,
                    "name": f"ClauseGuard vs. {c['name']}",
                    "url": f"{base}/compare/{c['slug']}",
                }
                for idx, c in enumerate(competitors, start=1)
            ],
        },
    ]
    cards = "\n".join(
        f"""<article class="compare-card">
        <span class="compare-cat">{_esc(c['category'])}</span>
        <h2>ClauseGuard vs. {_esc(c['name'])}</h2>
        <p style="font-size:0.94rem;color:var(--muted);flex:1;">{_esc(c['summary'])}</p>
        <div class="cta-row">
          <a class="cg-btn" href="/compare/{_esc(c['slug'])}">Compare vs. {_esc(c['name'])} →</a>
          <a class="cg-btn secondary" href="/?ref=compare-{_esc(c['slug'])}">Try Review Desk</a>
        </div>
      </article>"""
        for c in competitors
    )
    return f"""{_head_html(title=title, description=desc, canonical_url=canonical, og_type="website", json_ld=ld)}
<body data-compare-slug="hub">
  {_header_html("hub")}
  <main class="shell">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="/?ref=compare-hub" data-compare-cta="1">ClauseGuard</a>
      <span aria-hidden="true">/</span>
      <span>Comparisons</span>
    </nav>
    <section class="hero-card">
      <span class="hero-kicker">Transparent Pricing: 1 Free Review/Mo · {PRO_PRICE_LABEL} Pro Unlimited</span>
      <h1>Compare ClauseGuard Against Legal AI &amp; CLM Alternatives</h1>
      <p class="lead">
        Factual side-by-side comparisons against Word add-ins and enterprise CLM platforms. Zero login required to test the Commercial Clause Risk Grader below or export 1 complimentary Microsoft Word (.docx) Track Changes file each month.
      </p>
      <div class="cta-row">
        <a class="cg-btn" href="/?ref=compare-hub" data-compare-cta="1">Open Full .docx Review Desk →</a>
        <a class="cg-btn secondary" href="#cg-trojan-grader">Jump to Free Clause Grader ↓</a>
      </div>
    </section>

    <h2 class="section-title">Side-by-Side Comparison Guides</h2>
    <section class="compare-grid" aria-label="Competitor comparisons">
      {cards}
    </section>

    {_grader_section_html("hub", "predatory_msa")}
    {_footer_html("hub")}
  </main>
</body>
</html>"""


def render_compare_detail_html(catalog: dict[str, Any], comp: dict[str, Any], site_url: str) -> str:
    """Render SSR /compare/<slug> detail page with comparison table, grader, FAQs, and JSON-LD."""
    base = site_url.rstrip("/")
    slug = str(comp["slug"])
    canonical = f"{base}/compare/{slug}"
    title = str(comp["metaTitle"])
    desc = str(comp["metaDescription"])
    faqs = comp["faqs"]
    ld = [
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "ClauseGuard", "item": f"{base}/"},
                {"@type": "ListItem", "position": 2, "name": "Comparisons", "item": f"{base}/compare"},
                {"@type": "ListItem", "position": 3, "name": f"vs. {comp['name']}", "item": canonical},
            ],
        },
        {
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            "name": "ClauseGuard MCP",
            "applicationCategory": "BusinessApplication",
            "operatingSystem": "Web, Claude MCP, ChatGPT",
            "url": f"{base}/",
            "offers": {"@type": "Offer", "price": "49.99", "priceCurrency": "USD"},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {"@type": "Answer", "text": a},
                }
                for q, a in faqs
            ],
        },
    ]
    table_rows = "\n".join(
        f"<tr><th scope=\"row\">{_esc(dim)}</th><td>{_esc(cg)}</td><td>{_esc(other)}</td></tr>"
        for dim, cg, other in comp["rows"]
    )
    faq_html = "\n".join(
        f"""<details class="faq-item">
        <summary>{_esc(q)}</summary>
        <div class="faq-body">{_esc(a)}</div>
      </details>"""
        for q, a in faqs
    )
    peers = "\n".join(
        f'<a class="peer-link" href="/compare/{_esc(c["slug"])}">vs. {_esc(c["name"])}</a>'
        for c in catalog["competitors"]
        if c["slug"] != slug
    )
    return f"""{_head_html(title=title, description=desc, canonical_url=canonical, og_type="article", json_ld=ld)}
<body data-compare-slug="{_esc(slug)}">
  {_header_html(slug)}
  <main class="shell">
    <nav class="breadcrumb" aria-label="Breadcrumb">
      <a href="/?ref=compare-{_esc(slug)}" data-compare-cta="1">ClauseGuard</a>
      <span aria-hidden="true">/</span>
      <a href="/compare">Comparisons</a>
      <span aria-hidden="true">/</span>
      <span>vs. {_esc(comp['name'])}</span>
    </nav>
    <section class="hero-card">
      <span class="hero-kicker">{_esc(comp['category'])} · 1 Free Review/Mo · {PRO_PRICE_LABEL} Pro</span>
      <h1>{_esc(comp['headline'])}</h1>
      <p class="lead">{_esc(comp['summary'])}</p>
      <div class="cta-row">
        <a class="cg-btn" href="/?ref=compare-{_esc(slug)}" data-compare-cta="1">Open ClauseGuard Review Desk →</a>
        <a class="cg-btn secondary" href="#cg-trojan-grader">Grade a Clause Free ↓</a>
      </div>
      <div class="decision-split">
        <div class="decision-box">
          <h3>Keep {_esc(comp['name'])} when</h3>
          <p style="font-size:0.93rem;color:var(--muted);">{_esc(comp['keepWhen'])}</p>
        </div>
        <div class="decision-box switch">
          <h3>Switch to ClauseGuard when</h3>
          <p style="font-size:0.93rem;color:var(--text);">{_esc(comp['switchWhen'])}</p>
        </div>
      </div>
    </section>

    <h2 class="section-title">Feature &amp; Pricing Comparison</h2>
    <div class="compare-table-wrap" tabindex="0" role="region" aria-label="ClauseGuard vs {_esc(comp['name'])} feature comparison">
      <table class="compare-table">
        <thead>
          <tr><th scope="col">Dimension</th><th scope="col">ClauseGuard MCP</th><th scope="col">{_esc(comp['name'])}</th></tr>
        </thead>
        <tbody>
          {table_rows}
        </tbody>
      </table>
    </div>

    {_grader_section_html(slug, str(comp.get("defaultPreset", "predatory_msa")))}

    <h2 class="section-title">Frequently Asked Questions</h2>
    <div class="faq-list">{faq_html}</div>

    <h2 class="section-title">Explore Other Comparisons</h2>
    <div class="peer-links">
      {peers}
      <a class="peer-link" href="/compare">All Comparisons →</a>
    </div>
    {_footer_html(slug)}
  </main>
</body>
</html>"""


def render_compare_404_html(slug: str) -> str:
    """Render 404 HTML for unknown /compare/<slug> with noindex and NO canonical."""
    head = _head_html(
        title="Comparison Not Found — ClauseGuard",
        description="The requested ClauseGuard comparison guide was not found.",
        canonical_url=None,
        og_type="website",
        json_ld=None,
        noindex=True,
    )
    return f"""{head}
<body>
  {_header_html("hub")}
  <main class="shell">
    <section class="hero-card">
      <h1>Comparison Not Found</h1>
      <p class="lead">No comparison guide exists for <code>{_esc(slug)}</code>. Browse our active comparison guides or open the ClauseGuard Review Desk directly.</p>
      <div class="cta-row">
        <a class="cg-btn" href="/compare">View All Comparisons →</a>
        <a class="cg-btn secondary" href="/">Open Review Desk</a>
      </div>
    </section>
    {_footer_html("hub")}
  </main>
</body>
</html>"""
