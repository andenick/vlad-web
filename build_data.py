"""Build the Leonid site's curated data files from the REAL project artifacts.

Sources (read-only, canonical):
- Technical/_scratch/ANU_SERIES_INVENTORY.csv  (real series-cluster inventory)
- CAMPAIGN_STATUS.md headline numbers (transcribed into headlines.json by hand,
  with _provenance pointers).
- translations.json  (curated English translations of the Russian source-document
  titles — authored by hand; see that file's _meta for the vetting record).

Nothing here is fabricated. The inventory rows are genuine corpus measurements
(document counts, year spans, extracted-table counts per cluster). No time-series
values are invented — we only summarise the corpus.

ENGLISH-FIRST DISPLAY (Leonid mandate)
--------------------------------------
Everything the site displays is vetted, organized, and translated into English.
For every Russian-language cluster label we surface the English translation as the
PRIMARY display string (`display_name`) and preserve the Russian original verbatim
as a SECONDARY field (`original_label`), which the explorer shows in parentheses /
tooltip. Latin-script labels (English document slugs, the USSR-ENR-#### enrichment
id) pass through unchanged with `original_label = null`.

The transformation is reproducible: this script reads translations.json and a row
is only translated if its raw `sample` appears in that map. Untranslated Russian
rows are reported (none expected) so the gap is visible rather than silent.
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

# The canonical source data lives in a private research workspace and is NOT
# bundled in this public repo. Point USSR_PROJECT_DIR at a local checkout to
# regenerate; the committed app/data/*.json are the build output.
USSR = Path(os.environ.get("USSR_PROJECT_DIR", "research/USSR"))
INV = USSR / "Technical" / "_scratch" / "ANU_SERIES_INVENTORY.csv"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "app" / "data"
TRANSLATIONS_PATH = ROOT / "translations.json"
OUT.mkdir(parents=True, exist_ok=True)


def _int(v: str) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _is_cyrillic(text: str) -> bool:
    """True if the string contains any Cyrillic character."""
    return any("Ѐ" <= ch <= "ӿ" for ch in (text or ""))


# The canonical inventory caps the example-document title at 48 characters, so the
# longest labels are slugged AND hard-truncated mid-word (e.g.
# "Внешняя_торговля_СССР_за_1964_год_Статистический"). `_clean` produces a legible
# rendering: underscores -> spaces, whitespace collapsed, and an explicit ellipsis
# appended when the source value was truncated at the 48-char cap.
# NOTE: kept in sync with app/main.py:_display_name (main.py cannot import this
# build script — only app/ is copied into the container image).
_LABEL_CAP = 48


def _clean(label: str) -> str:
    raw = label or ""
    s = " ".join(raw.replace("_", " ").split())
    if len(raw) >= _LABEL_CAP - 1 and not s.endswith("…"):
        s += "…"
    return s


def load_translations() -> dict:
    """Load the curated English-translation map (translations.json)."""
    with open(TRANSLATIONS_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _vet(sample: str, report: dict) -> bool:
    """Vet a raw sample title. Return True to KEEP the row, False to DROP it.

    Drops empty/whitespace-only titles (extraction artifacts). Real Imperial /
    Soviet publication titles are always kept. Every drop is recorded in `report`.
    """
    s = (sample or "").strip()
    if not s:
        report["dropped"].append(
            {"sample": sample, "reason": "empty/whitespace-only title (extraction artifact)"}
        )
        return False
    return True


def _localize(row: dict, translations: dict, report: dict) -> dict:
    """Attach English-first `display_name` + secondary `original_label`.

    - Russian sample with a translation  -> display_name = English; original_label = cleaned Russian.
    - Russian sample with NO translation  -> display_name = cleaned Russian (flagged); original_label = cleaned Russian.
    - Latin sample                        -> display_name = cleaned slug; original_label = None.
    """
    sample = row["sample"]
    cleaned = _clean(sample)
    tmap = translations.get("translations", {})

    if _is_cyrillic(sample):
        english = tmap.get(sample)
        if english:
            # Truncated source -> keep an ellipsis on the English rendering too, so
            # the user knows the underlying title was cut at the 48-char cap.
            if len(sample) >= _LABEL_CAP - 1 and not english.endswith("…"):
                english = english + "…"
            row["display_name"] = english
            row["original_label"] = cleaned
            report["translated"] += 1
        else:
            row["display_name"] = cleaned
            row["original_label"] = cleaned
            report["untranslated_russian"].append(sample)
    else:
        row["display_name"] = cleaned
        row["original_label"] = None
        report["passthrough"] += 1
    return row


def build_inventory(translations: dict, report: dict) -> dict:
    rows = []
    # The canonical CSV carries a UTF-8 BOM; read with utf-8-sig so the first
    # column ("series") is keyed correctly (plain utf-8 leaves it as "﻿series"
    # and silently blanks every series label).
    with open(INV, newline="", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            series = (r.get("series") or "").strip()
            sample = (r.get("sample") or "").strip()
            if not _vet(sample or series, report):
                continue
            rows.append(
                {
                    "series": series,
                    # Human-facing chart/table label: the real example document
                    # title is more legible than the normalised cluster slug.
                    "label": sample or series,
                    "n_docs": _int(r.get("n_docs")),
                    "n_years": _int(r.get("years")),
                    "span": (r.get("span") or "").strip(),
                    "tables": _int(r.get("tables")),
                    "body": _int(r.get("body")),
                    "sample": sample,
                }
            )
    total_docs = sum(x["n_docs"] for x in rows)
    total_tables = sum(x["tables"] for x in rows)
    total_body = sum(x["body"] for x in rows)
    panel = [x for x in rows if x["span"] and x["n_years"] >= 2]
    panel.sort(key=lambda x: (x["n_docs"], x["tables"]), reverse=True)
    by_tables = sorted(rows, key=lambda x: x["tables"], reverse=True)

    # English-first localization is applied ONLY to the rows actually displayed
    # (panels top-40 + richest top-20), matching the translation-map scope and
    # keeping the shipped JSON small.
    panels_out = [dict(x) for x in panel[:40]]
    richest_out = [dict(x) for x in by_tables[:20]]
    for x in panels_out:
        _localize(x, translations, report)
    for x in richest_out:
        _localize(x, translations, report)

    data = {
        "_provenance": {
            "source": "<workspace>/USSR/Technical/_scratch/ANU_SERIES_INVENTORY.csv",
            "note": "Genuine corpus measurements clustered from the validated HDARP "
            "Knowledge Base. No values fabricated; no time series invented. "
            "Russian source-document titles are translated into English "
            "(display_name); the Russian original is preserved verbatim "
            "(original_label). See translations.json for the curated map.",
            "generated_by": "build_data.py",
            "translations": "translations.json",
        },
        "totals": {
            "clusters": len(rows),
            "docs_in_clusters": total_docs,
            "tables_in_clusters": total_tables,
            "body_chunks_in_clusters": total_body,
            "panel_capable_clusters": len(panel),
        },
        "panels": panels_out,
        "richest_by_tables": richest_out,
    }
    return data


def main() -> None:
    translations = load_translations()
    report = {
        "translated": 0,
        "passthrough": 0,
        "untranslated_russian": [],
        "dropped": [],
    }
    inv = build_inventory(translations, report)
    with open(OUT / "inventory.json", "w", encoding="utf-8") as fh:
        json.dump(inv, fh, ensure_ascii=False, indent=2)

    # ---- Vetting / translation report (printed every build) ----------------
    print(f"inventory.json: {inv['totals']}")
    print("--- Leonid translation + vetting report ---")
    print(f"  Russian labels translated to English   : {report['translated']}")
    print(f"  Latin labels passed through            : {report['passthrough']}")
    print(f"  Untranslated Russian (NEEDS MAP ENTRY) : {len(report['untranslated_russian'])}")
    for s in report["untranslated_russian"]:
        print(f"      - {s!r}")
    print(f"  Rows dropped during vetting            : {len(report['dropped'])}")
    for d in report["dropped"]:
        print(f"      - {d['sample']!r}: {d['reason']}")


if __name__ == "__main__":
    main()
