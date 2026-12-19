"""Arcanum Site Kit (ASK) v1 — shared-chrome context processor for Vlad.

Single mechanism that injects the shared header/footer/switcher variables into
**every** Jinja template render, regardless of which route builds the per-route
context. Wired in ``main.py`` via::

    Jinja2Templates(directory=..., context_processors=[chrome.ark_context])

Starlette runs each context processor for every ``TemplateResponse`` (it receives
the ``Request`` and returns a dict merged into the context), so no per-route edits
are needed and the existing per-route variables (``p``, ``anu``, ``inv``) are
preserved. The keys injected here (``ecosystem``, ``nav``, ``site_key``, …) do not
collide with Vlad's page variables.

Adapted from the leontief reference recipe. Vlad has no ``config`` module, so the
per-site identity is inlined here and the static dir is resolved from ``__file__``.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from starlette.requests import Request

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Per-site identity (the only values another site changes)
# ---------------------------------------------------------------------------
SITE_KEY: str = "vlad"            # this site's identity: telemetry label + switcher "current"
SITE_TITLE: str = "Vlad"          # display name next to the Arcanum brand
SITE_HOME: str = "/"              # what the site title links to
DPR_URL: str = "/methodology"     # Vlad's provenance / construction-DPR page (footer link)

# The ecosystem.json entry this site is currently SERVED BY. During the leonid -> vlad
# rename the canonical manifest still carries the ``leonid`` entry, because flipping it
# before vlad.heterodata.org resolves would point every switcher in the estate at an
# NXDOMAIN (the D-21 lesson). So the CDF lookup below tries SITE_KEY first and falls
# back to this key. When MANIFEST_FLIP_STAGED.json is applied (POST_ROUTING_STEPS.md)
# the manifest gains ``vlad``, SITE_KEY matches directly, and this fallback goes dead —
# it can then be deleted. Until then it is what keeps the Research Triad rendering.
MANIFEST_KEY: str = "leonid"

# Blueprint nav vocabulary. Vlad now serves the REAL research-database ingestion of the
# USSR corpus: the Explore page is a table-level browser over the enriched-table
# catalog (English/Russian title, units, geography, period, taxonomy, two-axis
# quality), and Charts visualises the genuine corpus structure (tables by topic,
# decade, geography, transcription quality). What remains roadmap — and is labeled
# as such — is the construction of harmonized year×value economic SERIES (the Anu
# pipeline). Nothing is fabricated. The standalone /roadmap route is preserved and
# folded into Methodology (kept off the top nav to match the blueprint vocabulary).
# Each entry: (label, href). ``active`` is computed per request from the path.
NAV: list[tuple[str, str]] = [
    ("Overview",    "/"),
    ("Explore",     "/explorer"),
    ("Charts",      "/charts"),
    ("Data",        "/data"),
    ("Code",        "/code"),
    ("Methodology", "/methodology"),
    ("About",       "/about"),
]

# Vendored canonical manifest (served at /static/_shared/ecosystem.json).
_STATIC_DIR = Path(__file__).resolve().parent / "static"
_ECOSYSTEM_PATH = _STATIC_DIR / "_shared" / "ecosystem.json"


@lru_cache(maxsize=1)
def load_ecosystem() -> dict:
    """Parse the vendored ecosystem.json once (cached). Non-fatal on error."""
    try:
        with open(_ECOSYSTEM_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:  # noqa: BLE001 — chrome must never break a render
        logger.warning("ecosystem.json not loaded (%s): %s", _ECOSYSTEM_PATH, exc)
        return {}


def _nav_for(path: str) -> list[dict]:
    """Build the nav list with ``active`` set from the current request path.

    Path-derived (not section-derived) so it is route-agnostic: any route under a
    section's prefix lights the right tab. A nav item is active when the path
    equals its href or sits beneath it.
    """
    items: list[dict] = []
    for label, href in NAV:
        active = path == href or (href != "/" and path.startswith(href + "/"))
        items.append({"label": label, "href": href, "active": active})
    return items


@lru_cache(maxsize=1)
def load_cdf() -> dict:
    """This site's CDF block (ecosystem schema v3) for the Research Triad / Action
    Footer. Empty dict if absent so the server-rendered triad is a graceful no-op.

    Resolution order: ``SITE_KEY`` (post-flip), then ``MANIFEST_KEY`` (pre-flip). See
    the MANIFEST_KEY note above — without the fallback the un-flipped manifest would
    silently drop the Data/Code/Outputs triad from every page.
    """
    eco = load_ecosystem()
    by_key = {s.get("key"): s for s in eco.get("sites", [])}
    for key in (SITE_KEY, MANIFEST_KEY):
        site = by_key.get(key)
        if site is not None:
            return site.get("cdf") or {}
    return {}


def ark_context(request: Request) -> dict:
    """Starlette context processor — runs for every TemplateResponse."""
    return {
        "site_key": SITE_KEY,
        "site_title": SITE_TITLE,
        "site_home": SITE_HOME,
        "dpr_url": DPR_URL,
        "ecosystem": load_ecosystem(),
        "cdf": load_cdf(),
        "nav": _nav_for(request.url.path),
    }
