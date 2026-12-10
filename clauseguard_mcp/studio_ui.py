"""Editorial-Greeting Legal Workbench UI for ClauseGuard MCP (Port 8792)."""

from __future__ import annotations

from clauseguard_mcp.studio_pages import (
    STUDIO_CLIENT_JS,
    render_privacy_html,
    render_terms_html,
)
from clauseguard_mcp.studio_styles import STUDIO_CSS

__all__ = ["render_studio_html", "render_privacy_html", "render_terms_html"]


def render_studio_html() -> str:
    """Return the Editorial-Greeting Legal Review Workbench HTML."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>ClauseGuard — Commercial Contract Redlines, Word (.docx) Track Changes &amp; MCP</title>
  <meta name="description" content="Compare MSAs, NDAs, and DPAs against commercial playbooks and export native Microsoft Word (.docx) Track Changes in your browser or Claude/ChatGPT MCP. 1 free review/mo, $49.99/mo Pro." />
  <link rel="canonical" href="https://clauseguard-mcp-production.up.railway.app/" />
  <meta property="og:title" content="ClauseGuard — Commercial Contract Redlines &amp; Word (.docx) Track Changes" />
  <meta property="og:description" content="Instant deterministic playbook redlines, native Word (.docx) Track Changes, draft diffs, and SOC 2/GDPR security questionnaires. Zero contract storage." />
  <meta property="og:type" content="website" />
  <meta name="twitter:card" content="summary" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="icon" type="image/png" href="/icon.png" />
  <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Instrument+Serif:wght@400&display=swap" rel="stylesheet">
  <style>
{STUDIO_CSS}
  </style>
</head>
<body>
  <!-- Template catalog keys: Predatory Enterprise MSA | Unbalanced Mutual NDA | GDPR Vendor DPA | SOC2 Security Questionnaire | Which agreement are we reviewing today? | http://localhost:8792/mcp -->
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div class="brand-mark" aria-hidden="true">
          <svg width="38" height="38" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
            <rect width="48" height="48" rx="11" fill="#09221F" stroke="#1B6E66" stroke-width="2"/>
            <path d="M24 6L38 10.5V24.5C38 33.5 32 39.5 24 43C16 39.5 10 33.5 10 24.5V10.5L24 6Z" fill="#134E4A" stroke="#5ED4C6" stroke-width="1.5"/>
            <rect x="14" y="11" width="20" height="24" rx="3" fill="#F8FAFC"/>
            <rect x="16.5" y="14" width="10" height="2" rx="1" fill="#0F172A"/>
            <rect x="16.5" y="18" width="15" height="4" rx="1.5" fill="#FEE2E2"/>
            <rect x="18" y="19.3" width="12" height="1.4" rx="0.7" fill="#DC2626"/>
            <rect x="16.5" y="23.5" width="15" height="4" rx="1.5" fill="#D1FAE5"/>
            <rect x="18" y="24.8" width="12" height="1.4" rx="0.7" fill="#059669"/>
            <rect x="16.5" y="29.5" width="11" height="1.6" rx="0.8" fill="#94A3B8"/>
            <circle cx="33.5" cy="33.5" r="6.5" fill="#10B981" stroke="#F8FAFC" stroke-width="1.5"/>
            <path d="M30.8 33.6L32.6 35.4L36.4 31.6" stroke="#FFFFFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div>
          <div class="brand-title">ClauseGuard MCP — Commercial Playbook Comparison &amp; Security Desk</div>
          <div class="brand-sub">Plain-English Playbook Checklist, Word Track Changes (.docx) &amp; Security Questionnaires (Informational Only — Not Legal Advice)</div>
        </div>
      </div>
      <div class="trust-strip">
        <span><strong>Confidentiality Guarantee:</strong> Zero training on your agreements</span>
        <a href="/compare">Comparisons</a>
        <a href="/about">About</a>
        <a href="/docs">Documentation</a>
        <a href="/privacy">Privacy Policy</a>
        <a href="/terms">Terms &amp; Disclaimer</a>
        <span id="planBadgeText" style="color:var(--accent);font-weight:600;">Complimentary Plan (1 Review / Month)</span>
        <a id="headerUpgradeLink" href="https://buy.stripe.com/5kQcN510r4JM4Ldg3gbbG00" target="_blank" rel="noopener" style="color:var(--accent);font-weight:600;">Upgrade ($49.99/mo) →</a>
      </div>
    </div>
  </header>

  <main class="shell">
    <section class="editorial-greeting-block">
      <h1 id="greetingHeadline">Good morning. Let's review your agreement.</h1>
      <p class="greeting-subline" id="contextualStepGreeting">
        Welcome to your Contract Review Desk. Select a sample agreement, upload a Microsoft Word (.docx) file, or customize your negotiation standard below.
      </p>
    </section>

    <section class="kpi-strip">
      <div class="kpi-tile">
        <div class="kpi-val" id="kpiInitialVal" style="color:var(--negative);">98/100</div>
        <div class="kpi-cap" id="kpiInitialCap">CRITICAL initial risk exposure — Initial Draft Risk</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val" id="kpiPostVal" style="color:var(--positive);">20/100</div>
        <div class="kpi-cap" id="kpiPostCap">5 of 5 revisions applied — After Your Redlines</div>
      </div>
      <div class="kpi-tile">
        <div class="kpi-val" id="kpiStandardVal" style="font-size:20px;">Balanced Buyer Standard</div>
        <div class="kpi-cap" id="kpiStandardCap">Enterprise_Master_Services_Agreement.docx</div>
      </div>
      <div class="kpi-tile">
        <button class="success-btn" style="width:100%;justify-content:center;padding:0.6rem;" onclick="downloadCustomizedDocx()">
          Download Word (.docx) with Track Changes
        </button>
        <div class="kpi-cap">Opens in Microsoft Word &amp; Google Docs</div>
      </div>
    </section>

    <div class="tabs">
      <button class="tab active" id="tabBtnAudit" onclick="switchTab('audit')">1. Review &amp; Redline Agreement</button>
      <button class="tab" id="tabBtnQuest" onclick="switchTab('quest')">2. Security Questionnaire Desk</button>
      <button class="tab" id="tabBtnDiff" onclick="switchTab('diff')">3. Compare Two Drafts</button>
    </div>

    <div class="workspace-stack">
      <!-- TAB 1: 3-STEP PROGRESSIVE CONTRACT REVIEW BAR -->
      <div id="panelAudit" class="panel">
        <div class="audit-top-grid">
          <div>
            <label for="playbookSelect" style="margin-top:0;"><span class="step-badge">Step 1</span>Pick Your Playbook (Negotiation Standard)</label>
            <select id="playbookSelect" onchange="runAuditTool()">
              <option value="founder_friendly">Balanced Buyer &amp; Founder Standard (12m Cap, 30d Notice, Keep IP)</option>
              <option value="saas_vendor">Software Provider Standard (Subscription Cap, Platform IP)</option>
              <option value="gdpr_dpa">Data Privacy Addendum Standard (30d Subprocessor Notice, 24h Incident)</option>
              <option value="hipaa_baa">Healthcare Privacy (BAA) Standard (Subcontractor Flow-Down)</option>
            </select>
          </div>
          <div style="display:flex;gap:0.55rem;flex-wrap:wrap;">
            <label for="docxFileInput" class="btn secondary" style="margin:0;cursor:pointer;">
              Upload .docx or .txt
              <input id="docxFileInput" type="file" accept=".docx,.txt" style="display:none;" onchange="handleFileUpload(this)" />
            </label>
            <button onclick="runAuditTool()" title="Shortcut: Cmd/Ctrl + Enter" style="font-weight:600;padding:0.58rem 1.2rem;">
              <span class="step-badge" style="background:#ffffff;color:var(--accent);margin-right:0.35rem;">Step 3</span>Check Contract &amp; Build Redlines <span style="opacity:0.82;font-weight:500;font-size:0.8rem;margin-left:0.25rem;">(⌘↵)</span>
            </button>
          </div>
        </div>

        <div style="margin-bottom:0.45rem;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
          <span style="font-size:0.86rem;font-weight:600;color:var(--text);"><span class="step-badge">Step 2</span>Choose a Sample Contract or Paste / Drop Yours</span>
          <span id="auditStatus" style="font-size:0.86rem;color:var(--accent);font-weight:600;"></span>
        </div>

        <div class="sample-list">
          <button class="sample-btn active-sample" id="sampleBtn_predatory_msa" onclick="loadSampleContract('predatory_msa')">
            <span class="s-badge">Loaded ✓</span>
            <span class="s-title">Enterprise Master Services Agreement</span>
            <span class="s-sub">Vendor software draft with 5 high-risk clauses</span>
          </button>
          <button class="sample-btn" id="sampleBtn_unbalanced_nda" onclick="loadSampleContract('unbalanced_nda')">
            <span class="s-badge">Loaded ✓</span>
            <span class="s-title">Mutual Non-Disclosure Agreement</span>
            <span class="s-sub">Confidentiality draft with IP &amp; hiring restrictions</span>
          </button>
          <button class="sample-btn" id="sampleBtn_gdpr_dpa" onclick="loadSampleContract('gdpr_dpa')">
            <span class="s-badge">Loaded ✓</span>
            <span class="s-title">Customer Data Processing Addendum</span>
            <span class="s-sub">Privacy addendum missing subprocessor notice</span>
          </button>
        </div>

        <div style="background:var(--raised);border-radius:12px;padding:0.75rem 0.9rem;border:1px solid var(--control);">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.45rem;flex-wrap:wrap;gap:0.5rem;">
            <span style="font-size:0.84rem;font-weight:600;color:var(--muted);">Agreement Text (Paste or edit directly below)</span>
            <div style="display:flex;align-items:center;gap:0.55rem;">
              <span id="inputStatsBadge" style="font-size:0.78rem;font-weight:600;background:var(--surface);color:var(--accent);padding:0.2rem 0.65rem;border-radius:999px;">0 words · 0 clauses</span>
              <button type="button" id="clearContractBtn" class="secondary" style="padding:0.22rem 0.65rem;font-size:0.78rem;background:var(--surface);" onclick="clearContractInput()">Clear Text</button>
            </div>
          </div>
          <textarea id="contractTextArea" oninput="updateInputStats()" onkeydown="if((event.metaKey||event.ctrlKey)&amp;&amp;event.key==='Enter'){{event.preventDefault();runAuditTool();}}" placeholder="Paste your commercial agreement, NDA, MSA, or DPA text here... (Press ⌘+Enter to check)" style="min-height:110px;border:none;padding:0.25rem 0;outline:none;"></textarea>
        </div>

        <details style="margin-top:0.65rem;">
          <summary style="cursor:pointer;font-size:0.84rem;font-weight:500;color:var(--muted);">Optional Word Export Settings (Filename &amp; Reviewer Name)</summary>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:0.5rem;">
            <div>
              <label for="contractNameInput">Exported Word Filename</label>
              <input id="contractNameInput" value="Enterprise_Master_Services_Agreement.docx" />
            </div>
            <div>
              <label for="reviewerNameInput">Reviewer Name in Word Track Changes</label>
              <input id="reviewerNameInput" value="ClauseGuard Document Comparison" />
            </div>
          </div>
        </details>
      </div>

      <!-- TAB 2: SECURITY QUESTIONNAIRE INPUT -->
      <div id="panelQuest" class="panel" style="display:none;">
        <h2>Customer Security Questionnaire Desk</h2>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:0.75rem;">
          <div>
            <label for="questCompanyInput">Organization Name</label>
            <input id="questCompanyInput" value="Our Organization" />
          </div>
          <div>
            <label for="questSlaInput">Security Incident Notification Window (Hours)</label>
            <input id="questSlaInput" type="number" value="24" />
          </div>
          <div>
            <label for="questSoc2Input">Independent Audit Status</label>
            <input id="questSoc2Input" value="Independent SOC 2 Type II examination completed annually with continuous control monitoring" />
          </div>
          <div>
            <label for="questEncInput">Data Encryption Standard</label>
            <input id="questEncInput" value="AES-256 encryption at rest with hardware-backed key management and automatic 90-day key rotation" />
          </div>
        </div>
        <label>Customer Security Questions (Click any question to edit)</label>
        <div id="questFriendlyList"></div>
        <textarea id="questItemsArea" style="display:none;"></textarea>
        <div style="margin-top:0.85rem;">
          <button onclick="runQuestionnaireTool()">Generate Security Questionnaire Responses</button>
        </div>
      </div>

      <!-- TAB 3: COMPARE DRAFTS INPUT -->
      <div id="panelDiff" class="panel" style="display:none;">
        <h2>Compare Two Agreement Drafts</h2>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
          <div><label for="versionAText">Your Initial Agreement Draft</label><textarea id="versionAText"></textarea></div>
          <div><label for="versionBText">Counterparty's Returned Markup</label><textarea id="versionBText"></textarea></div>
        </div>
        <div style="margin-top:0.85rem;">
          <button onclick="runCompareTool()">Compare Drafts &amp; Highlight Risk Shifts</button>
        </div>
      </div>

      <!-- LIVE REDLINE CO-PILOT & WORD TRACK CHANGES WORKSPACE -->
      <div class="panel" id="resultsCard">
        <div id="visualOutput">
          <p style="color:var(--muted);font-size:0.95rem;">Preparing your review workspace...</p>
        </div>
      </div>

      <!-- STICKY EXPORT ACTION BAR -->
      <div id="stickyExportBar" class="sticky-export-bar" style="display:none;">
        <div style="font-size:0.88rem;">
          <strong id="stickyBarTitle">Ready to Export Redlines</strong>
          <span id="stickyBarSub" style="color:#d4d4d0;margin-left:0.5rem;">Native Microsoft Word (.docx) Track Changes + Counterparty Email</span>
        </div>
        <div style="display:flex;gap:0.55rem;flex-wrap:wrap;">
          <button type="button" class="secondary" onclick="copyCounterpartyEmail()" style="background:rgba(255,255,255,0.14);color:#ffffff;">
            Copy Negotiation Email
          </button>
          <button type="button" class="success-btn" onclick="downloadCustomizedDocx()">
            Download Word (.docx) with Track Changes
          </button>
        </div>
      </div>

      <!-- MEMBERSHIP PLAN DRAWER -->
      <details class="assistant-drawer">
        <summary>Membership Plan &amp; Review Quota (Complimentary vs. Professional $49.99)</summary>
        <div class="drawer-grid">
          <div>
            <label for="clientIdInput">Your Workspace Name</label>
            <input id="clientIdInput" value="general-counsel-desk" />
          </div>
          <div>
            <label for="apiKeyInput">Professional Plan Access Key</label>
            <input id="apiKeyInput" placeholder="Enter key or upgrade via Stripe" />
          </div>
          <div style="display:flex;gap:0.55rem;flex-wrap:wrap;align-items:center;">
            <button class="secondary" onclick="applyManualKey()">Apply Access Key</button>
            <a id="drawerUpgradeLink" href="https://buy.stripe.com/5kQcN510r4JM4Ldg3gbbG00" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;padding:0.55rem 1rem;border-radius:10px;background:var(--accent);color:#ffffff;font-weight:600;text-decoration:none;font-size:0.88rem;">Upgrade via Stripe ($49.99) →</a>
          </div>
        </div>
      </details>

      <footer class="legal-footer">
        <p>ClauseGuard provides automated commercial contract analysis and redline drafting, not formal legal representation or an attorney-client relationship.</p>
        <div class="legal-footer-links">
          <a href="/compare">Compare Alternatives</a>
          <a href="/about">About</a>
          <a href="/docs">Documentation</a>
          <a href="/privacy">Privacy Policy</a>
          <a href="/terms">Terms &amp; Disclaimer</a>
        </div>
      </footer>
    </div>
  </main>

  <div id="studioToast" class="studio-toast" role="status" aria-live="polite"></div>
  <script src="/static/compare_attribution.js" defer></script>
  <script>{STUDIO_CLIENT_JS}</script>
</body>
</html>"""
