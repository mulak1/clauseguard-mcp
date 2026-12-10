(function () {
  'use strict';

  const PLAYBOOK_LABELS = {
    founder_friendly: 'Balanced Buyer & Founder Standard',
    saas_vendor: 'Software Provider Commercial Standard',
    gdpr_dpa: 'Data Privacy & Subprocessor Standard',
    hipaa_baa: 'Healthcare Privacy (BAA) Standard'
  };

  const PRESETS = {
    predatory_msa: {
      label: 'Uncapped Indemnity & Liability',
      playbook: 'founder_friendly',
      text: [
        'MASTER SERVICES AGREEMENT',
        '',
        "1. LIMITATION OF LIABILITY. Customer's liability shall be uncapped and unlimited for any and all claims arising under this Agreement, whereas Vendor's total liability is capped at $500.",
        '',
        '2. INDEMNIFICATION. Customer shall indemnify, defend, and hold harmless Vendor from any and all claims unilaterally without reciprocal obligation.',
        '',
        '3. TERM AND RENEWAL. This Agreement shall automatically renew for successive 3-year terms unless Customer provides written notice at least 120 days prior to expiration.',
        '',
        '4. INTELLECTUAL PROPERTY. Customer hereby irrevocably assigns all right, title, and interest in all Customer pre-existing IP and background technology to Vendor upon upload.',
        '',
        '5. NON-SOLICITATION. Customer shall not solicit or hire any employee or former contractor of Vendor anywhere in the world for a period of 5 years.'
      ].join('\n')
    },
    supercap_renewal: {
      label: 'Super-Cap & 120d Auto-Renewal',
      playbook: 'founder_friendly',
      text: [
        'ENTERPRISE SUBSCRIPTION AGREEMENT',
        '',
        "1. LIMITATION OF LIABILITY. Customer's liability shall be uncapped and unlimited for breaches of confidentiality, while Vendor's total aggregate liability shall not exceed $1,000.",
        '',
        '2. RENEWAL. This Agreement shall automatically renew for successive 3-year terms unless Customer delivers written notice at least 120 days prior to expiration.',
        '',
        '3. INDEMNIFICATION. Customer shall unilaterally indemnify Vendor against any and all third-party claims without reciprocal obligation.'
      ].join('\n')
    },
    gdpr_dpa: {
      label: 'Silent Subprocessor & 30d Breach',
      playbook: 'gdpr_dpa',
      text: [
        'DATA PROCESSING ADDENDUM',
        '',
        '1. SUBPROCESSORS. Processor may engage any new subprocessors without prior notice or consent from Controller.',
        '',
        '2. PERSONAL DATA BREACH. In the event of a Personal Data Breach, Processor shall notify Controller within 30 days.',
        '',
        "3. LIABILITY. Customer's liability shall be uncapped and unlimited under this Data Processing Addendum."
      ].join('\n')
    },
    balanced_msa: {
      label: 'Balanced MSA Standard',
      playbook: 'founder_friendly',
      text: [
        'BALANCED COMMERCIAL SERVICES AGREEMENT',
        '',
        '1. LIMITATION OF LIABILITY. Neither party shall have aggregate liability exceeding twelve (12) months of fees paid under this Agreement.',
        '',
        '2. TERMINATION FOR CAUSE. Either party may terminate for material breach upon thirty (30) days written notice and cure period.',
        '',
        '3. FORCE MAJEURE. Neither party shall be liable for delays caused by events beyond its reasonable control.'
      ].join('\n')
    }
  };

  const CLAUSE_RULES = [
    {
      category: 'uncapped_liability',
      title: 'Unlimited Financial Liability Exposure',
      severity: 'CRITICAL',
      basePoints: 26,
      ref: 'Standard §1.1 — Mutual 12-Month Fee Cap',
      patterns: [
        /liability\s+shall\s+be\s+uncapped/i,
        /unlimited\s+liability/i,
        /uncapped\s+and\s+unlimited/i,
        /liable\s+for\s+all\s+direct,\s+indirect,\s+consequential/i
      ],
      talkingPoint: 'Replace uncapped liability with a mutual 12-month fees paid aggregate cap and exclude indirect/consequential damages.'
    },
    {
      category: 'unilateral_indemnification',
      title: 'One-Sided Legal Defense Obligation',
      severity: 'HIGH',
      basePoints: 20,
      ref: 'Standard §2.3 — Mutual Third-Party Defense',
      patterns: [
        /indemnify,\s*defend,\s*and\s+hold\s+harmless\s+vendor[\s\S]{0,80}unilaterally/i,
        /customer\s+shall\s+unilaterally\s+indemnify/i,
        /without\s+reciprocal\s+obligation/i,
        /indemnify\s+disclosing\s+party\s+against\s+any\s+and\s+all\s+losses\s+whatsoever/i
      ],
      talkingPoint: 'Make third-party IP infringement and gross negligence indemnification mutual with prompt written notice.'
    },
    {
      category: 'sneaky_auto_renewal',
      title: 'Multi-Year Lock-In & Early Cancellation Deadline',
      severity: 'HIGH',
      basePoints: 16,
      ref: 'Standard §3.2 — Annual Renewal & 30-Day Notice',
      patterns: [
        /automatically\s+renew\s+for\s+(?:successive\s+)?[2-5]-year/i,
        /(?:90|120|180)\s+days\s+prior(?:\s+written)?\s+notice/i,
        /auto-renew\s+with\s+a\s+mandatory\s+15%\s+annual\s+uplift/i
      ],
      talkingPoint: 'Narrow renewals to 12-month terms with a 30-day non-renewal notice window and capped annual uplift.'
    },
    {
      category: 'broad_ip_assignment',
      title: 'Overbroad Transfer of Your Pre-Existing Intellectual Property',
      severity: 'CRITICAL',
      basePoints: 22,
      ref: 'Standard §4.1 — Pre-Existing IP & Data Retention',
      patterns: [
        /irrevocably\s+assigns\s+all\s+right,\s*title,\s*and\s+interest\s+in\s+all\s+customer\s+pre-existing\s+ip/i,
        /background\s+technology\s+to\s+vendor/i,
        /assigns\s+all\s+pre-existing\s+intellectual\s+property/i,
        /derivatives\s+of\s+recipient's\s+independent\s+products\s+shall\s+belong\s+exclusively/i
      ],
      talkingPoint: 'State explicitly that each party retains 100% ownership of its pre-existing IP, data, and independent developments.'
    },
    {
      category: 'non_solicit_overreach',
      title: 'Overbroad Global Hiring & Recruiting Restriction',
      severity: 'MODERATE',
      basePoints: 14,
      ref: 'Standard §5.4 — 12-Month Scoped Non-Solicit',
      patterns: [
        /not\s+solicit\s+or\s+hire\s+any\s+employee[\s\S]{0,80}(?:3|4|5)\s+years/i,
        /anywhere\s+in\s+the\s+world\s+for\s+a\s+period\s+of\s+[3-9]\s+years/i,
        /prohibited\s+from\s+hiring\s+even\s+via\s+general\s+public\s+job\s+postings/i
      ],
      talkingPoint: 'Limit non-solicitation to 12 months for directly involved personnel and carve out general public job postings.'
    },
    {
      category: 'missing_gdpr_subprocessor_notice',
      title: 'Adding Third-Party Data Vendors Without Advance Notice',
      severity: 'HIGH',
      basePoints: 20,
      ref: 'Standard §6.1 — 30-Day Advance Subprocessor Notice',
      patterns: [
        /engage\s+any\s+new\s+subprocessors\s+without\s+prior\s+notice/i,
        /without\s+prior\s+notice\s+or\s+consent\s+from\s+controller/i,
        /without\s+subprocessor\s+flow-down\s+restrictions/i
      ],
      talkingPoint: 'Require 30 days prior written notice before onboarding new subprocessors plus written privacy flow-down obligations.'
    },
    {
      category: 'delayed_breach_notification',
      title: 'Delayed Security Incident Reporting Window (30–90 Days)',
      severity: 'HIGH',
      basePoints: 18,
      ref: 'Standard §6.4 — 24–48 Hour Incident Notification',
      patterns: [
        /notify\s+controller\s+within\s+(?:14|30|60|90)\s+days/i,
        /report\s+breaches\s+within\s+(?:30|60|90)\s+days/i
      ],
      talkingPoint: 'Shorten confirmed security incident reporting to 24-48 hours without undue delay.'
    }
  ];

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => {
        if (v === undefined || v === null) return;
        if (k === 'className') node.className = v;
        else node.setAttribute(k, String(v));
      });
    }
    children.flat().forEach((c) => {
      if (c === undefined || c === null || c === false) return;
      node.appendChild(typeof c === 'string' || typeof c === 'number' ? document.createTextNode(String(c)) : c);
    });
    return node;
  }

  function evaluateClauseText(rawText, playbook) {
    const trimmed = String(rawText || '').trim();
    const words = trimmed ? trimmed.split(/\s+/).filter(Boolean) : [];
    if (!trimmed || trimmed.length < 20 || words.length < 4) {
      return {
        valid: false,
        status: 'INVALID_INPUT',
        message: 'Enter at least 20 characters (4+ words) of commercial clause text to grade.'
      };
    }
    if (trimmed.length > 25000) {
      return {
        valid: false,
        status: 'INPUT_TOO_LONG',
        message: 'Input exceeds 25,000 characters. Open the full Word (.docx) Review Desk for full-length agreements.'
      };
    }

    let paragraphs = trimmed.split(/\n\s*\n|\r\n\s*\r\n/).map((p) => p.trim()).filter(Boolean);
    if (paragraphs.length <= 1) {
      paragraphs = trimmed.split(/\r?\n/).map((p) => p.trim()).filter(Boolean);
    }

    const findings = [];
    let idx = 1;
    for (const rule of CLAUSE_RULES) {
      let matched = null;
      for (const p of paragraphs) {
        if (rule.patterns.some((re) => re.test(p))) {
          matched = p;
          break;
        }
      }
      if (!matched) {
        for (const re of rule.patterns) {
          const m = re.exec(trimmed);
          if (m) {
            const start = Math.max(0, m.index - 40);
            const end = Math.min(trimmed.length, m.index + m[0].length + 80);
            matched = trimmed.slice(start, end).trim();
            break;
          }
        }
      }
      if (matched) {
        let pts = rule.basePoints;
        if ((playbook === 'gdpr_dpa' || playbook === 'hipaa_baa') &&
            (rule.category === 'missing_gdpr_subprocessor_notice' || rule.category === 'delayed_breach_notification')) {
          pts += 6;
        }
        findings.push({
          clauseId: 'CL-' + String(idx).padStart(2, '0'),
          title: rule.title,
          severity: rule.severity,
          points: pts,
          ref: rule.ref,
          excerpt: matched,
          talkingPoint: rule.talkingPoint
        });
        idx += 1;
      }
    }

    const lower = trimmed.toLowerCase();
    const missing = [];
    if (!lower.includes('terminate for material breach') && !lower.includes('termination for cause') && !lower.includes('cure period')) {
      missing.push('Right to Terminate for Uncured Breach (ESSENTIAL)');
    }
    if ((playbook === 'gdpr_dpa' || playbook === 'hipaa_baa') && !lower.includes('return or delete') && !lower.includes('destroy')) {
      missing.push('Data Return or Deletion Upon Termination (ESSENTIAL)');
    }
    if (!lower.includes('force majeure') && trimmed.length > 350) {
      missing.push('Mutual Force Majeure Protection (RECOMMENDED)');
    }

    const score = findings.length === 0
      ? (playbook === 'founder_friendly' ? 8 : 10)
      : Math.min(100, Math.max(15, findings.reduce((acc, f) => acc + f.points, 0)));
    const level = score >= 75 ? 'CRITICAL' : (score >= 50 ? 'HIGH' : (score >= 25 ? 'MODERATE' : 'LOW'));
    return { valid: true, status: 'OK', score, level, findings, missing, playbook };
  }

  function renderGrader() {
    const inputEl = document.getElementById('cg-grader-input');
    const pbEl = document.getElementById('cg-grader-playbook');
    const alertEl = document.getElementById('cg-grader-alert');
    const scoreValEl = document.getElementById('cg-grader-score-val');
    const levelBadgeEl = document.getElementById('cg-grader-level-badge');
    const findingsEl = document.getElementById('cg-grader-findings');
    const outputEl = document.getElementById('cg-grader-output');
    if (!inputEl || !pbEl || !scoreValEl || !levelBadgeEl || !findingsEl || !outputEl) return;

    const attr = window.__CG_ATTRIBUTION;
    const effectiveSlug = attr ? attr.getEffectiveCompareSlug() : (document.body.dataset.compareSlug || 'hub');
    const refUrl = 'https://clauseguard-mcp-production.up.railway.app/?ref=compare-' + effectiveSlug;
    const playbook = pbEl.value || 'founder_friendly';
    const result = evaluateClauseText(inputEl.value, playbook);

    if (!result.valid) {
      if (alertEl) {
        alertEl.hidden = false;
        alertEl.textContent = result.message;
      }
      scoreValEl.textContent = '--/100';
      levelBadgeEl.className = 'sev-pill sev-MODERATE';
      levelBadgeEl.textContent = result.status;
      findingsEl.replaceChildren();
      outputEl.textContent = [
        'ClauseGuard Commercial Clause Risk Grader',
        'Status: ' + result.status + ' — ' + result.message,
        'Powered by ClauseGuard (' + refUrl + ') — Informational commercial checklist only (not legal advice). $49.99 Pro unlimited / 1 free review/mo.'
      ].join('\n');
      return;
    }

    if (alertEl) {
      alertEl.hidden = true;
      alertEl.textContent = '';
    }
    scoreValEl.textContent = result.score + '/100';
    levelBadgeEl.className = 'sev-pill sev-' + result.level;
    levelBadgeEl.textContent = result.level + ' RISK (' + (PLAYBOOK_LABELS[playbook] || playbook) + ')';

    const cards = result.findings.map((f) => el('div', { className: 'finding-card' },
      el('div', { className: 'finding-top' },
        el('strong', null, f.clauseId + ': ' + f.title),
        el('span', { className: 'sev-pill sev-' + f.severity }, f.severity)
      ),
      el('div', { style: 'font-size:0.84rem;color:var(--muted);margin-bottom:0.25rem;' }, f.ref),
      el('p', { style: 'font-size:0.9rem;color:var(--text);' }, f.talkingPoint)
    ));
    if (result.missing.length) {
      cards.push(el('div', { className: 'finding-card', style: 'background:var(--pill-warning-bg);' },
        el('strong', null, 'Missing Standard Protections (' + result.missing.length + ')'),
        el('p', { style: 'font-size:0.88rem;margin-top:0.25rem;' }, result.missing.join(' · '))
      ));
    }
    if (!cards.length) {
      cards.push(el('div', { className: 'finding-card', style: 'background:var(--pill-positive-bg);' },
        el('strong', null, '0 High-Risk Playbook Variances Detected'),
        el('p', { style: 'font-size:0.88rem;margin-top:0.25rem;' }, 'Clause text aligns with the selected commercial playbook checklist.')
      ));
    }
    findingsEl.replaceChildren(...cards);

    const lines = [
      'ClauseGuard Commercial Clause Risk Grader (' + (PLAYBOOK_LABELS[playbook] || playbook) + ')',
      'Checklist Variance Score: ' + result.score + '/100 (' + result.level + ') | Flagged Clauses: ' + result.findings.length
    ];
    result.findings.forEach((f) => {
      lines.push('- [' + f.severity + '] ' + f.title + ': ' + f.talkingPoint);
    });
    if (result.missing.length) {
      lines.push('- Missing Protections: ' + result.missing.join('; '));
    }
    lines.push('Powered by ClauseGuard (' + refUrl + ') — Informational commercial checklist only (not legal advice). $49.99 Pro unlimited / 1 free review/mo.');
    outputEl.textContent = lines.join('\n');
  }

  function applyPreset(presetKey) {
    const preset = PRESETS[presetKey] || PRESETS.predatory_msa;
    const inputEl = document.getElementById('cg-grader-input');
    const pbEl = document.getElementById('cg-grader-playbook');
    if (inputEl) inputEl.value = preset.text;
    if (pbEl) pbEl.value = preset.playbook;
    document.querySelectorAll('.preset-pill').forEach((btn) => {
      btn.setAttribute('aria-pressed', btn.dataset.preset === presetKey ? 'true' : 'false');
    });
    renderGrader();
  }

  function initGrader() {
    const root = document.getElementById('cg-trojan-grader');
    if (!root) return;
    const defaultPreset = root.dataset.defaultPreset || 'predatory_msa';
    document.querySelectorAll('.preset-pill').forEach((btn) => {
      btn.addEventListener('click', function () {
        applyPreset(btn.dataset.preset || 'predatory_msa');
      });
    });
    const inputEl = document.getElementById('cg-grader-input');
    const pbEl = document.getElementById('cg-grader-playbook');
    if (inputEl) inputEl.addEventListener('input', renderGrader);
    if (pbEl) pbEl.addEventListener('change', renderGrader);

    const copyBtn = document.getElementById('cg-grader-copy-btn');
    const copyStatus = document.getElementById('cg-grader-copy-status');
    const outputEl = document.getElementById('cg-grader-output');
    if (copyBtn && outputEl) {
      copyBtn.addEventListener('click', async function () {
        const txt = outputEl.textContent || '';
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(txt);
          }
          if (copyStatus) copyStatus.textContent = 'Copied redline talking points with ClauseGuard attribution.';
        } catch (_err) {
          if (copyStatus) copyStatus.textContent = 'Copy ready — select the summary box above to copy manually.';
        }
      });
    }
    applyPreset(defaultPreset);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initGrader);
  } else {
    initGrader();
  }
})();
