import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const APP_ROOT = resolve(__dirname, '..');
const require = createRequire(import.meta.url);

function loadPlaywright() {
  const candidates = [
    process.env.PLAYWRIGHT_PATH,
    resolve(APP_ROOT, 'node_modules/playwright/index.js'),
    resolve(APP_ROOT, '../studio/sponsor-radar/node_modules/playwright/index.js'),
    resolve(APP_ROOT, '../studio/abandon-alpha/node_modules/playwright/index.js'),
  ].filter(Boolean);
  for (const cand of candidates) {
    if (fs.existsSync(cand)) return require(cand);
  }
  return require('playwright');
}

function getFreePort() {
  return new Promise((res, rej) => {
    const s = net.createServer();
    s.listen(0, '127.0.0.1', () => {
      const addr = s.address();
      const port = typeof addr === 'object' && addr ? addr.port : 0;
      s.close((err) => (err ? rej(err) : res(port)));
    });
    s.on('error', rej);
  });
}

async function waitForHealth(baseUrl, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const r = await fetch(`${baseUrl}/health`);
      if (r.ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`Server did not become healthy at ${baseUrl}/health within ${timeoutMs}ms`);
}

async function startUvicornServer() {
  const port = await getFreePort();
  const baseUrl = `http://127.0.0.1:${port}`;
  const pythonBin = fs.existsSync('/opt/anaconda3/bin/python3') ? '/opt/anaconda3/bin/python3' : 'python3';
  const child = spawn(
    pythonBin,
    ['-m', 'uvicorn', 'clauseguard_mcp.app:app', '--host', '127.0.0.1', '--port', String(port)],
    { cwd: APP_ROOT, stdio: ['ignore', 'pipe', 'pipe'] }
  );
  let stderr = '';
  child.stderr.on('data', (d) => { stderr += d.toString(); });
  try {
    await waitForHealth(baseUrl);
  } catch (err) {
    child.kill('SIGKILL');
    throw new Error(`${err.message}\n${stderr}`);
  }
  return {
    baseUrl,
    close: () => new Promise((res) => {
      child.once('exit', () => res());
      child.kill('SIGTERM');
      setTimeout(() => { try { child.kill('SIGKILL'); } catch {} res(); }, 2000);
    }),
  };
}

async function run() {
  const { chromium } = loadPlaywright();
  const cfg = JSON.parse(fs.readFileSync(join(APP_ROOT, 'clauseguard_mcp/data/comparisons.json'), 'utf8'));
  const srv = await startUvicornServer();
  const browser = await chromium.launch();

  try {
    const routes = ['/compare', ...cfg.competitors.map((c) => `/compare/${c.slug}`)];
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      permissions: ['clipboard-read', 'clipboard-write'],
    });
    const page = await context.newPage();
    const errors = [];
    page.on('console', (m) => {
      if (m.type() === 'error') {
        const txt = m.text();
        if (!txt.includes('status of 402 (Payment Required)')) errors.push(txt);
      }
    });
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('response', (res) => {
      const url = res.url();
      const isExpected402 = url.endsWith('/api/audit') && res.status() === 402;
      if (url.startsWith(srv.baseUrl) && !url.includes('/nonexistent-') && !isExpected402 && res.status() >= 400) {
        errors.push(`${res.status()} ${url}`);
      }
    });

    // 1. Desktop (1440x900) route, canonical, JSON-LD, computed CSS tokens, and overflow checks
    for (const route of routes) {
      const resp = await page.goto(`${srv.baseUrl}${route}`, { waitUntil: 'domcontentloaded' });
      assert.equal(resp.status(), 200, `${route} returned ${resp.status()}`);
      await page.waitForSelector('#cg-grader-output');
      const canonical = await page.locator('link[rel="canonical"]').getAttribute('href');
      assert.equal(canonical, `${cfg.siteUrl}${route}`, `Bad canonical on ${route}: ${canonical}`);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2);
      assert.equal(overflow, false, `Desktop horizontal overflow on ${route}`);
    }

    await page.goto(`${srv.baseUrl}/compare`, { waitUntil: 'domcontentloaded' });
    const cardStyle = await page.locator('.compare-card').first().evaluate((el) => {
      const cs = getComputedStyle(el);
      return { bg: cs.backgroundColor, borderW: parseFloat(cs.borderTopWidth) };
    });
    assert.notEqual(cardStyle.bg, 'rgba(0, 0, 0, 0)', 'compare-card background collapsed to transparent');
    assert.ok(cardStyle.borderW >= 1, `compare-card border missing: ${cardStyle.borderW}`);

    // 2. Interactive Commercial Clause Risk Grader on /compare/spellbook
    await page.goto(`${srv.baseUrl}/compare/spellbook`, { waitUntil: 'domcontentloaded' });
    const shellStyle = await page.locator('.trojan-shell').evaluate((el) => {
      const cs = getComputedStyle(el);
      return { bg: cs.backgroundColor, borderW: parseFloat(cs.borderTopWidth) };
    });
    assert.notEqual(shellStyle.bg, 'rgba(0, 0, 0, 0)', 'trojan-shell background collapsed to transparent');
    assert.ok(shellStyle.borderW >= 1, `trojan-shell border missing: ${shellStyle.borderW}`);

    // Default preset produces CRITICAL score (98/100) and watermark
    const initScore = await page.locator('#cg-grader-score-val').innerText();
    assert.equal(initScore.trim(), '98/100', `Unexpected initial score: ${initScore}`);
    const initSnippet = await page.locator('#cg-grader-output').innerText();
    assert.ok(initSnippet.includes('Powered by ClauseGuard (https://clauseguard-mcp-production.up.railway.app/?ref=compare-spellbook)'));
    assert.ok(initSnippet.includes('$49.99'));

    // Switch preset pills: Balanced MSA -> 8/100 LOW; GDPR DPA -> HIGH/CRITICAL
    await page.click('.preset-pill[data-preset="balanced_msa"]');
    assert.equal((await page.locator('#cg-grader-score-val').innerText()).trim(), '8/100');
    assert.ok((await page.locator('#cg-grader-level-badge').innerText()).includes('LOW'));

    await page.click('.preset-pill[data-preset="gdpr_dpa"]');
    assert.ok((await page.locator('#cg-grader-level-badge').innerText()).includes('CRITICAL'));

    // Boundary validation: < 20 chars MUST trigger INVALID_INPUT and NOT fabricate 0/100 LOW
    await page.fill('#cg-grader-input', 'Too short');
    assert.equal((await page.locator('#cg-grader-score-val').innerText()).trim(), '--/100');
    assert.equal(await page.locator('#cg-grader-alert').isVisible(), true);
    const badSnippet = await page.locator('#cg-grader-output').innerText();
    assert.ok(badSnippet.includes('INVALID_INPUT') && !badSnippet.includes('0/100'));

    await page.click('.preset-pill[data-preset="predatory_msa"]');
    await page.click('#cg-grader-copy-btn');
    await page.waitForFunction(() => (document.getElementById('cg-grader-copy-status')?.textContent || '').length > 0);
    assert.ok((await page.locator('#cg-grader-copy-status').innerText()).includes('Copied'));
    const copiedClip = await page.evaluate(() => navigator.clipboard.readText());
    assert.ok(copiedClip.includes('Powered by ClauseGuard') && copiedClip.includes('compare-spellbook'));

    // FAQ <details> toggles open
    await page.locator('.faq-item summary').first().click();
    assert.equal(await page.locator('.faq-item').first().evaluate((el) => el.open), true);

    // 3. Tablet (768x1024), Mobile (390x844), and Compact Mobile (375x667) checks
    const selectMeasurements = [];
    for (const vp of [
      { width: 768, height: 1024, name: 'tablet', checkTapTargets: false },
      { width: 390, height: 844, name: 'mobile390', checkTapTargets: true },
      { width: 375, height: 667, name: 'mobile375', checkTapTargets: true },
    ]) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.goto(`${srv.baseUrl}/`, { waitUntil: 'domcontentloaded' });
      const homeOv = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2);
      assert.equal(homeOv, false, `${vp.name} horizontal overflow on /`);

      for (const r of routes) {
        await page.goto(`${srv.baseUrl}${r}`, { waitUntil: 'domcontentloaded' });
        await page.waitForSelector('#cg-grader-output');
        await page.evaluate(() => document.fonts?.ready);
        const ov = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2);
        assert.equal(ov, false, `${vp.name} horizontal overflow on ${r}`);

        if (vp.checkTapTargets) {
          const selectRect = await page.locator('select.grader-select').evaluate((el) => {
            const rect = el.getBoundingClientRect();
            const cs = getComputedStyle(el);
            return {
              width: Math.round(rect.width * 100) / 100,
              height: Math.round(rect.height * 100) / 100,
              display: cs.display,
              minHeight: cs.minHeight,
            };
          });
          assert.ok(selectRect.height >= 44, `${vp.name} ${r} select.grader-select height ${selectRect.height} < 44px`);
          selectMeasurements.push(`${vp.name}${r}:${selectRect.width}x${selectRect.height}`);

          const smallTargets = await page.evaluate(() => {
            return Array.from(document.querySelectorAll('a, button, select, input, textarea, summary, [role="button"]'))
              .map((el) => {
                const cs = getComputedStyle(el);
                const rect = el.getBoundingClientRect();
                return {
                  tag: el.tagName.toLowerCase(),
                  id: el.id || '',
                  cls: typeof el.className === 'string' ? el.className : '',
                  text: (el.textContent || '').trim().slice(0, 40),
                  w: Math.round(rect.width * 100) / 100,
                  h: Math.round(rect.height * 100) / 100,
                  visible: cs.display !== 'none' && cs.visibility !== 'hidden' && rect.width > 0 && rect.height > 0,
                };
              })
              .filter((x) => x.visible && (x.h < 44 || x.w < 44));
          });
          assert.deepEqual(smallTargets, [], `${vp.name} ${r} tap targets < 44x44px: ${JSON.stringify(smallTargets)}`);

          const clippedBadges = await page.evaluate(() => {
            return Array.from(document.querySelectorAll('.sev-pill, .compare-cat, .hero-kicker'))
              .filter((el) => el.scrollWidth > el.clientWidth + 2)
              .map((el) => el.textContent?.trim());
          });
          assert.deepEqual(clippedBadges, [], `${vp.name} ${r} clipped badges found: ${JSON.stringify(clippedBadges)}`);
        }
      }
    }
    console.log(`SELECT_GRADING_RECTS: ${selectMeasurements.join(' | ')}`);

    // 4. Non-clobbering localStorage + sanitizeRef + Stripe client_reference_id checks
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${srv.baseUrl}/compare/spellbook`, { waitUntil: 'domcontentloaded' });
    await page.goto(`${srv.baseUrl}/compare`, { waitUntil: 'domcontentloaded' }); // hub MUST NOT clobber spellbook
    const storedAfterHub = await page.evaluate(() => JSON.parse(localStorage.getItem('clauseguard_compare_ref_v1') || 'null'));
    assert.equal(storedAfterHub?.slug, 'spellbook', `Hub clobbered stored slug: ${JSON.stringify(storedAfterHub)}`);

    const hubPowerHref = await page.locator('#cg-grader-powered-link').getAttribute('href');
    assert.equal(hubPowerHref, '/?ref=compare-spellbook');

    // Navigate to Web Desk / with no ?ref= -> localStorage fallback -> Stripe client_reference_id & X-ClauseGuard-Ref
    let seenAuditRefHeader = '';
    page.on('request', (req) => {
      if (req.url().endsWith('/api/audit')) {
        seenAuditRefHeader = req.headers()['x-clauseguard-ref'] || '';
      }
    });
    await page.goto(`${srv.baseUrl}/`, { waitUntil: 'networkidle' });
    const headerStripe = await page.locator('#headerUpgradeLink').getAttribute('href');
    const drawerStripe = await page.locator('#drawerUpgradeLink').getAttribute('href');
    const quotaStripe = await page.locator('#visualOutput a[href^="https://buy.stripe.com/"]').getAttribute('href');
    assert.ok(headerStripe?.includes('client_reference_id=compare-spellbook'), `Header Stripe missing ref: ${headerStripe}`);
    assert.ok(drawerStripe?.includes('client_reference_id=compare-spellbook'), `Drawer Stripe missing ref: ${drawerStripe}`);
    assert.ok(quotaStripe?.includes('client_reference_id=compare-spellbook'), `402 Stripe link missing ref: ${quotaStripe}`);
    assert.equal(seenAuditRefHeader, 'compare-spellbook', `Missing X-ClauseGuard-Ref header on /api/audit: ${seenAuditRefHeader}`);

    // Malicious ?ref= with space/newline must be rejected by sanitizeRef and fall back to compare-spellbook
    await page.goto(`${srv.baseUrl}/?ref=bad%20ref%0aInjected`, { waitUntil: 'networkidle' });
    const badHeaderStripe = await page.locator('#headerUpgradeLink').getAttribute('href');
    assert.ok(badHeaderStripe?.includes('client_reference_id=compare-spellbook') && !badHeaderStripe.includes('Injected'));

    // Valid ?ref=compare-ironclad overrides localStorage
    await page.goto(`${srv.baseUrl}/?ref=compare-ironclad`, { waitUntil: 'networkidle' });
    const qsStripe = await page.locator('#headerUpgradeLink').getAttribute('href');
    assert.ok(qsStripe?.includes('client_reference_id=compare-ironclad'), `Query ref override failed: ${qsStripe}`);

    assert.deepEqual(errors, [], `Console/page/HTTP errors: ${errors.join('; ')}`);
    console.log(`ALL ${routes.length} COMPARE PAGES + GRADER + MULTI-VIEWPORT + ATTRIBUTION CHECKS PASSED.`);
  } finally {
    await browser.close();
    await srv.close();
  }
}

run().catch((err) => { console.error(err); process.exit(1); });
