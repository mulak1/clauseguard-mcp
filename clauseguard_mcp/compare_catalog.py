"""Catalog loader, URL/ref sanitizers, and /sitemap.xml + /robots.txt builders."""

from __future__ import annotations

from functools import lru_cache
import json
import os
from pathlib import Path
import re
from typing import Any

DEFAULT_SITE_URL = "https://clauseguard-mcp-production.up.railway.app"
SLUG_RE = re.compile(r"^[a-z0-9-]+$")
SAFE_REF_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_DATA_PATH = Path(__file__).resolve().parent / "data" / "comparisons.json"
_EXTRA_DATA_PATH = Path(__file__).resolve().parent / "data" / "comparisons_extra.json"
_BARE_PRICE_RE = re.compile(r"\$49(?!\.99)\b")


def resolve_base_url() -> str:
    """Return canonical public origin from PUBLIC_BASE_URL or production Railway URL."""
    env_url = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if env_url.startswith("http://") or env_url.startswith("https://"):
        return env_url
    return DEFAULT_SITE_URL


def sanitize_ref(raw: str | None) -> str:
    """Return stripped attribution ref if strictly matching ^[a-zA-Z0-9_-]{1,64}$, else ''."""
    if not raw:
        return ""
    cleaned = str(raw).strip()
    return cleaned if SAFE_REF_RE.fullmatch(cleaned) else ""


def _validate_catalog(raw: dict[str, Any]) -> dict[str, Any]:
    competitors = raw.get("competitors")
    if not isinstance(competitors, list) or not competitors:
        raise ValueError("comparisons.json must contain a non-empty 'competitors' list.")

    seen: set[str] = set()
    for comp in competitors:
        slug = str(comp.get("slug", ""))
        if not SLUG_RE.fullmatch(slug) or slug == "index" or slug in seen:
            raise ValueError(f"Invalid or duplicate competitor slug: {slug!r}")
        seen.add(slug)

        desc = str(comp.get("metaDescription", ""))
        if not desc or len(desc) > 160:
            raise ValueError(f"metaDescription for {slug} must be 1..160 chars (got {len(desc)}).")

        serialized = json.dumps(comp)
        if _BARE_PRICE_RE.search(serialized):
            raise ValueError(f"Found bare '$49' without '.99' in competitor entry: {slug}")
    return raw


@lru_cache(maxsize=1)
def get_catalog() -> dict[str, Any]:
    """Load and validate the programmatic comparison catalog (core + extended competitors)."""
    raw = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
    if _EXTRA_DATA_PATH.exists():
        extra = json.loads(_EXTRA_DATA_PATH.read_text(encoding="utf-8"))
        extra_comps = extra.get("competitors")
        if isinstance(extra_comps, list):
            raw["competitors"] = list(raw.get("competitors", [])) + extra_comps
    return _validate_catalog(raw)


def get_competitor(slug: str) -> dict[str, Any] | None:
    """Look up a single competitor entry by exact lowercase slug."""
    if not slug or not SLUG_RE.fullmatch(slug):
        return None
    for comp in get_catalog()["competitors"]:
        if comp["slug"] == slug:
            return comp
    return None


def list_competitor_slugs() -> list[str]:
    """Return ordered list of valid competitor slugs."""
    return [str(c["slug"]) for c in get_catalog()["competitors"]]


def build_sitemap_xml(site_url: str | None = None) -> str:
    """Generate XML sitemap covering /, static pages, /compare hub, and all /compare/<slug>."""
    base = (site_url or resolve_base_url()).rstrip("/")
    catalog = get_catalog()
    updated = str(catalog.get("updatedDate", "2026-12-05"))
    static_paths = [
        ("/", "1.0", "weekly"),
        ("/compare", "0.9", "weekly"),
        ("/about", "0.7", "monthly"),
        ("/docs", "0.8", "monthly"),
        ("/privacy", "0.5", "monthly"),
        ("/terms", "0.5", "monthly"),
    ]
    urls: list[str] = []
    for path, priority, freq in static_paths:
        loc = f"{base}{path}" if path != "/" else f"{base}/"
        urls.append(
            f"  <url>\n"
            f"    <loc>{loc}</loc>\n"
            f"    <lastmod>{updated}</lastmod>\n"
            f"    <changefreq>{freq}</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            f"  </url>"
        )
    for slug in list_competitor_slugs():
        urls.append(
            f"  <url>\n"
            f"    <loc>{base}/compare/{slug}</loc>\n"
            f"    <lastmod>{updated}</lastmod>\n"
            f"    <changefreq>weekly</changefreq>\n"
            f"    <priority>0.8</priority>\n"
            f"  </url>"
        )
    body = "\n".join(urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n"
        "</urlset>\n"
    )


def build_robots_txt(site_url: str | None = None) -> str:
    """Generate robots.txt pointing crawlers to /sitemap.xml."""
    base = (site_url or resolve_base_url()).rstrip("/")
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /analytics\n"
        "Disallow: /api/\n"
        f"Sitemap: {base}/sitemap.xml\n"
    )
