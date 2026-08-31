#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_bundle.py -- assemble Vlad's public catalog bundle (CDF Data-triad target).

RENAME (leonid -> vlad) COMPLETED 2026-07-30, POST_ROUTING_STEPS item 8: the artifact
basenames carry the ``vlad_`` prefix and the LICENSE/PROVENANCE citation reads
``https://vlad.heterodata.org``. The pre-rename ``leonid_*`` download paths survive as
permanent 301 aliases in ``app/main.py``; do not remove them. Because a rebake changes
the byte size, ``cdf.data.size`` in the canonical ecosystem.json MUST be re-derived
from BUNDLE_MANIFEST.csv TOTAL after every run — never hand-typed (the FN-3 lesson).

Stages the required LICENSE + data_dictionary.csv (from the Robert-DB slice
``tables_catalog`` schema) + PROVENANCE.csv, writes a bundle_manifest.json, and
invokes the kit's make_bundles.py to produce a reproducible
``vlad_corpus_inventory.zip`` + BUNDLE_MANIFEST.csv under ``app/data/bundles/``.

HONEST SCOPE: the bundle ships the enriched-table CATALOG (per-table metadata) --
NOT observation values. The on-page size label (ecosystem cdf.data.size) is derived
from BUNDLE_MANIFEST.csv TOTAL, never hand-typed (the FN-3 lesson).

Run from the deploy tree:  python app/build_bundle.py
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent            # .../app
DATA = BASE / "data"
PARQUET = DATA / "parquet"                         # baked slice exports (csv + parquet)
BUNDLES = DATA / "bundles"
STAGE = BUNDLES / "_stage"

# Kit make_bundles.py (canonical tool).
KIT_TOOLS = Path("<local-path>")

# Column dictionary for tables_catalog (the enriched-table catalog).
DICTIONARY: list[tuple[str, str]] = [
    ("table_uid", "Immutable per-table id in the USSR Robert database (e.g. USR-T-000001)."),
    ("doc_id", "Source-document id the table was extracted from."),
    ("title_en", "Table title translated to English (primary display label)."),
    ("title_raw", "Original source title, verbatim (Russian preserved; may be Cyrillic)."),
    ("topic", "Ratified taxonomy topic (one of 15 named categories); empty = unclassified."),
    ("geo_facet", "Geographic level facet (USSR total / union republic / oblast / RSFSR / "
                  "economic region / imperial Russia / foreign)."),
    ("geography", "Free-text geography as recovered from the source."),
    ("units", "Recovered measurement units (English, original preserved where applicable)."),
    ("period_coverage", "Period the table's data covers (free-text; may list several years)."),
    ("start_year", "Earliest data year parsed from period_coverage (integer)."),
    ("n_rows", "Number of data rows in the extracted table."),
    ("n_cols", "Number of columns in the extracted table."),
    ("quality_grade", "Robert overall quality grade for the table."),
    ("obs_status", "SDMX observation-status axis of the two-axis quality model."),
    ("transcription_status", "Transcription axis: V verified / H human-grade / L LLM-read / "
                             "R needs-repair / X failed."),
    ("verification_status", "Agent spot-check outcome (e.g. unverified / spot_checked_ok)."),
    ("confidence_score", "Enrichment confidence score (0-100)."),
    ("enrichment_tier", "Enrichment tier: A or B (agent-enriched; Tier-C mechanical-only excluded)."),
    ("source_relpath", "Relative path of the source CSV within the project Knowledge_Base."),
    ("campaign", "Extraction batch/campaign id."),
]

LICENSE_TEXT = """Vlad public catalog bundle -- License
=======================================

Creative Commons Attribution 4.0 International (CC BY 4.0)
https://creativecommons.org/licenses/by/4.0/

You are free to share and adapt this material for any purpose, including
commercially, provided you give appropriate credit.

Attribution: Anderson, N. (2026). Vlad. https://vlad.heterodata.org.

WHAT THIS BUNDLE IS
This is the honest table-level CATALOG (per-table metadata) of the Imperial Russian
and Soviet statistical corpus, as ingested by the Robert Database Framework from the
canonical USSR Robert database. It records WHAT WAS EXTRACTED -- titles (English +
Russian original), units, geography, period coverage, taxonomy topic, table
dimensions and two-axis transcription quality per table.

WHAT THIS BUNDLE IS NOT
It contains NO observation (cell) values and NO harmonized economic time series --
those are scoped, not yet constructed. Displayed source-document titles are
translated into English with the Russian original preserved. Snapshot vintage: the
Robert-DB slice was baked 2026-06-21 from a corpus reconciled 2026-06-07 (DPR
2026-06-21); this is a static one-off snapshot with no refresh cadence.

Underlying source statistics are Imperial Russian / Soviet official publications.
"""

PROVENANCE_ROWS = [
    ["field", "value"],
    ["bundle", "vlad_corpus_inventory"],
    ["contents", "Enriched-table catalog (metadata only, not observation values): "
                 "tables_catalog.csv + tables_catalog.parquet, 32,179 Tier-A/B tables"],
    ["source", "Canonical USSR Robert database (Robert Database Framework), "
               "robertdb.sqlite -> vlad_slice.sqlite (baked 2026-06-21)"],
    ["reconciled", "2026-06-07"],
    ["dpr", "2026-06-21"],
    ["refresh_cadence", "static one-off snapshot (no refresh)"],
    ["translation", "Source titles translated to English at build time; Russian original "
                    "preserved in title_raw"],
    ["encoding", "UTF-8 (Cyrillic verbatim)"],
    ["license", "CC BY 4.0"],
    ["citation", "Anderson, N. (2026). Vlad. https://vlad.heterodata.org."],
]


def write_dictionary(path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["column", "description"])
        for col, desc in DICTIONARY:
            w.writerow([col, desc])


def write_provenance(path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        for row in PROVENANCE_ROWS:
            w.writerow(row)


def main() -> int:
    catalog_csv = PARQUET / "tables_catalog.csv"
    catalog_parquet = PARQUET / "tables_catalog.parquet"
    for p in (catalog_csv, catalog_parquet):
        if not p.is_file():
            print("ERROR: missing catalog artifact: %s" % p, file=sys.stderr)
            return 2

    STAGE.mkdir(parents=True, exist_ok=True)
    dict_path = STAGE / "data_dictionary.csv"
    prov_path = STAGE / "PROVENANCE.csv"
    lic_path = STAGE / "LICENSE"
    write_dictionary(dict_path)
    write_provenance(prov_path)
    lic_path.write_text(LICENSE_TEXT, encoding="utf-8", newline="\n")

    manifest = {
        "name": "vlad-corpus-inventory",
        "license": str(lic_path),
        "dictionary": str(dict_path),
        "provenance": str(prov_path),
        "files": [
            {"src": str(catalog_csv), "arcname": "tables_catalog.csv"},
            {"src": str(catalog_parquet), "arcname": "tables_catalog.parquet"},
        ],
    }
    manifest_path = STAGE / "bundle_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    out_zip = BUNDLES / "vlad_corpus_inventory.zip"
    rc = subprocess.run(
        [sys.executable, str(KIT_TOOLS / "make_bundles.py"),
         "--manifest", str(manifest_path), "--out", str(out_zip)],
        check=False,
    ).returncode
    if rc != 0:
        print("ERROR: make_bundles.py failed (rc=%d)" % rc, file=sys.stderr)
        return rc
    print("bundle built: %s" % out_zip, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
