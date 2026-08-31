# Reproducing the Vlad Site Data

This `anu/` directory is the Anu provenance package for the Vlad site. Vlad
serves the metadata of a digitized corpus — Imperial-Russian and Soviet
official statistics (1804–2008), extracted volume-by-volume from scanned
yearbooks. **There is no fetch-script pipeline here, because the source is
books, not APIs** — the honest package for such a corpus is: document the
sources (DPRs), document the data-entry methodology (DPR), ship the one
reproducible computation (the series clustering), and validate everything
shipped (V01).

## Layout

- `series_registry.json` — the 8 data products the site ships, with honest
  `construction_status`: observation-level panels are **scoped, not built**.
- `dpr/D01_imperial_sources_dpr.md` — the Imperial-Russian source families
- `dpr/D02_soviet_sources_dpr.md` — the Soviet source families
- `dpr/D03_hdarp_extraction_dpr.md` — the data-entry methodology (HDARP) and
  the honest reproducibility table
- `dpr/D04_series_clustering_dpr.md` — the clustering algorithm, its caveats,
  and the port-equivalence proof

## Quick start

```bash
cd anu/

# 1. Validate everything the repo ships (stdlib only, runs anywhere):
python scripts/V01_validate.py          # 19 checks, non-zero exit on failure

# 2. Understand what cannot be scripted (prints the honest explanation):
python scripts/P01_rebuild_inventory.py
```

## Rebuilding the inventory (research-workspace holders)

The 266-cluster inventory (`../app/data/anu_series_inventory.csv`) is
generated from the extraction campaign's master catalog — one row per
document. That catalog (and the 4.4 GB knowledge base behind it) stays in the
research workspace; it is not in this repo. With a local copy:

```bash
python scripts/P01_rebuild_inventory.py \
    --catalog /path/to/HDARP_MASTER_CATALOG.csv \
    --compare ../app/data/anu_series_inventory.csv
```

`--compare` diffs the rebuild against the shipped CSV and exits non-zero on
mismatch. Expected result on the campaign-close catalog: byte-identical. On
the current (later-regenerated) catalog: a reported vintage drift (271 vs 266
clusters — 5 documents verified after campaign close), surfaced rather than
hidden. See `dpr/D04_series_clustering_dpr.md` for what changed and why.

The port is verified: on the same catalog input it produces output
byte-identical to the original campaign generator.

## What is reproducible vs what is not

| Step | Reproducible here? |
|---|---|
| Document sources (scans) | No — documented in D01/D02 |
| Table/text extraction from scans | Method documented (D03); needs the scans |
| Clustering documents into series | **Yes** — P01 (+ master catalog) |
| Validating shipped artifacts | **Yes** — V01 |
| Harmonized Soviet/Imperial panels | **Not built** — scoped in the registry |

## Requirements

None beyond Python 3.10+ standard library for P01/V01. (The site itself has
its own `app/requirements.txt`.)
