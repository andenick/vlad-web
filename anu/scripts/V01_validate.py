#!/usr/bin/env python3
"""V01 — Validate the shipped Vlad data artifacts against the registry contract.

Checks the artifacts this repo actually ships (stdlib only, no pandas needed):

  1. Inventory CSV (app/data/anu_series_inventory.csv)
       - exists, has the 7 contract columns, 266 rows
       - counts are non-negative integers; span is ^YYYY-YYYY$ or empty
       - rows sorted by (n_docs desc, tables desc) — the generator's order
  2. inventory.json (app/data/inventory.json)
       - totals recomputed FROM the CSV must match the declared totals:
         clusters, docs_in_clusters, tables_in_clusters,
         body_chunks_in_clusters, panel_capable_clusters
       - the top panels[] entry matches the CSV's top row
  3. headlines.json (app/data/headlines.json)
       - corpus fields present and non-negative
       - cross-artifact bound: clustered tables <= total extracted tables
  4. Public slice (app/data/parquet/)
       - expected aggregate/concordance artifacts present (csv + parquet)

Exits non-zero on any failure. Report written to anu/data/validation_report.txt.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent          # anu/
APP_DATA = PKG.parent / "app" / "data"
INV_CSV = APP_DATA / "anu_series_inventory.csv"
INV_JSON = APP_DATA / "inventory.json"
HEADLINES = APP_DATA / "headlines.json"
PARQUET = APP_DATA / "parquet"

EXPECTED_PARQUET = [
    "agg_quality_two_axis", "agg_tables_by_decade", "agg_tables_by_geography",
    "agg_tables_by_topic", "concordances_catalog", "tables_catalog",
]

failures: list[str] = []
notes: list[str] = []


def check(cond: bool, msg: str) -> None:
    (notes if cond else failures).append(("PASS  " if cond else "FAIL  ") + msg)


def main() -> int:
    # ---- 1. inventory CSV ------------------------------------------------
    if not INV_CSV.exists():
        sys.exit(f"missing {INV_CSV}")
    with open(INV_CSV, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        rows = list(reader)

    check(cols == ["series", "n_docs", "years", "span", "tables", "body", "sample"],
          f"inventory columns match contract (got {cols})")
    check(len(rows) == 266, f"inventory has 266 cluster rows (got {len(rows)})")

    bad_counts = 0
    bad_span = 0
    for i, r in enumerate(rows):
        for fld in ("n_docs", "years", "tables", "body"):
            v = (r.get(fld) or "").strip()
            if not re.fullmatch(r"\d+", v):
                bad_counts += 1
        span = (r.get("span") or "").strip()
        if span and not re.fullmatch(r"(1[6789]\d\d|20[0-2]\d)-(1[6789]\d\d|20[0-2]\d)", span):
            bad_span += 1
    check(bad_counts == 0, f"all count fields are non-negative integers ({bad_counts} bad)")
    check(bad_span == 0, f"all spans are ^YYYY-YYYY$ or empty ({bad_span} bad)")

    keys = [(-int(r["n_docs"]), -int(r["tables"])) for r in rows]
    check(keys == sorted(keys), "rows sorted by (n_docs desc, tables desc)")

    csv_totals = {
        "clusters": len(rows),
        "docs": sum(int(r["n_docs"]) for r in rows),
        "tables": sum(int(r["tables"]) for r in rows),
        "body": sum(int(r["body"]) for r in rows),
    }

    # ---- 2. inventory.json ----------------------------------------------
    inv = json.loads(INV_JSON.read_text(encoding="utf-8"))
    t = inv.get("totals", {})
    check(t.get("clusters") == csv_totals["clusters"],
          f"totals.clusters: json {t.get('clusters')} == csv {csv_totals['clusters']}")
    check(t.get("docs_in_clusters") == csv_totals["docs"],
          f"totals.docs_in_clusters: json {t.get('docs_in_clusters')} == csv {csv_totals['docs']}")
    check(t.get("tables_in_clusters") == csv_totals["tables"],
          f"totals.tables_in_clusters: json {t.get('tables_in_clusters')} == csv {csv_totals['tables']}")
    check(t.get("body_chunks_in_clusters") == csv_totals["body"],
          f"totals.body_chunks_in_clusters: json {t.get('body_chunks_in_clusters')} == csv {csv_totals['body']}")
    span_years = sum(1 for r in rows if (r.get("span") or "").strip() and int(r["years"]) >= 2)
    ndocs2 = sum(1 for r in rows if int(r["n_docs"]) >= 2)
    check(t.get("panel_capable_clusters") == span_years,
          f"totals.panel_capable_clusters: json {t.get('panel_capable_clusters')} == csv "
          f"span-and-multi-year clusters {span_years} (build_data.py definition)")

    panels = inv.get("panels", [])
    if panels and rows:
        p, r0 = panels[0], rows[0]
        check(str(p.get("series", ""))[:48] == r0["series"]
              and int(p.get("n_docs", -1)) == int(r0["n_docs"])
              and int(p.get("tables", -1)) == int(r0["tables"]),
              "inventory.json top panel matches CSV top row")
    else:
        check(False, "inventory.json panels / CSV rows present")

    # ---- 3. headlines.json ----------------------------------------------
    h = json.loads(HEADLINES.read_text(encoding="utf-8"))
    proj = h.get("project", {})
    int_fields = ["batches", "documents", "verified_docs", "duplicate_skip",
                  "complete_docs", "quarantined", "quarantined_stub",
                  "deprecated", "skip", "lost", "docs_with_real_content",
                  "body_chunks", "extracted_tables"]
    bad = [f for f in int_fields
           if not isinstance(proj.get(f), int) or proj[f] < 0]
    check(not bad, f"headline corpus fields present and non-negative (bad: {bad or 'none'})")
    check(isinstance(proj.get("kb_size_gb"), (int, float)) and proj["kb_size_gb"] > 0,
          "kb_size_gb positive")
    check(csv_totals["tables"] <= proj.get("extracted_tables", 0),
          f"clustered tables ({csv_totals['tables']}) <= extracted_tables "
          f"({proj.get('extracted_tables')})")
    check(csv_totals["body"] <= proj.get("body_chunks", 0),
          f"clustered body chunks ({csv_totals['body']}) <= body_chunks "
          f"({proj.get('body_chunks')})")
    check(csv_totals["docs"] <= proj.get("verified_docs", 0),
          f"clustered docs ({csv_totals['docs']}) <= verified_docs "
          f"({proj.get('verified_docs')})")

    anu = h.get("anu", {})
    check(h.get("anu", {}).get("panel_capable_series") == ndocs2,
          f"headlines.anu.panel_capable_series == csv multi-doc clusters "
          f"({h.get('anu', {}).get('panel_capable_series')} vs {ndocs2}, n_docs>=2 definition)")
    check(isinstance(anu.get("clusters"), list) and len(anu["clusters"]) == 5,
          "headlines.anu documents the 5 scoped panel families")

    # ---- 4. public slice -------------------------------------------------
    missing = []
    for stem in EXPECTED_PARQUET:
        if not (PARQUET / f"{stem}.parquet").exists():
            missing.append(f"{stem}.parquet")
        if stem != "tables_catalog" and not (PARQUET / f"{stem}.csv").exists():
            missing.append(f"{stem}.csv")
    check(not missing, f"public slice artifacts present (missing: {missing or 'none'})")

    # ---- report ----------------------------------------------------------
    for line in notes:
        print(line)
    for line in failures:
        print(line)
    print("-" * 70)
    print(f"{len(notes)} passed, {len(failures)} failed")

    (PKG / "data").mkdir(parents=True, exist_ok=True)
    (PKG / "data" / "validation_report.txt").write_text(
        "\n".join(notes + failures + ["-" * 70,
                                      f"{len(notes)} passed, {len(failures)} failed"]),
        encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
