(function () {
  'use strict';

  const COMPARE_REF_STORAGE_KEY = 'clauseguard_compare_ref_v1';
  const SAFE_REF_RE = /^[a-zA-Z0-9_-]{1,64}$/;

  function sanitizeRef(raw) {
    if (typeof raw !== 'string') return '';
    const trimmed = raw.trim();
    return SAFE_REF_RE.test(trimmed) ? trimmed : '';
  }

  function readStoredCompareRecord() {
    try {
      const raw = window.localStorage.getItem(COMPARE_REF_STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object') return null;
      const slug = sanitizeRef(parsed.slug);
      return slug ? { slug, ts: String(parsed.ts || '') } : null;
    } catch (_err) {
      return null;
    }
  }

  function recordCompareVisit() {
    const pageSlug = sanitizeRef(document.body ? document.body.dataset.compareSlug : '');
    if (!pageSlug) return;
    const existing = readStoredCompareRecord();
    // Hub visits MUST NOT clobber a previously stored competitor slug.
    if (pageSlug !== 'hub' || !existing) {
      try {
        window.localStorage.setItem(
          COMPARE_REF_STORAGE_KEY,
          JSON.stringify({ slug: pageSlug, ts: new Date().toISOString() })
        );
      } catch (_err) {}
    }
  }

  function getEffectiveCompareSlug() {
    const pageSlug = sanitizeRef(document.body ? document.body.dataset.compareSlug : '');
    if (pageSlug && pageSlug !== 'hub') return pageSlug;
    const existing = readStoredCompareRecord();
    if (existing && existing.slug && existing.slug !== 'hub') return existing.slug;
    return pageSlug || 'hub';
  }

  function resolveAttributionRef() {
    const params = new URLSearchParams(window.location.search || '');
    const queryRef = sanitizeRef(params.get('ref'));
    if (queryRef) return queryRef;
    const existing = readStoredCompareRecord();
    if (existing && existing.slug) return 'compare-' + existing.slug;
    return 'direct';
  }

  function buildStripeUpgradeUrl(baseHref) {
    const ref = resolveAttributionRef();
    try {
      const url = new URL(baseHref);
      if (ref && ref !== 'direct') {
        url.searchParams.set('client_reference_id', ref);
      }
      return url.toString();
    } catch (_err) {
      return baseHref;
    }
  }

  function decorateCompareLinks() {
    const effectiveSlug = getEffectiveCompareSlug();
    const refVal = 'compare-' + effectiveSlug;
    document.querySelectorAll('a[data-compare-cta="1"]').forEach(function (anchor) {
      try {
        const url = new URL(anchor.getAttribute('href') || '/', window.location.origin);
        url.searchParams.set('ref', refVal);
        anchor.setAttribute('href', url.pathname + url.search);
      } catch (_err) {}
    });
  }

  function applyStudioAttribution() {
    const ref = resolveAttributionRef();
    if (document.body) {
      document.body.dataset.compareRef = ref;
    }
    ['headerUpgradeLink', 'drawerUpgradeLink'].forEach(function (id) {
      const el = document.getElementById(id);
      if (!el) return;
      const baseHref = el.dataset.baseHref || el.getAttribute('href') || '';
      if (!el.dataset.baseHref && baseHref) el.dataset.baseHref = baseHref;
      if (baseHref) el.setAttribute('href', buildStripeUpgradeUrl(baseHref));
    });
  }

  window.__CG_ATTRIBUTION = {
    COMPARE_REF_STORAGE_KEY: COMPARE_REF_STORAGE_KEY,
    SAFE_REF_RE: SAFE_REF_RE,
    sanitizeRef: sanitizeRef,
    readStoredCompareRecord: readStoredCompareRecord,
    getEffectiveCompareSlug: getEffectiveCompareSlug,
    resolveAttributionRef: resolveAttributionRef,
    buildStripeUpgradeUrl: buildStripeUpgradeUrl,
    applyStudioAttribution: applyStudioAttribution
  };

  function bootAttribution() {
    recordCompareVisit();
    decorateCompareLinks();
    applyStudioAttribution();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootAttribution);
  } else {
    bootAttribution();
  }
})();
