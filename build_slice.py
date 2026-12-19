"""Vlad — bake the public research-database slice from the project research database.

Reads the canonical per-project research database produced by the Robert Database
Framework (``robertdb.sqlite``) and bakes a small,
read-only **public slice** the Vlad site serves:

    app/data/leonid_slice.sqlite     (stdlib sqlite3 at runtime — no duckdb dep)
    app/data/parquet/*.parquet       (baked Parquet downloads — no pyarrow at runtime)
    app/data/parquet/*.csv           (baked CSV downloads)

What the slice contains (ALL REAL — nothing fabricated):

  * ``tables_catalog``  — one row per **enriched** (Tier-A/B) extracted table: the
    honest table-level metadata the research-database framework recovered (English + Russian
    title, units, geography, period coverage, parsed start year, topic + geography
    taxonomy, the two-axis quality model, confidence, dimensions, source document).
  * ``agg_tables_by_topic`` / ``agg_tables_by_decade`` / ``agg_tables_by_geography``
    / ``agg_quality_two_axis`` — genuine corpus-structure aggregates (counts).
  * ``concordances_catalog`` + ``concordance_members`` — the curated year-series /
    panel families (linked tables that constitute a would-be time-series panel).
  * ``taxonomy_terms`` — the ratified 16-category USSR statistical taxonomy.
  * ``slice_meta`` — provenance + build stamp.

NO observation VALUES are shipped (the 4.4 GB knowledge base stays in the project
repo). What ships is the honest *catalog* of what was extracted: the result of the
research-database ingestion. No values, dates, names, or counts are invented — every row is
copied or aggregated verbatim from the research database.

Run (from the repository root):
    PYTHONIOENCODING=utf-8 python build_slice.py \
        --robertdb /path/to/robertdb.sqlite
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import io
import os
import re
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent
APP_DATA = BASE / "app" / "data"
SLICE_DB = APP_DATA / "leonid_slice.sqlite"
PARQUET_DIR = APP_DATA / "parquet"

# Default location of the source database; override with --robertdb or ROBERTDB_PATH.
_DEFAULT_ROBERTDB = Path(os.environ.get("ROBERTDB_PATH") or "robertdb.sqlite")

# Enriched tiers count as "ingested table metadata recovered". Tier C is
# mechanical-only (no human/agent-recovered title/units) — excluded from the
# public catalog so every shown row has honest enrichment.
_ENRICHED_TIERS = ("A", "B")

_YEAR_RE = re.compile(r"(1[5-9]\d\d|20[0-2]\d)")


def _start_year(period_coverage: str | None) -> int | None:
    """First plausible 4-digit year in a period-coverage string, else None."""
    if not period_coverage:
        return None
    m = _YEAR_RE.search(period_coverage)
    return int(m.group(1)) if m else None


def _root_term(term_id: str, parents: dict[str, str]) -> str:
    seen: set[str] = set()
    cur = term_id
    while cur in parents and parents[cur] and parents[cur] in parents and cur not in seen:
        seen.add(cur)
        cur = parents[cur]
    return cur


def build(robertdb: Path) -> dict:
    if not robertdb.exists():
        raise SystemExit(f"Robert DB not found: {robertdb}")
    APP_DATA.mkdir(parents=True, exist_ok=True)
    PARQUET_DIR.mkdir(parents=True, exist_ok=True)
    if SLICE_DB.exists():
        SLICE_DB.unlink()

    src = sqlite3.connect(str(robertdb))
    src.row_factory = sqlite3.Row
    sc = src.cursor()

    # ---- taxonomy: term -> (parent, label) and root rollups ----------------
    term_rows = list(sc.execute(
        "SELECT term_id, parent_term_id, label, definition, ratified FROM taxonomy_terms"
    ))
    parents = {r["term_id"]: (r["parent_term_id"] or "") for r in term_rows}
    labels = {r["term_id"]: r["label"] for r in term_rows}
    GEO_ROOT = "USR-X-0062"  # the "Geography (facet)" root

    # table_uid -> (topic_label, geo_facet_label)
    topic_of: dict[str, str] = {}
    geo_facet_of: dict[str, str] = {}
    for uid, term in sc.execute("SELECT table_uid, term_id FROM table_taxonomy"):
        root = _root_term(term, parents)
        lbl = labels.get(term, "")
        if root == GEO_ROOT:
            geo_facet_of.setdefault(uid, labels.get(root if root == term else term, lbl))
            # prefer the specific geo level label
            geo_facet_of[uid] = labels.get(term, lbl)
        else:
            # prefer the most specific topic child; keep first non-geo topic root label
            topic_of.setdefault(uid, labels.get(root, lbl))

    # ---- build the slice DB ------------------------------------------------
    dst = sqlite3.connect(str(SLICE_DB))
    dc = dst.cursor()
    dc.executescript(
        """
        CREATE TABLE tables_catalog (
            table_uid TEXT PRIMARY KEY,
            doc_id TEXT,
            title_en TEXT,
            title_raw TEXT,
            topic TEXT,
            geo_facet TEXT,
            geography TEXT,
            units TEXT,
            period_coverage TEXT,
            start_year INTEGER,
            n_rows INTEGER,
            n_cols INTEGER,
            quality_grade TEXT,
            obs_status TEXT,
            transcription_status TEXT,
            verification_status TEXT,
            confidence_score REAL,
            enrichment_tier TEXT,
            source_relpath TEXT,
            campaign TEXT
        );
        CREATE TABLE agg_tables_by_topic (topic TEXT, n_tables INTEGER);
        CREATE TABLE agg_tables_by_decade (decade INTEGER, n_tables INTEGER);
        CREATE TABLE agg_tables_by_geography (geo_facet TEXT, n_tables INTEGER);
        CREATE TABLE agg_quality_two_axis (
            obs_status TEXT, transcription_status TEXT, n_tables INTEGER
        );
        CREATE TABLE concordances_catalog (
            cluster_id TEXT PRIMARY KEY, label TEXT, description TEXT,
            kind TEXT, method TEXT, n_members INTEGER,
            span TEXT, topic TEXT
        );
        CREATE TABLE concordance_members (
            cluster_id TEXT, table_uid TEXT, ordering_key TEXT,
            title_en TEXT, period_coverage TEXT, start_year INTEGER,
            geography TEXT, units TEXT, n_rows INTEGER, n_cols INTEGER
        );
        CREATE TABLE taxonomy_terms (
            term_id TEXT PRIMARY KEY, parent_term_id TEXT, label TEXT,
            definition TEXT, ratified INTEGER
        );
        CREATE TABLE slice_meta (key TEXT PRIMARY KEY, value TEXT);
        """
    )

    # taxonomy_terms (verbatim)
    dc.executemany(
        "INSERT INTO taxonomy_terms VALUES (?,?,?,?,?)",
        [(r["term_id"], r["parent_term_id"], r["label"], r["definition"], r["ratified"])
         for r in term_rows],
    )

    # tables_catalog (enriched only)
    placeholders = ",".join("?" for _ in _ENRICHED_TIERS)
    cat_rows = list(sc.execute(
        f"""SELECT table_uid, doc_id, title_en, title_raw, geography, units,
                   period_coverage, n_rows, n_cols, quality_grade, obs_status,
                   transcription_status, verification_status, confidence_score,
                   enrichment_tier, source_relpath, campaign
            FROM xtables
            WHERE enrichment_tier IN ({placeholders})
              AND parse_status <> 'marker_no_tables'""",
        _ENRICHED_TIERS,
    ))
    n_catalog = 0
    for r in cat_rows:
        uid = r["table_uid"]
        sy = _start_year(r["period_coverage"])
        dc.execute(
            "INSERT INTO tables_catalog VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                uid, r["doc_id"], r["title_en"], r["title_raw"],
                topic_of.get(uid), geo_facet_of.get(uid), r["geography"], r["units"],
                r["period_coverage"], sy, r["n_rows"], r["n_cols"],
                r["quality_grade"], r["obs_status"], r["transcription_status"],
                r["verification_status"], r["confidence_score"], r["enrichment_tier"],
                r["source_relpath"], r["campaign"],
            ),
        )
        n_catalog += 1

    # aggregates (computed from the catalog so they always reconcile with it)
    dc.execute(
        "INSERT INTO agg_tables_by_topic SELECT COALESCE(topic,'(unclassified)'), "
        "COUNT(*) FROM tables_catalog GROUP BY 1 ORDER BY 2 DESC"
    )
    dc.execute(
        "INSERT INTO agg_tables_by_decade SELECT (start_year/10)*10, COUNT(*) "
        "FROM tables_catalog WHERE start_year IS NOT NULL GROUP BY 1 ORDER BY 1"
    )
    dc.execute(
        "INSERT INTO agg_tables_by_geography SELECT COALESCE(geo_facet,'(unclassified)'), "
        "COUNT(*) FROM tables_catalog GROUP BY 1 ORDER BY 2 DESC"
    )
    dc.execute(
        "INSERT INTO agg_quality_two_axis SELECT COALESCE(obs_status,'(none)'), "
        "COALESCE(transcription_status,'(none)'), COUNT(*) FROM tables_catalog "
        "GROUP BY 1,2 ORDER BY 3 DESC"
    )

    # concordances + members (joined to catalog-grade metadata)
    conc_rows = list(sc.execute(
        "SELECT cluster_id, label, description, kind, method FROM concordances"
    ))
    member_rows = list(sc.execute(
        """SELECT m.cluster_id, m.table_uid, m.ordering_key,
                  x.title_en, x.period_coverage, x.geography, x.units, x.n_rows, x.n_cols
           FROM concordance_members m
           JOIN xtables x ON x.table_uid = m.table_uid"""
    ))
    members_by_cluster: dict[str, list] = {}
    for r in member_rows:
        sy = _start_year(r["period_coverage"])
        members_by_cluster.setdefault(r["cluster_id"], []).append(r)
        dc.execute(
            "INSERT INTO concordance_members VALUES (?,?,?,?,?,?,?,?,?,?)",
            (r["cluster_id"], r["table_uid"], r["ordering_key"], r["title_en"],
             r["period_coverage"], sy, r["geography"], r["units"], r["n_rows"], r["n_cols"]),
        )
    for r in conc_rows:
        mem = members_by_cluster.get(r["cluster_id"], [])
        years = [_start_year(m["period_coverage"]) for m in mem]
        years = [y for y in years if y]
        span = f"{min(years)}–{max(years)}" if years else ""
        # topic of the cluster = the modal topic of its members
        topics = [topic_of.get(m["table_uid"]) for m in mem if topic_of.get(m["table_uid"])]
        topic = max(set(topics), key=topics.count) if topics else None
        dc.execute(
            "INSERT INTO concordances_catalog VALUES (?,?,?,?,?,?,?,?)",
            (r["cluster_id"], r["label"], r["description"], r["kind"], r["method"],
             len(mem), span, topic),
        )

    # slice_meta — provenance + reconciliation stamp
    src_meta = {k: v for k, v in sc.execute("SELECT key, value FROM meta")}
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {
        "slice_built_at": now,
        "robertdb_framework": src_meta.get("framework_version", ""),
        "robertdb_schema": src_meta.get("schema_version", ""),
        "robertdb_created_at": src_meta.get("created_at", ""),
        "project": src_meta.get("project", "USSR"),
        "project_code": src_meta.get("project_code", "USR"),
        "source": "research-database research database (robertdb.sqlite) "
                  "(Robert Database Framework v1.0)",
        "n_enriched_tables": str(n_catalog),
        "n_concordances": str(len(conc_rows)),
        "n_taxonomy_terms": str(len(term_rows)),
        "enrichment_tiers_included": ",".join(_ENRICHED_TIERS),
        "note": "Public catalog of the project research database ingestion: honest per-table "
                "metadata (NOT observation values). Tier-C mechanical-only tables are "
                "excluded. No values are fabricated.",
    }
    dc.executemany("INSERT INTO slice_meta VALUES (?,?)", list(meta.items()))

    # indexes for the runtime queries
    dc.executescript(
        """
        CREATE INDEX ix_cat_topic ON tables_catalog(topic);
        CREATE INDEX ix_cat_geo ON tables_catalog(geo_facet);
        CREATE INDEX ix_cat_year ON tables_catalog(start_year);
        CREATE INDEX ix_cat_grade ON tables_catalog(quality_grade);
        CREATE INDEX ix_mem_cluster ON concordance_members(cluster_id);
        """
    )
    dst.commit()

    # ---- bake static CSV + Parquet downloads -------------------------------
    _bake_downloads(dst)

    dst.close()
    src.close()
    return meta


def _bake_downloads(dst: sqlite3.Connection) -> None:
    """Write CSV (always) + Parquet (if pyarrow present) for downloadable tables."""
    try:
        import pyarrow as pa  # noqa: F401
        import pyarrow.parquet as pq
        have_pa = True
    except Exception:  # noqa: BLE001
        have_pa = False

    exports = [
        "tables_catalog",
        "agg_tables_by_topic",
        "agg_tables_by_decade",
        "agg_tables_by_geography",
        "agg_quality_two_axis",
        "concordances_catalog",
    ]
    cur = dst.cursor()
    for tbl in exports:
        cur.execute(f"SELECT * FROM {tbl}")
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        # CSV
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(cols)
        w.writerows(rows)
        (PARQUET_DIR / f"{tbl}.csv").write_text(buf.getvalue(), encoding="utf-8")
        # Parquet
        if have_pa:
            import pyarrow as pa
            import pyarrow.parquet as pq
            arrays = {c: [r[i] for r in rows] for i, c in enumerate(cols)}
            table = pa.table(arrays)
            pq.write_table(table, PARQUET_DIR / f"{tbl}.parquet")
    if not have_pa:
        print("  [warn] pyarrow not available — Parquet downloads NOT baked (CSV only)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Bake the Vlad public research-database slice.")
    ap.add_argument("--robertdb", type=Path, default=_DEFAULT_ROBERTDB,
                    help="Path to the source robertdb.sqlite "
                         "(default: $ROBERTDB_PATH, else ./robertdb.sqlite)")
    args = ap.parse_args()
    meta = build(args.robertdb)
    print("Baked Vlad slice:")
    print(f"  -> {SLICE_DB}")
    print(f"  -> {PARQUET_DIR}/ (csv + parquet)")
    for k in ("n_enriched_tables", "n_concordances", "n_taxonomy_terms", "slice_built_at"):
        print(f"  {k}: {meta[k]}")


if __name__ == "__main__":
    main()
