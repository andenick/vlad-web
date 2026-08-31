#!/usr/bin/env python3
"""P01 — Rebuild the corpus series inventory from the HDARP master catalog.

The Vlad site's core data artifact (app/data/anu_series_inventory.csv, 266
publication-series clusters) is a measurement of the research corpus: the
~1,964 digitized statistical volumes that were extracted into the project's
knowledge base. The volumes themselves (and the 4.4 GB knowledge base) are NOT
part of this public repo — the corpus is scanned books and yearbooks, not a
downloadable API (see dpr/D03).

What IS reproducible is the clustering step: given the campaign's master
catalog (one row per document: name, status, kb_tables, kb_body), this script
reproduces the inventory exactly:

  filter    status == VERIFIED and kb_body >= 4
  key       transliterate the document name, strip years / volume-part
            numbers, drop stop-words, keep the first 5 significant words
  group     documents sharing a key form one publication series
  count     docs, distinct years, span, summed tables, summed body chunks
  sample    first member's original title (mojibake reversed), 48-char cap
  sort      by document count desc, then table count desc

Usage:
    # no catalog in this repo — prints the honest explanation:
    python scripts/P01_rebuild_inventory.py

    # with a local copy of the master catalog (research workspace):
    python scripts/P01_rebuild_inventory.py --catalog HDARP_MASTER_CATALOG.csv

    # rebuild and verify it reproduces the shipped inventory byte-for-byte:
    python scripts/P01_rebuild_inventory.py --catalog HDARP_MASTER_CATALOG.csv \
        --compare ../app/data/anu_series_inventory.csv
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent          # anu/
OUT_DEFAULT = PKG / "data" / "processed" / "ANU_SERIES_INVENTORY.csv"
COMPARE_DEFAULT = PKG.parent / "app" / "data" / "anu_series_inventory.csv"

FIELDS = ["series", "n_docs", "years", "span", "tables", "body", "sample"]

# --- transliteration: modern Russian + pre-1918 orthography ---------------
# (ъ and ь are hard/soft signs: they carry no sound and are dropped)
_TR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "j", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    # pre-1918 letters (preserved verbatim in the corpus itself):
    "і": "i",   # i desyatirichnoe
    "ѣ": "e",   # yat
    "ѳ": "f",   # fita
    "ѵ": "i",   # izhitsa
}

# Words that name the publication's FORM, not its identity — stripped so that
# e.g. "Народное хозяйство СССР за 1956 год" and "Народное хозяйство СССР в
# 1965 году (Статистический ежегодник)" cluster together.
STOP = {
    "svedeniya", "sbornik", "statisticheskij", "statisticheskie",
    "statistika", "god", "goda", "godu", "chast", "tom", "vypusk", "vyp",
    "za", "po", "i", "v", "na", "o", "ob", "the", "of", "and", "for",
    "sssr", "rossii", "rossijskoj",
}


def demojibake(s: str) -> str:
    """Reverse UTF-8-bytes-misread-as-cp1252 mojibake (some catalog names
    were recorded through a cp1252 detour). Round-trips to the original
    when that is the case; returns the input unchanged otherwise."""
    if not s:
        return s
    try:
        b = bytearray()
        for ch in s:
            o = ord(ch)
            if o < 0x100:
                b.append(o)
            else:
                enc = ch.encode("cp1252", "ignore")
                if enc:
                    b.extend(enc)
                else:
                    return s
        return b.decode("utf-8")
    except Exception:
        return s


def translit(s: str) -> str:
    return "".join(_TR.get(c, c) for c in s.lower())


def series_key(name: str) -> str:
    s = demojibake(name)
    s = re.sub(r"\b1[6789]\d\d\b|\b20[0-2]\d\b", " ", s)                    # years
    s = re.sub(r"(вып|выпуск|часть|ч|том|tom|vyp|chast|part)\.?\s*\d+",
               " ", s, flags=re.I)                                          # vol/part
    s = re.sub(r"[_\-–]", " ", s)
    words = [w for w in re.findall(r"[a-zа-яё]{3,}", translit(s)) if w not in STOP]
    return " ".join(words[:5])


def years_of(name: str) -> list[int]:
    return sorted({int(y) for y in re.findall(r"1[6789]\d\d|20[0-2]\d", demojibake(name))})


def build_inventory(catalog_rows: list[dict]) -> list[dict]:
    verified = [r for r in catalog_rows
                if r.get("status") == "VERIFIED"
                and int(r.get("kb_body") or 0) >= 4]
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in verified:
        k = series_key(r.get("document_name", ""))
        if k:
            groups[k].append(r)

    series = []
    for key, docs in groups.items():
        yrs = sorted({y for d in docs for y in years_of(d.get("document_name", ""))})
        series.append({
            "series": key[:48],
            "n_docs": len(docs),
            "years": len(yrs),
            "span": f"{yrs[0]}-{yrs[-1]}" if yrs else "",
            "tables": sum(int(d.get("kb_tables") or 0) for d in docs),
            "body": sum(int(d.get("kb_body") or 0) for d in docs),
            "sample": demojibake(docs[0].get("document_name", ""))[:48],
        })
    series.sort(key=lambda x: (-x["n_docs"], -x["tables"]))
    return series


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def compare(built: list[dict], ref_path: Path) -> int:
    ref = read_csv(ref_path)
    diffs = 0
    if len(built) != len(ref):
        print(f"[diff] row count: built {len(built)} vs reference {len(ref)}")
        diffs += 1
    for i, (b, r) in enumerate(zip(built, ref)):
        for fld in FIELDS:
            bv = str(b[fld])
            rv = str(r.get(fld, ""))
            if fld in ("n_docs", "years", "tables", "body"):
                bv, rv = str(int(bv)), str(int(rv or 0))
            if bv != rv:
                print(f"[diff] row {i} field {fld}: built {bv!r} vs reference {rv!r}")
                diffs += 1
                if diffs > 20:
                    print("... (stopping at 20 diffs)")
                    return diffs
    return diffs


def main() -> int:
    ap = argparse.ArgumentParser(description="Rebuild the corpus series inventory.")
    ap.add_argument("--catalog", type=Path, default=None,
                    help="HDARP_MASTER_CATALOG.csv from the research workspace")
    ap.add_argument("--out", type=Path, default=OUT_DEFAULT)
    ap.add_argument("--compare", type=Path, default=None, nargs="?", const=COMPARE_DEFAULT,
                    help="reference inventory to diff against "
                         "(default: ../app/data/anu_series_inventory.csv)")
    args = ap.parse_args()

    if args.catalog is None:
        print(__doc__.split("Usage:")[0])
        print(
            "No master catalog provided.\n"
            "\n"
            "The catalog is an artifact of the research workspace (one row per\n"
            "document of the closed extraction campaign; see dpr/D03) and is not\n"
            "bundled in this public repository. The shipped inventory at\n"
            f"  {COMPARE_DEFAULT.relative_to(PKG.parent)}\n"
            "is the canonical build output. With a local catalog copy, rerun:\n"
            "  python scripts/P01_rebuild_inventory.py --catalog <path> --compare\n"
        )
        return 2

    rows = read_csv(args.catalog)
    series = build_inventory(rows)
    write_csv(series, args.out)

    multi = [s for s in series if s["n_docs"] >= 2]
    print(f"clusters: {len(series)} total, {len(multi)} multi-doc (panel-capable), "
          f"{sum(1 for s in series if s['n_docs'] == 1)} single-doc")
    print(f"-> {args.out}")

    if args.compare is not None:
        if not args.compare.exists():
            print(f"[error] reference not found: {args.compare}")
            return 1
        d = compare(series, args.compare)
        if d == 0:
            print(f"COMPARE OK: reproduces {args.compare} exactly "
                  f"({len(series)} rows)")
            return 0
        print(f"COMPARE FAILED: {d} differences vs {args.compare}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
