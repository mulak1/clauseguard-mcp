"""Core Web Desk JS helpers, initialization, quota/key management, and audit action."""

from __future__ import annotations

STUDIO_CLIENT_CORE_JS = """
let SAMPLE_DATA = null;
let CURRENT_AUDIT = null;
let CLAUSE_DECISIONS = {};
let ACTIVE_FILTER = 'all';

function _cgRef() {
  if (window.__CG_ATTRIBUTION && typeof window.__CG_ATTRIBUTION.resolveAttributionRef === 'function') {
    return window.__CG_ATTRIBUTION.resolveAttributionRef();
  }
  const params = new URLSearchParams(window.location.search || '');
  const raw = (params.get('ref') || '').trim();
  if (/^[a-zA-Z0-9_-]{1,64}$/.test(raw)) return raw;
  try {
    const stored = JSON.parse(localStorage.getItem('clauseguard_compare_ref_v1') || 'null');
    if (stored && /^[a-zA-Z0-9_-]{1,64}$/.test(String(stored.slug || '').trim())) {
      return 'compare-' + String(stored.slug).trim();
    }
  } catch (_err) {}
  return 'direct';
}

function _cgStripeUrl(baseHref) {
  if (window.__CG_ATTRIBUTION && typeof window.__CG_ATTRIBUTION.buildStripeUpgradeUrl === 'function') {
    return window.__CG_ATTRIBUTION.buildStripeUpgradeUrl(baseHref);
  }
  const ref = _cgRef();
  if (!ref || ref === 'direct') return baseHref;
  try {
    const u = new URL(baseHref);
    u.searchParams.set('client_reference_id', ref);
    return u.toString();
  } catch (_err) {
    return baseHref;
  }
}

function dom(tag, props, ...children) {
  const node = document.createElement(tag);
  if (props) {
    Object.entries(props).forEach(([k, v]) => {
      if (v === undefined || v === null) return;
      if (k === 'className') node.className = v;
      else if (k === 'value') node.value = v;
      else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
      else if (k.toLowerCase().startsWith('on')) return;
      else if (k.toLowerCase() === 'href' && !/^(https?:|\\/|#)/i.test(String(v))) return;
      else node.setAttribute(k, String(v));
    });
  }
  children.flat().forEach(ch => {
    if (ch === undefined || ch === null || ch === false) return;
    node.appendChild(typeof ch === 'string' || typeof ch === 'number' ? document.createTextNode(String(ch)) : ch);
  });
  return node;
}

function setTimeGreeting() {
  const hr = new Date().getHours();
  const period = hr < 12 ? 'Good morning' : (hr < 18 ? 'Good afternoon' : 'Good evening');
  const el = document.getElementById('greetingHeadline');
  if (el) el.textContent = `${period}. Let's compare your agreement against your playbook.`;
}

function getOrCreateWebClientId() {
  try {
    const existing = localStorage.getItem('cg_web_client_id');
    if (existing && existing.startsWith('cg_web_')) return existing;
    const rand = (typeof crypto !== 'undefined' && crypto.randomUUID)
      ? crypto.randomUUID().replace(/-/g, '').slice(0, 16)
      : Math.random().toString(36).slice(2, 14);
    const created = `cg_web_${rand}`;
    localStorage.setItem('cg_web_client_id', created);
    return created;
  } catch {
    return `cg_web_${Math.random().toString(36).slice(2, 14)}`;
  }
}

async function initStudio() {
  setTimeGreeting();
  const cidInput = document.getElementById('clientIdInput');
  if (cidInput && (!cidInput.value || cidInput.value === 'general-counsel-desk')) {
    cidInput.value = getOrCreateWebClientId();
  }
  if (window.__CG_ATTRIBUTION && typeof window.__CG_ATTRIBUTION.applyStudioAttribution === 'function') {
    window.__CG_ATTRIBUTION.applyStudioAttribution();
  }
  let savedKey = '';
  try { savedKey = localStorage.getItem('cg_pro_key') || ''; } catch {}
  if (savedKey) {
    document.getElementById('apiKeyInput').value = savedKey;
    await verifyAndApplyKey(savedKey);
  }
  const r = await fetch('/api/samples');
  SAMPLE_DATA = await r.json();
  renderQuestionnaireCards(SAMPLE_DATA.questionnaire);
  document.getElementById('questItemsArea').value = JSON.stringify(SAMPLE_DATA.questionnaire, null, 2);
  document.getElementById('versionAText').value = SAMPLE_DATA.diff_versions.version_a_text;
  document.getElementById('versionBText').value = SAMPLE_DATA.diff_versions.version_b_text;
  await loadSampleContract('predatory_msa');
}

function renderQuestionnaireCards(items) {
  const box = document.getElementById('questFriendlyList');
  if (!box) return;
  const rows = items.map((it, i) => dom('div', {
    style: 'display:flex;gap:0.65rem;align-items:center;padding:0.55rem 0.75rem;background:#ffffff;border-radius:12px;margin-bottom:0.45rem;'
  },
    dom('span', { style: 'font-size:0.84rem;font-weight:600;color:var(--accent);min-width:64px;' }, it.id),
    dom('input', {
      type: 'text',
      value: it.question,
      'aria-label': `Security question ${it.id}`,
      style: 'background:transparent;padding:0.25rem;font-size:0.92rem;width:100%;',
      onChange: (e) => updateQuestItem(i, e.target.value)
    })
  ));
  box.replaceChildren(...rows);
}

function updateQuestItem(idx, newVal) {
  const arr = JSON.parse(document.getElementById('questItemsArea').value);
  if (arr[idx]) {
    arr[idx].question = newVal;
    document.getElementById('questItemsArea').value = JSON.stringify(arr, null, 2);
  }
}

function switchTab(tab) {
  ['audit', 'quest', 'diff'].forEach(t => {
    const cap = t.charAt(0).toUpperCase() + t.slice(1);
    document.getElementById('panel' + cap).style.display = (t === tab) ? 'block' : 'none';
    document.getElementById('tabBtn' + cap).classList.toggle('active', t === tab);
  });
  const stickyBar = document.getElementById('stickyExportBar');
  if (stickyBar) stickyBar.style.display = (tab === 'audit' && CURRENT_AUDIT) ? 'flex' : 'none';
  const greetSub = document.getElementById('contextualStepGreeting');
  if (tab === 'audit') {
    greetSub.textContent = 'Welcome to your Commercial Playbook Comparison Desk. Follow the 3 steps below: pick your playbook, choose a sample or paste your contract, and build your tracked redlines.';
    if (CURRENT_AUDIT) renderAuditWorkspace();
  } else if (tab === 'quest') {
    greetSub.textContent = 'Welcome to the Security & Privacy Questionnaire Desk. Customize your organization profile and generate clear, audit-ready answers in one click.';
    runQuestionnaireTool();
  } else {
    greetSub.textContent = 'Welcome to the Draft Comparison Desk. Compare your initial agreement against the other side\\'s returned markup to see which changes shift commercial exposure.';
    runCompareTool();
  }
}

function copyMcpUrl() {
  navigator.clipboard.writeText(`${window.location.origin}/mcp`);
  const btn = document.getElementById('copyMcpBtn');
  if (btn) { btn.textContent = 'Copied URL'; setTimeout(() => { btn.textContent = 'Copy Assistant URL'; }, 2000); }
}

async function verifyAndApplyKey(val) {
  const clean = (val || '').trim();
  if (!clean) {
    clearProKey();
    return false;
  }
  const r = await fetch('/api/quota', { headers: { 'X-ClauseGuard-Key': clean } });
  const d = await r.json();
  if (r.ok && d.tier === 'pro') {
    localStorage.setItem('cg_pro_key', clean);
    document.getElementById('planBadgeText').textContent = '✓ Professional Plan Active ($49.99)';
    const hLink = document.getElementById('headerUpgradeLink');
    if (hLink) hLink.style.display = 'none';
    const dLink = document.getElementById('drawerUpgradeLink');
    if (dLink) dLink.style.display = 'none';
    return true;
  }
  clearProKey();
  return false;
}

async function applyManualKey() {
  const val = document.getElementById('apiKeyInput').value.trim();
  const ok = await verifyAndApplyKey(val);
  if (ok) {
    runAuditTool();
  } else {
    showToast('Invalid or unverified Pro API key');
  }
}

function clearProKey() {
  localStorage.removeItem('cg_pro_key');
  localStorage.removeItem('cg_pro_active');
  document.getElementById('apiKeyInput').value = '';
  document.getElementById('planBadgeText').textContent = 'Complimentary Plan (1 Review / Month)';
  const hLink = document.getElementById('headerUpgradeLink');
  if (hLink) hLink.style.display = 'inline';
  const dLink = document.getElementById('drawerUpgradeLink');
  if (dLink) dLink.style.display = 'inline-flex';
}

async function handleFileUpload(inputEl) {
  const file = inputEl.files && inputEl.files[0];
  if (!file) return;
  document.getElementById('contractNameInput').value = file.name.endsWith('.docx') ? file.name : (file.name + '.docx');
  const statusEl = document.getElementById('auditStatus');
  if (file.name.endsWith('.docx')) {
    statusEl.textContent = `Reading ${file.name}...`;
    const buf = await file.arrayBuffer();
    const bytes = new Uint8Array(buf);
    let binary = '';
    for (let i = 0; i < bytes.byteLength; i++) binary += String.fromCharCode(bytes[i]);
    const b64 = btoa(binary);
    const r = await fetch('/api/extract-docx', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ docx_base64: b64 })
    });
    const d = await r.json();
    if (r.ok && d.text) {
      document.getElementById('contractTextArea').value = d.text;
      updateInputStats();
      statusEl.textContent = `Loaded ${file.name}. Running comparison...`;
      await runAuditTool();
    } else {
      statusEl.textContent = d.error || 'Could not read .docx file.';
    }
  } else {
    const text = await file.text();
    document.getElementById('contractTextArea').value = text;
    updateInputStats();
    await runAuditTool();
  }
}

let NEXT_RISK_CURSOR = 0;

function showToast(msg) {
  const el = document.getElementById('studioToast');
  if (!el) return;
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(window.__cgToastTimer);
  window.__cgToastTimer = setTimeout(() => el.classList.remove('show'), 2600);
}

function updateInputStats() {
  const ta = document.getElementById('contractTextArea');
  const badge = document.getElementById('inputStatsBadge');
  const clearBtn = document.getElementById('clearContractBtn');
  if (!ta || !badge) return;
  const raw = ta.value.trim();
  const words = raw ? raw.split(/\\s+/).length : 0;
  const clauses = raw ? Math.max(1, raw.split(/\\n\\s*\\n|(?:^|\\n)\\s*(?:\\d+\\.|Section\\s+\\d+)/i).filter(Boolean).length) : 0;
  badge.textContent = `${words} word${words === 1 ? '' : 's'} · ~${clauses} clause${clauses === 1 ? '' : 's'}`;
  if (clearBtn) clearBtn.style.display = words > 0 ? 'inline-flex' : 'none';
}

function clearContractInput() {
  const ta = document.getElementById('contractTextArea');
  if (!ta) return;
  ta.value = '';
  document.querySelectorAll('.sample-btn').forEach(b => b.classList.remove('active-sample'));
  updateInputStats();
  ta.focus();
  showToast('✓ Cleared contract text — paste or drop your agreement');
}

async function loadSampleContract(key) {
  switchTab('audit');
  if (!SAMPLE_DATA) return;
  const item = SAMPLE_DATA.contracts[key];
  document.getElementById('contractTextArea').value = item.text;
  document.getElementById('playbookSelect').value = item.playbook;
  document.getElementById('contractNameInput').value = item.name;
  document.querySelectorAll('.sample-btn').forEach(b => b.classList.remove('active-sample'));
  const activeBtn = document.getElementById('sampleBtn_' + key);
  if (activeBtn) activeBtn.classList.add('active-sample');
  updateInputStats();
  await runAuditTool();
}

function loadQuestionnaireSample() { switchTab('quest'); }
function loadDiffSample() { switchTab('diff'); }

async function runAuditTool() {
  const statusEl = document.getElementById('auditStatus');
  statusEl.textContent = 'Comparing clauses...';
  const headers = {
    'Content-Type': 'application/json',
    'X-Client-Id': document.getElementById('clientIdInput').value || 'workspace-guest',
    'X-ClauseGuard-Ref': _cgRef()
  };
  const apiKey = document.getElementById('apiKeyInput').value.trim();
  if (apiKey) headers['X-ClauseGuard-Key'] = apiKey;

  const body = {
    contract_text: document.getElementById('contractTextArea').value,
    playbook: document.getElementById('playbookSelect').value,
    contract_name: document.getElementById('contractNameInput').value,
    author: document.getElementById('reviewerNameInput').value || 'ClauseGuard Document Comparison'
  };

  const resp = await fetch('/api/audit', { method: 'POST', headers, body: JSON.stringify(body) });
  const data = await resp.json();
  const mcpBox = document.getElementById('mcpJsonBox');
  if (mcpBox) mcpBox.textContent = JSON.stringify(data, null, 2);
  statusEl.textContent = '';

  if (!resp.ok) {
    const out = document.getElementById('visualOutput');
    const isQuota = resp.status === 402 || data.code === 'FREE_QUOTA_EXCEEDED';
    out.replaceChildren(
      dom('div', { className: 'redline-card', style: 'background:var(--pill-negative-bg);' },
        dom('div', { className: 'redline-header' },
          dom('span', { style: 'color:var(--pill-negative-ink);font-weight:600;' },
            isQuota ? 'Complimentary Review Limit Reached' : 'Unable to Review Agreement')
        ),
        dom('p', { style: 'font-size:0.95rem;color:var(--text);margin-bottom:0.75rem;' }, data.error || 'Please check your agreement text and try again.'),
        isQuota ? dom('div', { style: 'display:flex;gap:0.65rem;flex-wrap:wrap;align-items:center;' },
          dom('a', {
            href: _cgStripeUrl('https://buy.stripe.com/3cI7sL5hz4JVccl4k2fAc00'),
            target: '_blank',
            rel: 'noopener',
            style: 'display:inline-flex;align-items:center;padding:0.55rem 1.05rem;border-radius:10px;background:var(--accent);color:#ffffff;font-weight:600;text-decoration:none;font-size:0.9rem;'
          }, 'Upgrade to Professional Plan ($49.99 via Stripe) →')
        ) : null
      )
    );
    return;
  }

  CURRENT_AUDIT = data.audit;
  CLAUSE_DECISIONS = {};
  CURRENT_AUDIT.findings.forEach(f => {
    CLAUSE_DECISIONS[f.clause_id] = { mode: 'standard', customText: f.proposed_redline };
  });
  NEXT_RISK_CURSOR = 0;
  renderAuditWorkspace(data.quota);
}
"""
