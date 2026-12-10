"""Tests for programmatic /compare SEO pages, Risk Grader assets, sitemap, attribution, and regressions."""

from __future__ import annotations

import json
from pathlib import Path
import re

from fastapi.testclient import TestClient

from clauseguard_mcp.app import create_app
from clauseguard_mcp.compare_catalog import get_catalog, list_competitor_slugs, sanitize_ref

ROOT_DIR = Path(__file__).resolve().parent.parent
PKG_DIR = ROOT_DIR / "clauseguard_mcp"


def _extract_json_ld(html_text: str) -> list[dict]:
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>',
        html_text,
        flags=re.DOTALL,
    )
    assert match is not None, "Missing JSON-LD script block"
    raw = match.group(1)
    assert "<" not in raw, "JSON-LD must escape '<' as \\u003c"
    data = json.loads(raw)
    assert isinstance(data, list)
    return data


def test_modular_line_caps_zero_innerhtml_and_no_leaks() -> None:
    """Every package file & new test stays < 500 lines, zero innerHTML sinks, zero B2B leaks, $49.99 consistent."""
    forbidden_sinks = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")
    forbidden_leaks = (
        "AI Search Fix Pack",
        "Full 3-File AI Pack",
        "STEP 3 OF 3",
        "TEST ACCOUNT",
        "/llms.txt",
        "#SH-",
    )
    for path in sorted(PKG_DIR.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert len(lines) < 500, f"{path.relative_to(ROOT_DIR)} has {len(lines)} lines (>= 500)"
        for sink in forbidden_sinks:
            assert sink not in text, f"Forbidden DOM sink {sink} found in {path.relative_to(ROOT_DIR)}"
        for leak in forbidden_leaks:
            assert leak not in text, f"Forbidden template leak {leak!r} found in {path.relative_to(ROOT_DIR)}"

    for test_file in (ROOT_DIR / "tests" / "test_compare_seo_pages.py", ROOT_DIR / "tests" / "verify_compare_pages.mjs"):
        if test_file.exists():
            assert len(test_file.read_text(encoding="utf-8").splitlines()) < 500


def test_compare_hub_and_competitor_pages_seo_and_json_ld() -> None:
    """Verify /compare hub and all /compare/<slug> pages return 200 with unique SEO tags, JSON-LD, and $49.99."""
    client = TestClient(create_app())
    catalog = get_catalog()
    base_url = catalog["siteUrl"]
    slugs = list_competitor_slugs()
    assert slugs == [
        "spellbook",
        "ironclad",
        "harvey",
        "juro",
        "spotdraft",
        "legalfly",
        "robin-ai",
        "docusign-iam",
        "linksquares",
        "concord",
    ]

    seen_titles: set[str] = set()
    hub_resp = client.get("/compare")
    assert hub_resp.status_code == 200
    hub_html = hub_resp.text
    assert f'<link rel="canonical" href="{base_url}/compare" />' in hub_html
    assert 'data-compare-slug="hub"' in hub_html
    assert 'id="cg-trojan-grader"' in hub_html
    assert 'id="cg-grader-powered-link"' in hub_html
    assert "$49.99" in hub_html
    assert re.search(r"\$49(?!\.99)\b", hub_html) is None

    hub_title_m = re.search(r"<title>(.*?)</title>", hub_html)
    assert hub_title_m is not None
    seen_titles.add(hub_title_m.group(1))
    hub_ld = _extract_json_ld(hub_html)
    assert {item["@type"] for item in hub_ld} == {"BreadcrumbList", "ItemList"}

    for comp in catalog["competitors"]:
        slug = comp["slug"]
        assert f'/compare/{slug}' in hub_html
        resp = client.get(f"/compare/{slug}")
        assert resp.status_code == 200
        page_html = resp.text
        assert f'data-compare-slug="{slug}"' in page_html
        assert f'<link rel="canonical" href="{base_url}/compare/{slug}" />' in page_html
        assert '<meta property="og:type" content="article" />' in page_html
        assert f'<meta property="og:url" content="{base_url}/compare/{slug}" />' in page_html

        title_m = re.search(r"<title>(.*?)</title>", page_html)
        assert title_m is not None and title_m.group(1) not in seen_titles
        seen_titles.add(title_m.group(1))

        desc_m = re.search(r'<meta name="description" content="(.*?)" />', page_html)
        assert desc_m is not None and 20 <= len(desc_m.group(1)) <= 160

        assert "$49.99" in page_html
        assert re.search(r"\$49(?!\.99)\b", page_html) is None
        assert "not formal legal representation or an attorney-client relationship" in page_html
        assert f"/?ref=compare-{slug}" in page_html

        ld = _extract_json_ld(page_html)
        ld_types = {item["@type"] for item in ld}
        assert ld_types == {"BreadcrumbList", "SoftwareApplication", "FAQPage"}
        app_ld = next(item for item in ld if item["@type"] == "SoftwareApplication")
        assert app_ld["offers"]["price"] == "49.99"


def test_compare_case_redirect_and_404_noindex() -> None:
    """Mixed-case and trailing-slash redirects stay relative and preserve query strings; unknown slugs return 404."""
    client = TestClient(create_app())
    redir = client.get("/compare/SpellBook", follow_redirects=False)
    assert redir.status_code == 301
    assert redir.headers["location"] == "/compare/spellbook"

    redir_ref = client.get("/compare/SPELLBOOK?ref=adv_test_upper", follow_redirects=False)
    assert redir_ref.status_code == 301
    assert redir_ref.headers["location"] == "/compare/spellbook?ref=adv_test_upper"

    redir_hub = client.get("/compare/?ref=adv_test_hub", follow_redirects=False)
    assert redir_hub.status_code in (301, 307)
    assert not redir_hub.headers["location"].startswith("http://")
    assert redir_hub.headers["location"] == "/compare?ref=adv_test_hub"

    redir_slash = client.get("/compare/spellbook/?ref=adv_test_slash", follow_redirects=False)
    assert redir_slash.status_code in (301, 307)
    assert not redir_slash.headers["location"].startswith("http://")
    assert redir_slash.headers["location"] == "/compare/spellbook?ref=adv_test_slash"

    redir_up_slash = client.get("/compare/SPELLBOOK/?ref=adv_test_up_slash", follow_redirects=False)
    assert redir_up_slash.status_code in (301, 307)
    assert not redir_up_slash.headers["location"].startswith("http://")
    assert redir_up_slash.headers["location"] == "/compare/spellbook?ref=adv_test_up_slash"

    missing = client.get("/compare/nonexistent-clm-999")
    assert missing.status_code == 404
    assert missing.headers["x-robots-tag"] == "noindex, nofollow"
    assert '<meta name="robots" content="noindex, nofollow" />' in missing.text
    assert 'rel="canonical"' not in missing.text


def test_sitemap_robots_static_assets_and_home_links() -> None:
    """Verify /sitemap.xml, /robots.txt, static CSS/JS assets, and /compare links on / and static pages."""
    client = TestClient(create_app())
    base_url = get_catalog()["siteUrl"]

    sm = client.get("/sitemap.xml")
    assert sm.status_code == 200
    assert "application/xml" in sm.headers["content-type"]
    for path in ("/", "/about", "/docs", "/privacy", "/terms", "/compare"):
        expected = f"<loc>{base_url}{path}</loc>" if path != "/" else f"<loc>{base_url}/</loc>"
        assert expected in sm.text
    for slug in list_competitor_slugs():
        assert f"<loc>{base_url}/compare/{slug}</loc>" in sm.text

    rb = client.get("/robots.txt")
    assert rb.status_code == 200
    assert "Allow: /" in rb.text
    assert f"Sitemap: {base_url}/sitemap.xml" in rb.text

    for asset_path, ctype in (
        ("/static/compare.css", "text/css"),
        ("/static/compare_attribution.js", "application/javascript"),
        ("/static/clause_grader.js", "application/javascript"),
    ):
        r = client.get(asset_path)
        assert r.status_code == 200
        assert ctype in r.headers["content-type"]
        assert "innerHTML" not in r.text

    home = client.get("/")
    assert home.status_code == 200
    assert 'href="/compare"' in home.text
    assert "/static/compare_attribution.js" in home.text
    assert "not formal legal representation or an attorney-client relationship" in home.text
    for page_path in ("/about", "/docs", "/privacy", "/terms"):
        assert 'href="/compare"' in client.get(page_path).text


def test_api_compare_regression_and_ref_analytics_isolation() -> None:
    """Verify POST /api/compare remains intact and X-ClauseGuard-Ref populates _BY_REF without breaking _BY_PLAYBOOK."""
    assert sanitize_ref("compare-spellbook") == "compare-spellbook"
    assert sanitize_ref("bad ref\nInjected") == ""
    assert sanitize_ref("x" * 65) == ""

    client = TestClient(create_app())
    cmp_resp = client.post(
        "/api/compare",
        json={
            "version_a_text": "1. Liability capped at 12 months of fees.",
            "version_b_text": "1. Customer liability shall be uncapped and unlimited.",
        },
    )
    assert cmp_resp.status_code == 200
    assert cmp_resp.json()["result"]["material_risk_shifts"] >= 1

    before = client.get("/api/analytics").json()
    before_pb = before["by_playbook"]["founder_friendly"]
    before_ref = before["by_ref"].get("compare-juro", 0)

    audit_resp = client.post(
        "/api/audit",
        headers={"X-Client-Id": "ref-test-client-01", "X-ClauseGuard-Ref": "compare-juro"},
        json={
            "contract_text": "1. Customer liability shall be uncapped and unlimited.",
            "playbook": "founder_friendly",
        },
    )
    assert audit_resp.status_code == 200
    after = client.get("/api/analytics").json()
    assert after["by_playbook"]["founder_friendly"] == before_pb + 1
    assert after["by_ref"].get("compare-juro", 0) == before_ref + 1
