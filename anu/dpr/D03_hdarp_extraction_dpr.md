# D03: HDARP Extraction — Data-Entry Methodology Provenance Record

## What this covers

How ~1,964 scanned statistical volumes became a validated, machine-readable
knowledge base — the data-entry methodology behind every number this site
ships. This is the honest heart of the Vlad package: **there is no fetch
script for this corpus**, because the source is books. What exists is a
documented, quality-gated, human-overseen reading pipeline.

## The corpus, measured (frozen at campaign close, 2026-06-07)

| Measurement | Value |
|---|---|
| Documents processed | 1,964 |
| Extraction batches | 850 |
| Documents independently validated (VERIFIED) | 1,246 |
| Duplicate skips | 289 |
| Documents with real content | 809 |
| Extracted tables (whole corpus) | 98,748 |
| Body-text chunks (whole corpus) | 41,800 |
| Knowledge-base size | 4.4 GB |
| Quarantined (unreadable) | 16 |
| Deprecated / skipped / lost | 30 / 305 / 3 |

(These are the `headlines.json` figures; V01 re-checks their internal
consistency and their bounds against the shipped inventory.)

## Method

**HDARP — Hybrid Document Analysis & Reading Pipeline.** Each volume:

1. **Chunking** — every PDF was split into page-range chunks (no chunk longer
   than ~10 pages) before any model saw it.
2. **Agent reading** — an AI agent read each chunk *as a document* (not a
   bare OCR dump): body text captured as structured markdown with page
   references; **tables** rebuilt cell-by-cell into CSV with headers, units
   and footnotes; **equations** to LaTeX; **figures** described. All four
   content types were checked for every chunk — their absence is recorded
   explicitly, never silently omitted.
3. **Orthography preservation** — pre-1918 letters (**ъ ѣ і ѳ ѵ**) and
   Soviet-era typography are transcribed verbatim. The corpus never
   modernizes spelling silently.
4. **Independent validation** — a second, stronger model validated each
   extraction against the page images (a 27-point rubric covering the four
   content types, chunk-boundary discipline, and anti-fabrication checks).
   Only documents passing validation are counted as VERIFIED; the inventory
   is built **exclusively** from VERIFIED documents with ≥ 4 body chunks.
5. **Human gates** — spot-check samples and review packets put corrupted or
   suspect extractions in front of a human; documents that could not be read
   faithfully were re-processed or quarantined (16 volumes — never faked).
6. **Quality model** — every table carries a two-axis grade (extraction
   fidelity × enrichment confidence); "NOT CAPTURED" is a first-class value.
   The public slice ships these grades (see `agg_quality_two_axis`).

## Why this is a documentation package, not a fetch pipeline

The Anu convention for public replication packages is fetch-script pipelines
(L01 → P01 → V01) over API-accessible sources. That is honest for BEA-style
data; it is **not honest here**. The corpus is scanned books assembled
scan-by-scan over months from library digitizations and archival
re-publications. No script can re-fetch it. What CAN be reproduced publicly:

- **The clustering step** — `scripts/P01_rebuild_inventory.py` regenerates the
  266-cluster inventory from the campaign's master catalog (one row per
  document). The port in this repo is verified byte-identical to the
  generator used at campaign close (see dpr/D04).
- **The inventory's integrity** — `scripts/V01_validate.py` re-checks every
  shipped total from the shipped CSV.
- **The methodology** — this DPR.

What stays in the research workspace: the scans themselves, the 4.4 GB
knowledge base, the master catalog, and the research and Soviet databases built
over them. Nothing in this repo fabricates a substitute for them.

## Anti-fabrication discipline (binding on every artifact here)

- No synthetic, estimated, placeholder, or frozen values — anywhere.
- Missing data is missing: unreadable cells are marked unreadable.
- Revisions across yearbook vintages are kept as evidence, never collapsed.
- The site ships only corpus *measurements* (counts, spans, catalogs);
  observation-level harmonized series do not exist yet and are not pretended
  to.

## Reproducibility statement (honest scope)

| Step | Publicly reproducible? | How |
|---|---|---|
| Acquire the scans | No — no bulk source; documented per-volume in the workspace | — |
| Extract tables/text from scans | Only with the scans + the HDARP method (this DPR is the method record) | partially |
| Validate extractions | Method documented (independent model + human gates) | partially |
| Cluster documents into series | **Yes** | `scripts/P01_rebuild_inventory.py` + master catalog |
| Verify shipped totals | **Yes** | `scripts/V01_validate.py` |
| Build harmonized panels | **Not built** (scoped: fiscal, foreign trade, national economy, sector) | — |

## Validation

V01 validates every shipped artifact against this record's totals: clustered
docs (797) ≤ VERIFIED docs (1,246); clustered tables (95,827) ≤ extracted
tables (98,748); clustered body chunks (41,384) ≤ corpus body chunks (41,800).
