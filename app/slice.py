"""Vlad — read-only access to the baked research-database public slice.

The slice (``app/data/leonid_slice.sqlite``) is produced by ``build_slice.py`` from
the canonical project research database. It carries the honest **table-level catalog** of
the research-database ingestion (one row per enriched extracted table) plus corpus-structure
aggregates, the curated year-series concordance families, and the ratified taxonomy.

Stdlib ``sqlite3`` only — no duckdb/pandas at runtime, keeping the Vlad container
slim. Every value served from here is copied or aggregated verbatim from the research
database; nothing is fabricated.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent
SLICE_DB = BASE / "data" / "leonid_slice.sqlite"


def available() -> bool:
    return SLICE_DB.exists()


def _con() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{SLICE_DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def rows(sql: str, params: tuple = ()) -> list[dict]:
    con = _con()
    try:
        cur = con.execute(sql, params)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        con.close()


def one(sql: str, params: tuple = ()) -> dict | None:
    r = rows(sql, params)
    return r[0] if r else None


# ---------------------------------------------------------------------------
# Corpus-structure aggregates (drive the /charts page)
# ---------------------------------------------------------------------------

def by_topic() -> list[dict]:
    return rows("SELECT topic, n_tables FROM agg_tables_by_topic ORDER BY n_tables DESC")


def by_decade() -> list[dict]:
    return rows("SELECT decade, n_tables FROM agg_tables_by_decade ORDER BY decade")


def by_geography() -> list[dict]:
    return rows("SELECT geo_facet, n_tables FROM agg_tables_by_geography ORDER BY n_tables DESC")


def quality_two_axis() -> list[dict]:
    return rows(
        "SELECT obs_status, transcription_status, n_tables "
        "FROM agg_quality_two_axis ORDER BY n_tables DESC"
    )


def meta() -> dict:
    return {r["key"]: r["value"] for r in rows("SELECT key, value FROM slice_meta")}


def totals() -> dict:
    m = meta()
    return {
        "enriched_tables": int(m.get("n_enriched_tables", 0)),
        "concordances": int(m.get("n_concordances", 0)),
        "taxonomy_terms": int(m.get("n_taxonomy_terms", 0)),
        "topics": len(by_topic()),
        "classified_tables": one(
            "SELECT COUNT(*) AS n FROM tables_catalog WHERE topic IS NOT NULL"
        )["n"],
        "with_units": one(
            "SELECT COUNT(*) AS n FROM tables_catalog WHERE units IS NOT NULL AND units<>''"
        )["n"],
        "year_min": one("SELECT MIN(start_year) AS y FROM tables_catalog")["y"],
        "year_max": one("SELECT MAX(start_year) AS y FROM tables_catalog")["y"],
        "built_at": m.get("slice_built_at", ""),
    }


# ---------------------------------------------------------------------------
# Table-level catalog browse (drives /explorer)
# ---------------------------------------------------------------------------

_PAGE_SIZE = 50


def topics() -> list[str]:
    return [r["topic"] for r in rows(
        "SELECT DISTINCT topic FROM tables_catalog WHERE topic IS NOT NULL ORDER BY topic")]


def geographies() -> list[str]:
    return [r["geo_facet"] for r in rows(
        "SELECT DISTINCT geo_facet FROM tables_catalog WHERE geo_facet IS NOT NULL "
        "ORDER BY geo_facet")]


def search_tables(
    q: str = "",
    topic: str = "",
    geo: str = "",
    year_from: int | None = None,
    year_to: int | None = None,
    page: int = 1,
) -> dict:
    """Paged, filtered browse over the enriched-table catalog."""
    where: list[str] = []
    params: list = []
    if q:
        where.append("(title_en LIKE ? OR title_raw LIKE ? OR geography LIKE ? OR units LIKE ?)")
        like = f"%{q}%"
        params += [like, like, like, like]
    if topic:
        # "(unclassified)" is the residual bucket for tables the taxonomy did not
        # classify (topic IS NULL). It is offered as the 16th option in the Explorer
        # topic filter alongside the 15 named categories, so the filter reconciles
        # with the 16-row corpus-structure aggregate.
        if topic == "(unclassified)":
            where.append("(topic IS NULL OR topic = '')")
        else:
            where.append("topic = ?")
            params.append(topic)
    if geo:
        where.append("geo_facet = ?")
        params.append(geo)
    if year_from is not None:
        where.append("start_year >= ?")
        params.append(year_from)
    if year_to is not None:
        where.append("start_year <= ?")
        params.append(year_to)
    wsql = (" WHERE " + " AND ".join(where)) if where else ""

    total = one(f"SELECT COUNT(*) AS n FROM tables_catalog{wsql}", tuple(params))["n"]
    page = max(1, page)
    offset = (page - 1) * _PAGE_SIZE
    items = rows(
        f"""SELECT table_uid, title_en, title_raw, topic, geo_facet, geography,
                   units, period_coverage, start_year, n_rows, n_cols,
                   quality_grade, obs_status, transcription_status,
                   verification_status, confidence_score, doc_id, source_relpath
            FROM tables_catalog{wsql}
            ORDER BY (title_en IS NULL), start_year, title_en
            LIMIT ? OFFSET ?""",
        tuple(params) + (_PAGE_SIZE, offset),
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": _PAGE_SIZE,
        "pages": (total + _PAGE_SIZE - 1) // _PAGE_SIZE,
    }


# ---------------------------------------------------------------------------
# Concordance (year-series / panel) families
# ---------------------------------------------------------------------------

def concordances(limit: int = 60) -> list[dict]:
    return rows(
        "SELECT cluster_id, label, description, kind, method, n_members, span, topic "
        "FROM concordances_catalog ORDER BY n_members DESC, cluster_id LIMIT ?",
        (limit,),
    )


def concordance(cluster_id: str) -> dict | None:
    head = one(
        "SELECT cluster_id, label, description, kind, method, n_members, span, topic "
        "FROM concordances_catalog WHERE cluster_id = ?",
        (cluster_id,),
    )
    if head is None:
        return None
    members = rows(
        "SELECT table_uid, title_en, period_coverage, start_year, geography, units, "
        "n_rows, n_cols FROM concordance_members WHERE cluster_id = ? "
        "ORDER BY (start_year IS NULL), start_year, ordering_key",
        (cluster_id,),
    )
    head["members"] = members
    return head
