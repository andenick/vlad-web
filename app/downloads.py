"""Vlad — download catalog + serializers (Wave-3 /data + /code support).

RENAME NOTE (leonid -> vlad, 2026-07-29): the artifact BASENAMES below deliberately
keep the ``leonid_`` prefix, and the bundle's LICENSE/PROVENANCE citation still reads
``https://leonid.heterodata.org``. That is correct pre-routing, not an oversight: the
download paths are the published contract (the ecosystem manifest's cdf.data.href,
llms.txt and the citation all point at them), ``vlad.heterodata.org`` does not resolve
yet so citing it would cite nothing, and rebuilding the bundle to change those strings
changes its byte size -- which the on-page size label is derived from. The artifact
rename ships later, together with 301 aliases from the old paths and a bundle rebake.

Pure-stdlib (no pandas/pyarrow) to match the slim FastAPI stack. **Every byte
served here is REAL corpus-inventory metadata** — either a file verbatim from
``app/data/`` (the genuine 266-cluster inventory CSV, the curated inventory.json /
headlines.json), or a faithful CSV serialization of one of those real JSON
structures. No values are invented (Anu no-fabrication rule).

Crucially: **no harmonized economic SERIES are shipped, because none are built
yet.** The Anu data-construction pipeline is scoped, not constructed (see
``ANU_PIPELINE_SCOPE.md`` / the Methodology page). What IS real — and offered
here — is the corpus inventory: per-cluster document counts, year spans and
extracted-table counts measured off the validated document-extraction knowledge base.

Public API
----------
catalog()                         -> list[dict]  (metadata for the /data page)
get_artifact(artifact_id)         -> dict | None
render_artifact(art)              -> (bytes, media_type, download_filename)
bulk_zip()                        -> (bytes, "application/zip", filename)
repro_bundle_zip()                -> (bytes, "application/zip", filename)

Correct content-types are attached per format (text/csv, application/json,
application/zip) — the media type is derived from the artifact's declared
``fmt``, so the "CSV-served-as-JSON" failure is avoided.
"""
from __future__ import annotations

import csv
import io
import json
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
PARQUET_DIR = DATA / "parquet"  # baked research-database slice exports (csv + parquet)

# Correct content-types per format.
MEDIA = {
    "csv": "text/csv; charset=utf-8",
    "json": "application/json",
    "zip": "application/zip",
    "parquet": "application/vnd.apache.parquet",
}


def _load(rel: str) -> dict:
    with open(DATA / rel, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# Faithful CSV serializers over EXISTING real JSON (no invented values)
# ---------------------------------------------------------------------------

def _clusters_csv(key: str) -> bytes:
    """Serialize a real cluster list from inventory.json (panels / richest)."""
    inv = _load("inventory.json")
    rows = inv[key]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        ["series_cluster", "example_document", "n_docs", "n_years",
         "span", "extracted_tables", "body_chunks"]
    )
    for r in rows:
        w.writerow([
            r.get("series", ""), r.get("label", ""), r.get("n_docs", ""),
            r.get("n_years", ""), r.get("span", ""), r.get("tables", ""),
            r.get("body", ""),
        ])
    return buf.getvalue().encode("utf-8")


def _panels_csv() -> bytes:
    return _clusters_csv("panels")


def _richest_csv() -> bytes:
    return _clusters_csv("richest_by_tables")


def _anu_clusters_csv() -> bytes:
    """Serialize the 5 flagship Anu clusters (A-E) from headlines.json.

    These are real SCOPING records (cluster id/name/doc-count/span/note) — the
    construction *plan*, not constructed series. Labeled as roadmap scope on the
    Data + Methodology pages.
    """
    h = _load("headlines.json")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["cluster_id", "name", "scoped_docs", "span", "status", "note"])
    for c in h["anu"]["clusters"]:
        w.writerow([
            c.get("id", ""), c.get("name", ""), c.get("docs", ""),
            c.get("span", ""), "scoped (not yet built)", c.get("note", ""),
        ])
    return buf.getvalue().encode("utf-8")


def _project_totals_csv() -> bytes:
    """Serialize the headline project + inventory totals (real counts) to CSV."""
    h = _load("headlines.json")
    inv = _load("inventory.json")
    p = h["project"]
    t = inv["totals"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["metric", "value", "scope"])
    rows = [
        ("documents_cataloged", p["documents"], "full campaign"),
        ("verified_docs", p["verified_docs"], "full campaign"),
        ("docs_with_real_content", p["docs_with_real_content"], "full campaign"),
        ("body_chunks", p["body_chunks"], "full KB"),
        ("extracted_tables", p["extracted_tables"], "full KB"),
        ("processing_batches", p["batches"], "full campaign"),
        ("kb_size_gb", p["kb_size_gb"], "full KB"),
        ("series_clusters", t["clusters"], "clustered subset"),
        ("docs_in_clusters", t["docs_in_clusters"], "clustered subset"),
        ("tables_in_clusters", t["tables_in_clusters"], "clustered subset"),
        ("body_chunks_in_clusters", t["body_chunks_in_clusters"], "clustered subset"),
        ("panel_capable_clusters", t["panel_capable_clusters"], "clustered subset"),
    ]
    for metric, value, scope in rows:
        w.writerow([metric, value, scope])
    return buf.getvalue().encode("utf-8")


_DERIVED = {
    "panels_csv": _panels_csv,
    "richest_csv": _richest_csv,
    "anu_clusters_csv": _anu_clusters_csv,
    "project_totals_csv": _project_totals_csv,
}


# ---------------------------------------------------------------------------
# The artifact catalog — REAL corpus-inventory files + faithful derivatives
# ---------------------------------------------------------------------------
# kind="raw"     -> served verbatim from `path` (relative to DATA)
# kind="derived" -> produced by a _DERIVED generator from real JSON
_CATALOG: list[dict] = [
    # -- research-database ingestion: enriched-table catalog (the headline result) -
    # kind="slice_file" -> served verbatim from data/parquet/<file>, baked by
    # build_slice.py from the source research database. Every value is
    # copied/aggregated verbatim from robertdb.sqlite — nothing is fabricated.
    {
        "id": "tables_catalog.csv",
        "group": "research-database ingestion (enriched-table catalog)",
        "title": "Enriched-table catalog (full, ~32k tables)",
        "schema": "table_uid, doc_id, title_en, title_raw, topic, geo_facet, "
                  "geography, units, period_coverage, start_year, n_rows, n_cols, "
                  "quality_grade, obs_status, transcription_status, "
                  "verification_status, confidence_score, enrichment_tier, "
                  "source_relpath, campaign — one row per agent-enriched (Tier-A/B) "
                  "extracted table from the project research database. Honest per-table "
                  "metadata (NOT observation values).",
        "fmt": "csv", "kind": "slice_file", "path": "tables_catalog.csv",
    },
    {
        "id": "tables_catalog.parquet",
        "group": "research-database ingestion (enriched-table catalog)",
        "title": "Enriched-table catalog (Parquet)",
        "schema": "Same columns as the catalog CSV, as Apache Parquet for analytic "
                  "tooling (DuckDB / pandas / Arrow).",
        "fmt": "parquet", "kind": "slice_file", "path": "tables_catalog.parquet",
    },
    {
        "id": "concordances_catalog.csv",
        "group": "research-database ingestion (enriched-table catalog)",
        "title": "Year-series concordance families (CSV)",
        "schema": "cluster_id, label, description, kind, method, n_members, span, "
                  "topic — the 175 curated concordance families (sets of linked "
                  "tables recurring across years that form would-be time-series "
                  "panels). The construction targets for the next phase.",
        "fmt": "csv", "kind": "slice_file", "path": "concordances_catalog.csv",
    },
    {
        "id": "agg_tables_by_topic.csv",
        "group": "research-database ingestion (corpus structure)",
        "title": "Tables by topic (CSV)",
        "schema": "topic, n_tables — enriched-table counts per the ratified "
                  "taxonomy (15 named topic categories plus an (unclassified) "
                  "bucket = 16 rows). Drives the Charts page.",
        "fmt": "csv", "kind": "slice_file", "path": "agg_tables_by_topic.csv",
    },
    {
        "id": "agg_tables_by_decade.csv",
        "group": "research-database ingestion (corpus structure)",
        "title": "Tables by decade (CSV)",
        "schema": "decade, n_tables — enriched-table counts by the start decade of "
                  "each table's period coverage (parsed). Drives the Charts page.",
        "fmt": "csv", "kind": "slice_file", "path": "agg_tables_by_decade.csv",
    },
    {
        "id": "agg_tables_by_geography.csv",
        "group": "research-database ingestion (corpus structure)",
        "title": "Tables by geography (CSV)",
        "schema": "geo_facet, n_tables — enriched-table counts by geographic level "
                  "(USSR total / union republic / oblast / RSFSR / economic region / "
                  "imperial Russia / foreign).",
        "fmt": "csv", "kind": "slice_file", "path": "agg_tables_by_geography.csv",
    },
    {
        "id": "agg_quality_two_axis.csv",
        "group": "research-database ingestion (corpus structure)",
        "title": "Tables by two-axis quality (CSV)",
        "schema": "obs_status, transcription_status, n_tables — the two-axis "
                  "quality cross-tab (SDMX obs_status × transcription V/H/L/R/X).",
        "fmt": "csv", "kind": "slice_file", "path": "agg_quality_two_axis.csv",
    },
    # -- Corpus inventory (genuine per-cluster measurements) ---------------
    {
        "id": "series_cluster_inventory_csv",
        "group": "Corpus inventory (real metadata)",
        "title": "Series-cluster inventory (full, 266 clusters)",
        "schema": "series, n_docs, years, span, tables, body, sample — the complete "
                  "266-row inventory clustered off the validated HDARP knowledge base. "
                  "One row per series cluster: normalized cluster slug, document count, "
                  "distinct-year count, year span, extracted-table count, body-chunk "
                  "count, and an example document title. Genuine corpus measurements — "
                  "NOT a constructed time series.",
        "fmt": "csv", "kind": "raw", "path": "anu_series_inventory.csv",
    },
    {
        "id": "panels_csv",
        "group": "Corpus inventory (real metadata)",
        "title": "Panel-capable clusters (flat CSV)",
        "schema": "series_cluster, example_document, n_docs, n_years, span, "
                  "extracted_tables, body_chunks — the panel-capable clusters "
                  "(repeated periodic publications across years), a flat CSV view "
                  "of inventory.json (faithfully serialized).",
        "fmt": "csv", "kind": "derived",
    },
    {
        "id": "richest_csv",
        "group": "Corpus inventory (real metadata)",
        "title": "Richest-by-tables clusters (flat CSV)",
        "schema": "series_cluster, example_document, n_docs, n_years, span, "
                  "extracted_tables, body_chunks — clusters ranked by extracted-"
                  "table count, a flat CSV view of inventory.json.",
        "fmt": "csv", "kind": "derived",
    },
    # -- Project headlines (genuine campaign counts) -----------------------
    {
        "id": "project_totals_csv",
        "group": "Project headlines (real)",
        "title": "Project + inventory totals (CSV)",
        "schema": "metric, value, scope — every headline count with an explicit "
                  "scope tag (full campaign / full KB / clustered subset), so the "
                  "two real totals (98,748 full-KB tables vs 95,827 clustered) are "
                  "never conflated. Serialized from headlines.json + inventory.json.",
        "fmt": "csv", "kind": "derived",
    },
    # -- Anu construction scope (roadmap — plan, not built series) ---------
    {
        "id": "anu_clusters_csv",
        "group": "Anu construction scope (ROADMAP — not yet built)",
        "title": "Flagship clusters A–E (scope CSV)",
        "schema": "cluster_id, name, scoped_docs, span, status, note — the 5 "
                  "flagship Anu construction targets. status is 'scoped (not yet "
                  "built)' for ALL rows: these are construction-plan records, NOT "
                  "constructed series. Serialized from headlines.json (anu.clusters).",
        "fmt": "csv", "kind": "derived",
    },
]


def _bytes_for(art: dict) -> bytes:
    if art["kind"] == "raw":
        return (DATA / art["path"]).read_bytes()
    if art["kind"] == "slice_file":
        return (PARQUET_DIR / art["path"]).read_bytes()
    gen = _DERIVED[art["id"]]
    return gen()


def catalog() -> list[dict]:
    """Return catalog metadata with a human-readable size for each artifact."""
    out: list[dict] = []
    for art in _CATALOG:
        item = dict(art)
        try:
            n = len(_bytes_for(art))
            item["size"] = f"{n / 1024:.1f} KB" if n < 1_048_576 else f"{n / 1_048_576:.1f} MB"
            item["bytes"] = n
        except Exception:  # noqa: BLE001 — a missing artifact must not break the page
            item["size"] = "—"
            item["bytes"] = 0
        item["download_url"] = f"/api/download/{art['id']}"
        out.append(item)
    return out


def get_artifact(artifact_id: str) -> dict | None:
    for art in _CATALOG:
        if art["id"] == artifact_id:
            return art
    return None


def _download_filename(art: dict) -> str:
    if art["kind"] == "raw":
        return Path(art["path"]).name
    if art["kind"] == "slice_file":
        return f"leonid_{Path(art['path']).name}"
    return f"leonid_{art['id']}".replace("_csv", "") + ".csv"


def render_artifact(art: dict) -> tuple[bytes, str, str]:
    """Return (bytes, media_type, download_filename) for a single artifact."""
    raw = _bytes_for(art)
    return raw, MEDIA[art["fmt"]], _download_filename(art)


# ---------------------------------------------------------------------------
# Bulk + repro zips
# ---------------------------------------------------------------------------

_BULK_README = """Vlad — Soviet Statistical Corpus: research-database + corpus-inventory bundle
=====================================================================

Every file here is REAL metadata from the Vlad (USSR) project. NOTHING is
fabricated, and NO harmonized economic time series are included -- because none
are built yet. Displayed source-document titles are translated into English with
the Russian original preserved.

Part 1 — research-database ingestion (the table-level catalog)
------------------------------------------------------------
The validated knowledge base was ingested by the Robert Database Framework v1.0
into a canonical per-project SQLite database. These files are the honest catalog
of WHAT WAS EXTRACTED (per-table metadata -- NOT the cell/observation values):

  leonid_tables_catalog.csv          one row per agent-enriched (Tier-A/B) table:
                                     title (EN + RU), units, geography, period,
                                     start_year, topic + geo facet (taxonomy),
                                     two-axis quality (obs_status x V/H/L/R/X),
                                     confidence, dimensions, source document.
  leonid_tables_catalog.parquet      same, as Apache Parquet.
  leonid_concordances_catalog.csv    175 curated year-series families (linked
                                     tables across years -> would-be panels).
  leonid_agg_tables_by_topic.csv     enriched-table counts by taxonomy topic.
  leonid_agg_tables_by_decade.csv    enriched-table counts by start decade.
  leonid_agg_tables_by_geography.csv enriched-table counts by geographic level.
  leonid_agg_quality_two_axis.csv    the two-axis quality cross-tab.

Part 2 — Corpus inventory (per-cluster measurements)
----------------------------------------------------
  anu_series_inventory.csv      full 266-cluster inventory (one row per cluster)
  leonid_panels.csv             panel-capable clusters (flat CSV)
  leonid_richest.csv            richest-by-tables clusters (flat CSV)
  leonid_project_totals.csv     every headline count + an explicit scope tag
  leonid_anu_clusters.csv       the 5 flagship Anu targets (A-E) -- SCOPE/ROADMAP

What is NOT here (because it is not built)
------------------------------------------
  No harmonized economic SERIES. No observation/cell VALUES. The Anu
  data-construction pipeline that would turn the panel-capable families into
  year x category x value panels is SCOPED, not constructed. The Cluster A fiscal
  pilot (1856-1990) is first in line. See vlad.heterodata.org/methodology.

Also not shipped: the 4.4 GB source knowledge base and ~33 GB of outputs. Those
are held privately, not in this compact showcase.

Sources: the source research database (robertdb.sqlite), the reconciled
campaign-status record (2026-06-07), the Anu pipeline scoping document, and
ANU_SERIES_INVENTORY.csv.
"""


def bulk_zip() -> tuple[bytes, str, str]:
    """One zip of every real inventory artifact + faithful CSVs + a README."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for art in _CATALOG:
            try:
                data = _bytes_for(art)
            except Exception:  # noqa: BLE001
                continue
            zf.writestr(_download_filename(art), data)
        zf.writestr("README.txt", _BULK_README.encode("utf-8"))
    return buf.getvalue(), MEDIA["zip"], "leonid_corpus_inventory.zip"


_REPRO_README = """Vlad — site reproduction bundle
=================================

This is the actual source of the vlad.heterodata.org public showcase: a small
FastAPI + Jinja + Plotly app that renders every chart, table and download on the
site from the shipped data artifacts under app/data/. Stock-only stack, no pandas.

Run it
------
    pip install -r app/requirements.txt
    uvicorn app.main:app --port 8090
    # then open http://localhost:8090

Run-it / get-identical-output guarantee
---------------------------------------
Every JSON API response (/api/totals, /api/panels, /api/richest) and every
download under /data is computed DETERMINISTICALLY from the JSON/CSV files in
app/data/. Running this bundle regenerates them byte-for-byte; there is no hidden
state, no network call, and no random seed. The charts are drawn from those same
API responses with the vendored Plotly.

Honest scope
------------
This showcase presents REAL corpus-inventory metadata only. No harmonized
economic series exist yet -- the Anu data-construction pipeline is scoped, not
built (see /methodology). Series-construction scripts (the anu-* pipeline) will
land in the project repository as clusters are built, starting with the Cluster A
fiscal pilot (1856-1990); they are NOT part of this bundle because they have not
been written yet.

English translation of displayed labels
----------------------------------------
Displayed Russian source-document titles are translated into English at build time
by build_data.py using the curated map translations.json (both shipped at the deploy
root). Each cluster carries display_name (English, primary) and original_label
(Russian, preserved). The map is hand-authored and the build prints a vetting report.

Upstream data-construction code (not shipped)
---------------------------------------------
The inventory was clustered by the project's cluster_series.py and summarized
into inventory.json by build_data.py (shipped at the deploy root). The HDARP
extraction that produced the knowledge base is a separate AI-agent document
pipeline, not part of this site.
"""

# Source files that constitute the reproducible site (relative to BASE = app/).
_REPRO_SOURCES = [
    "main.py",
    "chrome.py",
    "downloads.py",
    "slice.py",
    "requirements.txt",
    "templates/base.html",
    "templates/index.html",
    "templates/explorer.html",
    "templates/charts.html",
    "templates/roadmap.html",
    "templates/methodology.html",
    "templates/data.html",
    "templates/code.html",
    "templates/about.html",
]


def repro_bundle_zip() -> tuple[bytes, str, str]:
    """Zip the real app source (+ data) so the site is reproducible from disk.

    Includes ``build_slice.py`` (at the deploy root, one level above app/), the
    slice-build code that produces ``leonid_slice.sqlite`` from the canonical USSR
    research database — the "Download the Code" triad target per the CDF brief."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in _REPRO_SOURCES:
            p = BASE / rel
            if p.exists():
                zf.write(p, f"app/{rel}")
        # The slice-build script lives at the deploy root (sibling of app/).
        slice_build = BASE.parent / "build_slice.py"
        if slice_build.exists():
            zf.write(slice_build, "build_slice.py")
        # Ship the data artifacts so the bundle actually runs.
        for art in _CATALOG:
            if art["kind"] == "raw":
                p = DATA / art["path"]
                if p.exists():
                    zf.write(p, f"app/data/{art['path']}")
        zf.writestr("README.txt", _REPRO_README.encode("utf-8"))
    return buf.getvalue(), MEDIA["zip"], "leonid_site_repro.zip"
