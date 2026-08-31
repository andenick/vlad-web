"""Vlad — the Soviet Statistical Corpus: public overview (FastAPI + Plotly).

Named for Vladimir Lenin — the great political economist — and Vladimir Voytinsky,
the Soviet economist and statistician. Lenin built his account of Russian capitalism
out of the empire's own statistical returns; Voytinsky spent a career compiling and
publishing the figures. The site presents the Soviet statistical corpus through that
lens: the argument and the arithmetic are the same job.

Renamed from Leonid (2026-07-29). See RENAME_NOTE.md.

A faithful, curated overview of the HDARP knowledge-extraction project:
- Landing/overview with real reconciled campaign numbers
- The Anu data-construction roadmap (scoped flagship clusters)
- A browsable explorer over the REAL series-cluster inventory, with every
  Russian source-document title translated into English (Russian original kept)

This site ships only small curated metadata (headlines.json + inventory.json,
both < 100 KB). The 4.4 GB Knowledge Base and 33 GB Outputs are NOT shipped.
No time-series values are fabricated — the charts visualise genuine corpus
measurements (per-cluster document counts, year spans, extracted-table counts).
See app/data/*.json (_provenance) for sources. Nothing is invented.
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from carson_telemetry import telemetry  # Carson Telemetry Standard §4 (Layer-3 usage events)

from app import chrome  # Arcanum Site Kit (ASK) v1 — shared-chrome context processor
from app import downloads  # Wave-3 /data + /code catalog (real corpus-inventory artifacts)
from app import slice as rdb  # Robert-DB public slice (enriched-table catalog + aggregates)

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
STATIC = BASE / "static"


def _asset_ver(static_dir) -> str:
    """Short content hash of the vendored kit (_shared) + site css/js — changes
    whenever any of those change, so ?v=<hash> busts the CDN cache on deploy.

    Vlad keeps its site stylesheet loose at the static root (/static/style.css)
    rather than under css/, so root-level *.css/*.js files are hashed too."""
    import hashlib
    h = hashlib.md5()
    root = Path(static_dir)
    for sub in ("_shared", "css", "js"):
        d = root / sub
        if not d.exists():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file():
                try:
                    h.update(p.read_bytes())
                except Exception:  # noqa: BLE001
                    pass
    if root.exists():
        for p in sorted(root.glob("*.css")) + sorted(root.glob("*.js")):
            if p.is_file():
                try:
                    h.update(p.read_bytes())
                except Exception:  # noqa: BLE001
                    pass
    return h.hexdigest()[:8]


app = FastAPI(title="Vlad - Soviet Statistical Corpus")

# Carson telemetry (TELEMETRY_STANDARD.md §4) — Layer-3 usage events. Emits one
# usage_events row per request (surface="rest"/"download") into the shared SQLite
# DB at $CARSON_TELEMETRY_DB. service="vlad" tags every event for this site.
# The pre-rename service="leonid" history lives in the leonid_leonid_telemetry
# volume and is NOT migrated or relabelled — the dashboard reads both.
app.add_middleware(telemetry.ASGIMiddleware, service="vlad")

app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")
# context_processors=[chrome.ark_context] injects the ASK shared-chrome vars
# (site_key, site_title, site_home, dpr_url, ecosystem, nav) into EVERY
# TemplateResponse — no per-route changes needed.
templates = Jinja2Templates(
    directory=str(BASE / "templates"),
    context_processors=[chrome.ark_context],
)
# asset_ver: short content-hash of the vendored kit + site static, stamped as
# ?v=<hash> on asset URLs so a kit/CSS/JS change busts the Cloudflare cache
# automatically (the box has no CF purge token; kit assets are cached 4h).
templates.env.globals["asset_ver"] = _asset_ver(STATIC)


def _load_json(name: str) -> dict:
    with open(DATA / name, "r", encoding="utf-8") as fh:
        return json.load(fh)


# Display labels are produced by build_data.py: `display_name` is the ENGLISH
# translation of each Russian source-document title (or the cleaned Latin slug for
# already-English titles), and `original_label` preserves the Russian original
# verbatim (shown in parentheses / tooltip by the explorer). The 48-char source cap
# means truncated titles carry a trailing ellipsis. This fallback only fires for a
# legacy inventory.json that predates the localization build step — it cleans the
# raw label for display and leaves the Russian original under `original_label`.
_LABEL_CAP = 48


def _display_name(label: str) -> str:
    raw = label or ""
    s = " ".join(raw.replace("_", " ").split())
    if len(raw) >= _LABEL_CAP - 1 and not s.endswith("…"):
        s += "…"
    return s


def _is_cyrillic(text: str) -> bool:
    return any("Ѐ" <= ch <= "ӿ" for ch in (text or ""))


def _ensure_display_names(inv: dict) -> dict:
    """Idempotently guarantee `display_name` + `original_label` on every row.

    No-op for a properly built inventory.json (both fields already present from
    build_data.py). Only a legacy file would hit the fallback, in which case the
    cleaned source label is used and any Cyrillic original is preserved.
    """
    for key in ("panels", "richest_by_tables"):
        for row in inv.get(key, []):
            cleaned = _display_name(row.get("label", ""))
            if "display_name" not in row:
                row["display_name"] = cleaned
            if "original_label" not in row:
                row["original_label"] = cleaned if _is_cyrillic(row.get("label", "")) else None
    return inv


HEADLINES = _load_json("headlines.json")
INVENTORY = _ensure_display_names(_load_json("inventory.json"))


@app.get("/healthz", response_class=PlainTextResponse)
def healthz() -> str:
    return "ok"


@app.get("/llms.txt", response_class=PlainTextResponse)
def llms_txt() -> str:
    """Agent-first site map (CDF §B1.5), generated from ecosystem.json by the kit's
    make_llms_txt.py and baked at build time. Served at the stable /llms.txt path."""
    p = DATA / "site_data" / "llms.txt"
    if not p.exists():
        raise HTTPException(status_code=404, detail="llms.txt not available")
    return p.read_text(encoding="utf-8")


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "p": HEADLINES["project"],
            "anu": HEADLINES["anu"],
            "inv": INVENTORY["totals"],
        },
    )


@app.get("/roadmap", response_class=HTMLResponse)
def roadmap(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "roadmap.html",
        {
            "request": request,
            "anu": HEADLINES["anu"],
            "p": HEADLINES["project"],
            "inv": INVENTORY["totals"],
        },
    )


@app.get("/explorer", response_class=HTMLResponse)
def explorer(request: Request) -> HTMLResponse:
    """Table-level explorer over the Robert-DB ingestion (enriched-table catalog).

    Surfaces the honest result of the Robert Database Framework run on the USSR
    corpus: one browsable row per enriched extracted table, with the recovered
    English/Russian title, units, geography, period, taxonomy and two-axis quality.
    Falls back to the legacy cluster-inventory view if the slice is absent.
    """
    if not rdb.available():
        return templates.TemplateResponse(
            "explorer.html",
            {"request": request, "inv": INVENTORY["totals"], "slice_ready": False},
        )
    return templates.TemplateResponse(
        "explorer.html",
        {
            "request": request,
            "inv": INVENTORY["totals"],
            "slice_ready": True,
            "rdb_totals": rdb.totals(),
            "topics": rdb.topics(),
            "geographies": rdb.geographies(),
        },
    )


@app.get("/charts", response_class=HTMLResponse)
def charts(request: Request) -> HTMLResponse:
    """Corpus-structure charts computed from the Robert-DB slice aggregates."""
    return templates.TemplateResponse(
        "charts.html",
        {
            "request": request,
            "rdb_totals": rdb.totals() if rdb.available() else None,
            "slice_ready": rdb.available(),
        },
    )


# ---------------------------------------------------------------------------
# Wave-3 blueprint sections: Data / Code / Methodology / About
# ---------------------------------------------------------------------------
# USSR is Tier-3: the corpus INVENTORY is real (these pages expose it honestly),
# but the harmonized economic SERIES are scoped-not-built, so every series-level
# statement stays an explicitly-labeled roadmap. Nothing is fabricated.

@app.get("/methodology", response_class=HTMLResponse)
def methodology(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "methodology.html",
        {
            "request": request,
            "p": HEADLINES["project"],
            "anu": HEADLINES["anu"],
            "inv": INVENTORY["totals"],
        },
    )


@app.get("/data", response_class=HTMLResponse)
def data_page(request: Request) -> HTMLResponse:
    items = downloads.catalog()
    groups: dict[str, list[dict]] = {}
    for it in items:
        groups.setdefault(it["group"], []).append(it)
    return templates.TemplateResponse(
        "data.html",
        {"request": request, "groups": groups, "n_items": len(items)},
    )


@app.get("/code", response_class=HTMLResponse)
def code_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse("code.html", {"request": request})


@app.get("/about", response_class=HTMLResponse)
def about(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        "about.html",
        {
            "request": request,
            "p": HEADLINES["project"],
            "inv": INVENTORY["totals"],
        },
    )


# ---------------------------------------------------------------------------
# Download routes — correct content-types per artifact format
#
# RENAME (2026-07-30, POST_ROUTING_STEPS item 8): the artifact paths and filenames
# now carry the `vlad_` prefix. The pre-rename `leonid_*` paths are kept as permanent
# 301 aliases immediately below — every published link, every cached ecosystem.json
# and the Research Triad's Data button on any stale manifest still resolve. Never
# delete the aliases: they are the only thing keeping old citations alive.
# ---------------------------------------------------------------------------

@app.get("/api/download/vlad_corpus_inventory.zip")
def download_cdf_bundle() -> Response:
    """CDF Data-triad target: the reproducible catalog bundle (tables_catalog CSV +
    Parquet + data_dictionary + LICENSE + PROVENANCE), pre-built by build_bundle.py
    via the kit make_bundles.py. Bytes are identical to BUNDLE_MANIFEST.csv TOTAL, so
    the on-page size label matches. Declared BEFORE /api/download/{artifact_id} so the
    static path wins over the parametric route."""
    p = DATA / "bundles" / "vlad_corpus_inventory.zip"
    if not p.exists():
        raise HTTPException(status_code=404, detail="Data bundle not built.")
    return Response(
        content=p.read_bytes(), media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="vlad_corpus_inventory.zip"'},
    )


@app.get("/api/download/bulk/vlad_corpus_inventory.zip")
def download_bulk() -> Response:
    raw, media, fname = downloads.bulk_zip()
    return Response(
        content=raw, media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---- pre-rename aliases (leonid_* -> vlad_*). Permanent 301s; do not remove. ----
# Declared BEFORE /api/download/{artifact_id} so the static paths win over the
# parametric route (an un-aliased leonid_* would otherwise 404 as "Unknown artifact").

@app.get("/api/download/leonid_corpus_inventory.zip")
def download_cdf_bundle_alias() -> RedirectResponse:
    return RedirectResponse("/api/download/vlad_corpus_inventory.zip", status_code=301)


@app.get("/api/download/bulk/leonid_corpus_inventory.zip")
def download_bulk_alias() -> RedirectResponse:
    return RedirectResponse("/api/download/bulk/vlad_corpus_inventory.zip", status_code=301)


@app.get("/api/code/repro_bundle.zip")
def download_repro() -> Response:
    raw, media, fname = downloads.repro_bundle_zip()
    return Response(
        content=raw, media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/api/download/{artifact_id}")
def download_artifact(artifact_id: str) -> Response:
    art = downloads.get_artifact(artifact_id)
    if art is None:
        raise HTTPException(status_code=404, detail=f"Unknown artifact: {artifact_id}")
    raw, media, fname = downloads.render_artifact(art)
    return Response(
        content=raw, media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---- small JSON APIs over the real curated inventory (everything < 100 KB) ----

@app.get("/api/totals")
def api_totals() -> JSONResponse:
    return JSONResponse(
        {
            "project": HEADLINES["project"],
            "inventory": INVENTORY["totals"],
            "provenance": INVENTORY["_provenance"],
        }
    )


@app.get("/api/panels")
def api_panels() -> JSONResponse:
    """Top panel-capable series clusters — real per-cluster measurements."""
    return JSONResponse(INVENTORY["panels"])


@app.get("/api/richest")
def api_richest() -> JSONResponse:
    """Series clusters with the most extracted tables — real counts."""
    return JSONResponse(INVENTORY["richest_by_tables"])


# ---------------------------------------------------------------------------
# Robert-DB slice APIs — the honest table-level ingestion result
# ---------------------------------------------------------------------------
# Every row here is copied/aggregated verbatim from the canonical USSR Robert
# database (Projects/USSR/Technical/RobertDB/robertdb.sqlite). The slice carries
# the table-level CATALOG (metadata) of the ingestion — not observation values.

def _require_slice() -> None:
    if not rdb.available():
        raise HTTPException(status_code=503, detail="Robert-DB slice not baked.")


@app.get("/api/corpus/totals")
def api_corpus_totals() -> JSONResponse:
    _require_slice()
    return JSONResponse({"totals": rdb.totals(), "meta": rdb.meta()})


@app.get("/api/corpus/by_topic")
def api_corpus_by_topic() -> JSONResponse:
    _require_slice()
    return JSONResponse(rdb.by_topic())


@app.get("/api/corpus/by_decade")
def api_corpus_by_decade() -> JSONResponse:
    _require_slice()
    return JSONResponse(rdb.by_decade())


@app.get("/api/corpus/by_geography")
def api_corpus_by_geography() -> JSONResponse:
    _require_slice()
    return JSONResponse(rdb.by_geography())


@app.get("/api/corpus/quality")
def api_corpus_quality() -> JSONResponse:
    _require_slice()
    return JSONResponse(rdb.quality_two_axis())


@app.get("/api/tables")
def api_tables(
    q: str = "",
    topic: str = "",
    geo: str = "",
    year_from: int | None = None,
    year_to: int | None = None,
    page: int = 1,
) -> JSONResponse:
    """Paged, filtered browse over the enriched-table catalog."""
    _require_slice()
    return JSONResponse(
        rdb.search_tables(
            q=q, topic=topic, geo=geo,
            year_from=year_from, year_to=year_to, page=page,
        )
    )


@app.get("/api/concordances")
def api_concordances(limit: int = 60) -> JSONResponse:
    """Curated year-series / panel families (linked tables across years)."""
    _require_slice()
    return JSONResponse(rdb.concordances(limit=limit))


@app.get("/api/concordance/{cluster_id}")
def api_concordance(cluster_id: str) -> JSONResponse:
    """One concordance family with its member tables."""
    _require_slice()
    fam = rdb.concordance(cluster_id)
    if fam is None:
        raise HTTPException(status_code=404, detail=f"Unknown concordance: {cluster_id}")
    return JSONResponse(fam)
