"""FastAPI APIRouter for /compare, /compare/{slug}, /sitemap.xml, /robots.txt, and static assets."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse

from clauseguard_mcp.analytics import record_event
from clauseguard_mcp.compare_catalog import (
    build_robots_txt,
    build_sitemap_xml,
    get_catalog,
    get_competitor,
    resolve_base_url,
)
from clauseguard_mcp.compare_pages import (
    render_compare_404_html,
    render_compare_detail_html,
    render_compare_hub_html,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

compare_router = APIRouter()


@compare_router.get("/compare", response_class=HTMLResponse)
def get_compare_hub(request: Request) -> HTMLResponse:
    """Serve programmatic comparison hub page."""
    catalog = get_catalog()
    site_url = resolve_base_url()
    record_event(event_type="page_view", source="Web Desk", detail="/compare", ref="compare-hub")
    return HTMLResponse(content=render_compare_hub_html(catalog, site_url))


@compare_router.get("/compare/", response_class=Response)
def redirect_compare_hub_slash(request: Request) -> RedirectResponse:
    """Canonicalize /compare/ trailing slash using relative Location preserving query parameters."""
    qs = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(url=f"/compare{qs}", status_code=301)


@compare_router.get("/compare/{slug}/", response_class=Response)
def redirect_compare_detail_slash(slug: str, request: Request) -> RedirectResponse:
    """Canonicalize /compare/{slug}/ trailing slash (and case) using relative Location preserving query parameters."""
    qs = f"?{request.url.query}" if request.url.query else ""
    lower_slug = slug.lower()
    target_slug = lower_slug if get_competitor(lower_slug) is not None else slug
    return RedirectResponse(url=f"/compare/{target_slug}{qs}", status_code=301)


@compare_router.get("/compare/{slug}", response_class=HTMLResponse)
def get_compare_detail(slug: str, request: Request) -> Response:
    """Serve programmatic competitor comparison page, 301 lowercase redirect, or 404 noindex."""
    lower_slug = slug.lower()
    if slug != lower_slug and get_competitor(lower_slug) is not None:
        qs = f"?{request.url.query}" if request.url.query else ""
        return RedirectResponse(url=f"/compare/{lower_slug}{qs}", status_code=301)

    comp = get_competitor(slug)
    if comp is None:
        return HTMLResponse(
            content=render_compare_404_html(slug),
            status_code=404,
            headers={"X-Robots-Tag": "noindex, nofollow"},
        )

    catalog = get_catalog()
    site_url = resolve_base_url()
    record_event(
        event_type="page_view",
        source="Web Desk",
        detail=f"/compare/{slug}",
        ref=f"compare-{slug}",
    )
    return HTMLResponse(content=render_compare_detail_html(catalog, comp, site_url))


@compare_router.get("/sitemap.xml")
def get_sitemap_xml() -> Response:
    """Serve XML sitemap including /compare and all /compare/<slug> routes."""
    return Response(content=build_sitemap_xml(), media_type="application/xml; charset=utf-8")


@compare_router.get("/robots.txt", response_class=PlainTextResponse)
def get_robots_txt() -> PlainTextResponse:
    """Serve robots.txt referencing /sitemap.xml."""
    return PlainTextResponse(content=build_robots_txt())


@compare_router.get("/static/compare.css")
def get_compare_css() -> Response:
    """Serve compare stylesheet."""
    css_text = (STATIC_DIR / "compare.css").read_text(encoding="utf-8")
    return Response(
        content=css_text,
        media_type="text/css; charset=utf-8",
        headers={"Cache-Control": "public, max-age=300"},
    )


@compare_router.get("/static/compare_attribution.js")
def get_compare_attribution_js() -> Response:
    """Serve non-clobbering attribution & Stripe client_reference_id helper."""
    js_text = (STATIC_DIR / "compare_attribution.js").read_text(encoding="utf-8")
    return Response(
        content=js_text,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "public, max-age=300"},
    )


@compare_router.get("/static/clause_grader.js")
def get_clause_grader_js() -> Response:
    """Serve ungated client-side Commercial Clause Risk Grader."""
    js_text = (STATIC_DIR / "clause_grader.js").read_text(encoding="utf-8")
    return Response(
        content=js_text,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "public, max-age=300"},
    )
