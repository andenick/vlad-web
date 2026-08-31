# D02: Soviet Statistical Sources — Data Provenance Record

## What this covers

The Soviet half of the corpus (1917–1991, with some runs reaching 2008 in
successor-state continuations): the official statistical publications of the
USSR and its statistical apparatus (TsSU/USSR CSS — the Central Statistical
Board, later Goskomstat), plus union-republic publications. All volumes are
scanned books; none of this data is served by any modern statistical API
(Rosstat's modern series begin in the 1990s and do not republish the annual
yearbook tables). Largest families from the shipped inventory:

| Series family (translated) | Vols | Span | Tables | What it is |
|---|---|---|---|---|
| Foreign Trade of the USSR (*Внешняя торговля СССР* + the *Обзор* series + the 1918–19xx retrospectives) | ~58 docs across 4 clusters | 1918–1990 | ~12,000 | Imports/exports by country and commodity group. The biggest single Soviet panel. |
| National Economy of the USSR (*Народное хозяйство СССР*) | 6+ (core) | 1922–1990 | 282+ | THE flagship statistical annual: population, output, investment, trade, living standards. |
| National Economy of the union republics (*Народное хозяйство …ССР* — RSFSR, Ukraine, Belorussia, Georgia, Azerbaijan, Uzbekistan, Kazakhstan, Tadzhik, Turkmenia…) | 60+ across 9 clusters | 1922–1990 | ~10,000 | The republic-level mirror of the national annual — a Soviet regional panel. |
| State Budget of the USSR (*Государственный бюджет СССР*, parts I/II; RSFSR budgets) | ~26 across 3 clusters | 1918–1990 | ~3,700 | Executed budgets: revenue by source, expenditure by ministry/branch. |
| Sector yearbooks — agriculture (*Сельское хозяйство СССР*), industry, construction, culture, education, science, labor, trade | ~50 across 8+ clusters | 1913–1988 | ~3,000 | Branch statistical collections. |
| Statistical Bulletin (*Статистическое обозение*, the TsSU monthly) | included in clusters above | 1928+ | — | The monthly returns that fed the annuals. |
| Census material: 1926, 1937*, 1939, 1959, 1970, 1979, 1989 | in census clusters | 1926–1989 | — | Population censuses (*the suppressed 1937 census exists in archival re-publications). |

The English-coded cluster ids visible in the inventory (`USSR-REP-####`,
`USSR-POP-####`, `USSR-IND-####`, `USSR-AGR-####`, `USSR-ENR-####`, …) are
the research workspace's enrichment identifiers for Soviet documents whose
titles were normalized to English during cataloging (republic statistical
annuals, population volumes, industry, agriculture, energy).

## Source

- **Name**: Official statistical publications of the USSR (TsSU SSSR / USSR
  Central Statistical Board / Goskomstat SSSR) and union-republic statistical
  boards
- **URL**: No single URL — assembled from library digitizations, archival
  re-publications, and reference-collection scans (see § Acquisition)
- **License**: Soviet-era state statistical publications. The USSR is a
  dissolved state; its official statistical yearbooks were published without
  copyright reservation and are treated as freely redistributable
  bibliographic and data sources. (Post-1991 successor publications that
  appear in the corpus's tail are handled individually.)
- **Retrieved**: corpus assembled 2025–2026; extraction campaign closed
  2026-06
- **Format**: scanned PDF volumes → structured extraction (dpr/D03)

## Acquisition

Mixed: Western research libraries' Soviet statistical holdings (the *Народное
хозяйство* runs and foreign-trade annuals are widely held), digitized
émigré/archival re-publications (e.g. of the suppressed censuses), and
reference compilations. A handful of later volumes (1990s–2008) are
successor-state printings. As with the Imperial half, there is no API and no
bulk endpoint; the scans themselves are not redistributed here — the shipped
artifacts are the extraction results and their metadata.

## Data-entry methodology (summary — full method in dpr/D03)

Identical discipline to the Imperial half: AI-agent reading of scanned pages,
independent model validation, human spot-checks, verbatim preservation of
source orthography, and **no synthetic, estimated, or interpolated values
anywhere**. Soviet tables introduce two extra hazards the method handles
explicitly: (1) frequent unit switching **within** a single table (millions
of rubles, billions of rubles, "conditional" units) — units are captured
per-table as printed, never silently harmonized; (2) price-regime breaks
(1937, 1951, 1955, 1960, 1965, 1970, 1973, 1975, 1980, 1983, 1986, 1990
comparable-price bases) — the vintage/comparable-price basis of each table is
recorded as evidence; revisions across yearbook vintages are kept, not
collapsed.

## Known issues

- **Suppressed and re-issued data**: some Soviet series were revised for
  political reasons; where multiple vintages exist, each is a separate
  document in the corpus and they cluster together — a feature (vintage
  evidence), not a bug.
- **Republic coverage is uneven**: e.g. 16 Belorussian volumes vs 6 for
  Azerbaijan — reflects what was publishable/obtainable, not a sampling
  decision.
- **English-coded cluster ids** mix transliterated titles with catalog slugs
  (see dpr/D04 § Keys).

## Validation

Same V01 contract as D01 (inventory integrity, totals cross-checks). The
future panel families over this material (fiscal 1856–1990, foreign trade
1918–1990, national-economy yearbooks 1922–1990, sector panels) are scoped
but **not yet constructed** — see `series_registry.json`
`construction_status`.
