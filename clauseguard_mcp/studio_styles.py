"""Extracted CSS and SVG favicon assets for ClauseGuard Web Desk (<500L)."""

from __future__ import annotations

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">'
    '<rect width="48" height="48" rx="11" fill="#09221F" stroke="#1B6E66" stroke-width="2"/>'
    '<path d="M24 6L38 10.5V24.5C38 33.5 32 39.5 24 43C16 39.5 10 33.5 10 24.5V10.5L24 6Z" fill="#134E4A" stroke="#5ED4C6" stroke-width="1.5"/>'
    '<rect x="14" y="11" width="20" height="24" rx="3" fill="#F8FAFC"/>'
    '<rect x="16.5" y="14" width="10" height="2" rx="1" fill="#0F172A"/>'
    '<rect x="16.5" y="18" width="15" height="4" rx="1.5" fill="#FEE2E2"/>'
    '<rect x="18" y="19.3" width="12" height="1.4" rx="0.7" fill="#DC2626"/>'
    '<rect x="16.5" y="23.5" width="15" height="4" rx="1.5" fill="#D1FAE5"/>'
    '<rect x="18" y="24.8" width="12" height="1.4" rx="0.7" fill="#059669"/>'
    '<circle cx="33.5" cy="33.5" r="6.5" fill="#10B981" stroke="#F8FAFC" stroke-width="1.5"/>'
    '<path d="M30.8 33.6L32.6 35.4L36.4 31.6" stroke="#FFFFFF" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)

STUDIO_CSS = """    :root {
      --ground: #ffffff;
      --surface: #f9f9f9;
      --raised: #ffffff;
      --control: #e5e5e2;
      --text: #1f201d;
      --muted: #52524e;
      --accent: #1b6e66;
      --positive: #2e7d32;
      --negative: #b42318;
      --warning: #92400e;
      --pill-positive-bg: #dcfae5; --pill-positive-ink: #04250e;
      --pill-negative-bg: #fdecea; --pill-negative-ink: #7a1d14;
      --pill-warning-bg: #fffbeb; --pill-warning-ink: #92400e;
      --font: 'Instrument Sans', system-ui, -apple-system, sans-serif;
      --serif: 'Instrument Serif', Georgia, serif;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: var(--font);
      font-size: 16px;
      background: var(--ground);
      color: var(--text);
      line-height: 1.55;
      font-variant-numeric: tabular-nums;
      min-height: 100vh;
    }
    header.topbar {
      background: var(--surface);
      padding: 0.85rem 2rem;
    }
    .topbar-inner {
      max-width: 1140px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
    }
    .brand { display: flex; align-items: center; gap: 0.75rem; }
    .brand-mark {
      width: 38px; height: 38px; border-radius: 10px;
      display: flex; align-items: center; justify-content: center;
      flex-shrink: 0;
    }
    .brand-title { font-size: 1rem; font-weight: 600; color: var(--text); }
    .brand-sub { font-size: 0.85rem; color: var(--muted); }
    .trust-strip {
      display: flex; align-items: center; gap: 0.5rem 1rem; flex-wrap: wrap; font-size: 0.86rem; color: var(--muted);
    }
    .trust-strip a { color: var(--accent); text-decoration: none; font-weight: 500; min-height: 36px; display: inline-flex; align-items: center; }
    .trust-strip a:hover { text-decoration: underline; }

    .shell {
      max-width: 1140px;
      margin: 0 auto;
      padding: 2rem 2rem 4rem;
    }
    .editorial-greeting-block {
      margin-bottom: 1.35rem;
    }
    .editorial-greeting-block h1 {
      font-family: var(--serif);
      font-size: 30px;
      font-weight: 400;
      letter-spacing: -0.01em;
      line-height: 1.15;
      color: var(--text);
      margin-bottom: 0.35rem;
    }
    @media (max-width: 640px) {
      .editorial-greeting-block h1 { font-size: 24px; }
      .shell { padding: 1.25rem 1rem 3rem; }
      header.topbar { padding: 0.75rem 1rem; }
      .kpi-strip { grid-template-columns: minmax(0, 1fr); }
      .redline-header { flex-wrap: wrap; }
      .market-norm-pill, .sev-pill { white-space: normal; max-width: 100%; }
      .audit-top-grid, .drawer-grid { grid-template-columns: minmax(0, 1fr) !important; }
    }
    .kpi-tile { min-width: 0; overflow-wrap: anywhere; }
    .audit-top-grid { display:grid;grid-template-columns:1.25fr auto;gap:14px;align-items:end;margin-bottom:0.95rem; }
    .drawer-grid { display:grid;grid-template-columns:minmax(220px,1fr) minmax(260px,1.3fr) auto;gap:14px;align-items:end;margin-top:0.75rem; }
    @media (max-width: 820px) {
      .audit-top-grid, .drawer-grid { grid-template-columns: minmax(0, 1fr); }
    }
    .greeting-subline {
      font-size: 0.96rem;
      color: var(--text);
      max-width: 64ch;
    }
    .greeting-callout {
      background: var(--raised);
      border-left: 3px solid var(--accent);
      padding: 0.9rem 1.1rem;
      border-radius: 16px;
      font-size: 0.95rem;
      margin-bottom: 1rem;
    }

    .kpi-strip {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 16px;
      align-items: start;
      margin-bottom: 1.25rem;
    }
    @media (max-width: 960px) { .kpi-strip { grid-template-columns: repeat(2, 1fr); } }
    .kpi-tile {
      background: var(--surface);
      border-radius: 16px;
      padding: 16px 18px;
    }
    .kpi-val { font-size: 28px; font-weight: 400; font-variant-numeric: tabular-nums; color: var(--text); line-height: 1.15; }
    .kpi-cap { font-size: 0.85rem; color: var(--muted); margin-top: 0.3rem; }

    .workspace-stack {
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    .panel {
      background: var(--surface);
      border-radius: 16px;
      padding: 20px;
    }
    .panel h2 {
      font-size: 1rem;
      font-weight: 600;
      color: var(--text);
      margin-bottom: 0.65rem;
    }
    .sample-list {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      align-items: start;
      margin-bottom: 0.85rem;
    }
    @media (max-width: 820px) { .sample-list { grid-template-columns: 1fr; } }
    .sample-btn {
      width: 100%;
      text-align: left;
      background: var(--raised);
      border: 1.5px solid transparent;
      border-radius: 10px;
      padding: 0.7rem 0.9rem;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 0.15rem;
      color: var(--text);
      position: relative;
      transition: all 0.15s ease;
    }
    .sample-btn:hover {
      background: #eef6f5;
      border-color: #b7dad6;
    }
    .sample-btn.active-sample {
      background: #e8f3f1;
      border-color: var(--accent);
      box-shadow: 0 2px 8px rgba(27, 110, 102, 0.08);
    }
    .sample-btn .s-badge {
      display: none;
      font-size: 0.72rem;
      font-weight: 600;
      color: var(--accent);
      background: #d1ece8;
      padding: 0.12rem 0.5rem;
      border-radius: 999px;
      align-self: flex-start;
      margin-bottom: 0.15rem;
    }
    .sample-btn.active-sample .s-badge { display: inline-block; }
    .sample-btn .s-title { font-size: 0.9rem; font-weight: 600; color: var(--text); }
    .sample-btn .s-sub { font-size: 0.84rem; color: var(--muted); }
    .step-badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      background: var(--accent);
      color: #ffffff;
      font-size: 0.76rem;
      font-weight: 600;
      padding: 0.15rem 0.55rem;
      border-radius: 999px;
      margin-right: 0.4rem;
    }
    .sticky-export-bar {
      position: sticky;
      bottom: 14px;
      z-index: 40;
      background: rgba(31, 32, 29, 0.95);
      backdrop-filter: blur(10px);
      color: #ffffff;
      border-radius: 16px;
      padding: 0.75rem 1.15rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.75rem;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
      margin-top: 0.5rem;
    }
    .studio-toast {
      position: fixed;
      bottom: 78px;
      right: 24px;
      z-index: 99;
      background: #0f3d38;
      color: #ffffff;
      padding: 0.65rem 1.1rem;
      border-radius: 999px;
      font-size: 0.88rem;
      font-weight: 600;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
      opacity: 0;
      pointer-events: none;
      transform: translateY(8px);
      transition: opacity 0.18s ease, transform 0.18s ease;
    }
    .studio-toast.show {
      opacity: 1;
      transform: translateY(0);
    }
    .redline-card.highlight-pulse {
      outline: 2.5px solid var(--accent);
      box-shadow: 0 0 0 5px rgba(27, 110, 102, 0.15);
      transition: box-shadow 0.25s ease, outline 0.25s ease;
    }

    button, .btn {
      background: var(--accent);
      color: #ffffff;
      border: none;
      padding: 0.52rem 1rem;
      border-radius: 999px;
      font-family: var(--font);
      font-size: 0.88rem;
      font-weight: 500;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      gap: 0.4rem;
    }
    button:hover, .btn:hover { background: #145750; }
    button.secondary, .btn.secondary {
      background: var(--raised);
      color: var(--text);
    }
    button.secondary:hover, .btn.secondary:hover { background: #e8f3f1; }
    button.success-btn, .btn.success-btn { background: var(--positive); color: #ffffff; }
    button.success-btn:hover, .btn.success-btn:hover { background: #215e25; }

    .tabs { display: flex; gap: 8px; margin-bottom: 14px; flex-wrap: wrap; }
    .tab {
      background: var(--surface);
      color: var(--muted);
      padding: 0.52rem 1.05rem;
      border-radius: 999px;
      font-weight: 500;
      font-size: 0.9rem;
    }
    .tab.active {
      background: var(--text);
      color: #ffffff;
    }

    label { display: block; font-size: 0.86rem; font-weight: 500; color: var(--text); margin: 0.55rem 0 0.25rem; }
    select, input, textarea {
      width: 100%;
      background: var(--raised);
      border: 1px solid var(--control);
      color: var(--text);
      padding: 0.55rem 0.75rem;
      border-radius: 8px;
      font-family: var(--font);
      font-size: 0.9rem;
    }
    textarea { min-height: 120px; resize: vertical; line-height: 1.5; }

    .controls-row {
      display: grid;
      grid-template-columns: 1.3fr 1fr 1fr auto;
      gap: 12px;
      align-items: end;
    }
    @media (max-width: 900px) { .controls-row { grid-template-columns: 1fr; } }

    .redline-card {
      background: var(--raised);
      border-radius: 16px;
      padding: 1.15rem 1.25rem;
      margin-bottom: 12px;
    }
    .redline-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 0.75rem;
      margin-bottom: 0.55rem;
    }
    .sev-pill {
      font-size: 0.82rem;
      padding: 0.22rem 0.7rem;
      border-radius: 999px;
      font-weight: 600;
      white-space: nowrap;
    }
    .sev-CRITICAL, .sev-HIGH { background: var(--pill-negative-bg); color: var(--pill-negative-ink); }
    .sev-MODERATE { background: var(--pill-warning-bg); color: var(--pill-warning-ink); }
    .sev-LOW, .sev-NONE { background: var(--pill-positive-bg); color: var(--pill-positive-ink); }

    .diff-label {
      font-size: 0.84rem;
      font-weight: 600;
      color: var(--muted);
      margin-top: 0.45rem;
    }
    del.w-del {
      display: block;
      background: var(--pill-negative-bg);
      color: var(--pill-negative-ink);
      padding: 0.65rem 0.85rem;
      border-left: 3px solid var(--negative);
      border-radius: 8px;
      margin: 0.25rem 0 0.55rem;
      text-decoration: line-through;
      font-size: 0.92rem;
      max-width: 65ch;
    }
    ins.w-ins {
      display: block;
      background: var(--pill-positive-bg);
      color: var(--pill-positive-ink);
      padding: 0.65rem 0.85rem;
      border-left: 3px solid var(--positive);
      border-radius: 8px;
      margin: 0.25rem 0 0.55rem;
      text-decoration: none;
      font-size: 0.92rem;
      max-width: 65ch;
    }
    .rationale { font-size: 0.88rem; color: var(--muted); margin-top: 0.45rem; max-width: 65ch; }
    .decision-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem;
      margin-top: 0.75rem;
    }
    .chip-btn {
      background: var(--surface);
      color: var(--text);
      padding: 0.4rem 0.8rem;
      border-radius: 999px;
      font-size: 0.84rem;
      font-weight: 500;
    }
    .chip-btn.active-chip {
      background: var(--accent);
      color: #ffffff;
    }
    details.assistant-drawer {
      background: var(--surface);
      border-radius: 16px;
      padding: 1rem 1.25rem;
    }
    details.assistant-drawer summary {
      cursor: pointer;
      font-weight: 600;
      font-size: 0.92rem;
      color: var(--text);
    }
    pre.json-box {
      background: var(--raised);
      border-radius: 8px;
      padding: 0.85rem;
      font-family: var(--font);
      font-size: 0.84rem;
      color: var(--text);
      overflow-x: auto;
      max-height: 220px;
      margin-top: 0.75rem;
    }
    .market-norm-pill {
      font-size: 0.78rem;
      padding: 0.2rem 0.65rem;
      border-radius: 999px;
      font-weight: 600;
      background: #e8f3f1;
      color: var(--accent);
      white-space: nowrap;
    }
    .legal-footer {
      text-align: center;
      font-size: 0.82rem;
      color: var(--muted);
      padding: 1.1rem 0 0.5rem;
      border-top: 1px solid var(--control);
      margin-top: 0.75rem;
    }
    .legal-footer-links {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 0.5rem 1rem;
      margin-top: 0.45rem;
    }
    .legal-footer-links a { color: var(--accent); text-decoration: none; font-weight: 500; }
    .legal-footer-links a:hover { text-decoration: underline; }
    @media print {
      .topbar, .tabs, #panelAudit, #panelQuest, #panelDiff, #stickyExportBar, .assistant-drawer, .decision-bar, .studio-toast, #copyEmailBtn {
        display: none !important;
      }
      body, .panel, .redline-card, .kpi-tile {
        background: #ffffff !important;
        box-shadow: none !important;
      }
      .shell {
        max-width: 100% !important;
        padding: 0 !important;
      }
    }"""
