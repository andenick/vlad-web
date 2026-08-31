# D01: Imperial Russian Statistical Sources — Data Provenance Record

## What this covers

The Imperial-Russian half of the corpus (~1850s–1917): the official statistical
publications of the Russian Empire from which the site's Imperial clusters
were extracted. Every volume is a scanned physical book or bound report; none
of this data is available from any API. The largest families, by extracted
volume count and table richness (from the shipped inventory,
`app/data/anu_series_inventory.csv`):

| Series family (translated) | Vols | Span | Tables | What it is |
|---|---|---|---|---|
| Most Loyal Reports of the War Ministry (*Всеподданнейший отчёт о действиях военного министра*) | 54 | 1859–1911 | 8,633 | Annual reports of the War Minister to the Tsar: budgets, manpower, procurement, per-branch detail. The single largest Imperial table trove. |
| General State Budget (*Общая государственная роспись доходов и расходов*) | 14 | 1892–1906 | 628 | The annual state budget estimates as published. |
| Draft State Budget (*Проект государственной росписи*) | 6 | 1910–1915 | 603 | Budget drafts of the late Imperial period. |
| Ministry of Finance Yearbook (*Ежегодник Министерства финансов*) | 6 | 1906–1915 | 499 | The Ministry's statistical annual: revenue, debt, credit institutions. |
| Prison Administration Reports (*Отчёт по Главному тюремному управлению*) | 19 | 1882–1905 | 655 | Annual penal-system statistics — prisoners, establishments, expenditure. |
| Military Horse Census (*Военно-конская перепись*) | 6 | 1891–1904 | 336 | The empire-wide horse censuses raised for cavalry remount planning. |
| State Budget Estimates (*Роспись общегосударственных доходов и расходов*) | 6 | 1922–1927 | 2,524 | Early-Soviet continuation of the Imperial budget format (transitional family). |

Plus census material (the 1897 First General Census and the earlier
"revisions"), provincial statistical committee yearbooks, and ministry
periodicals — visible in the inventory's long tail.

## Source

- **Name**: Digitized official statistical publications of the Russian Empire
  (War Ministry, Ministry of Finance, Ministry of the Interior / Prison
  Administration, Central Statistical Committee, provincial statistical bureaus)
- **URL**: No single URL — volumes were acquired scan-by-scan from library
  digital collections and archive holdings (see § Acquisition below)
- **License**: **Public domain.** Imperial-Russian government publications
  (pre-1918) carry no copyright under any modern regime; digitizations of
  public-domain prints add no new right in most jurisdictions (bridgeman-style
  facsimile doctrine). Redistribution of extracted data is unproblematic.
- **Retrieved**: corpus assembled 2025–2026; extraction campaign closed
  2026-06 (see dpr/D03)
- **Format**: scanned PDF/DJVU volumes → structured extraction
  (see dpr/D03 for the method)

## Acquisition

Volumes were collected from public library digitization programs and archive
holdings (e.g. national and university library scan collections carrying
pre-1918 Russian official publications). The acquisition is documented
volume-by-volume in the research workspace's collection inventory; what ships
here is the extraction result, not the scans. There is no bulk-download
endpoint that would let a script re-fetch the corpus — reproduction of the
*extraction* step therefore starts from the scans a holder already possesses
(see dpr/D03 § Reproducibility).

## Data-entry methodology (summary — full method in dpr/D03)

All values in every Imperial table were captured by AI-agent reading of the
scanned page images (table structure, row/column labels, values, units,
footnotes), followed by an independent model-validation pass and a human
spot-check regime. Pre-1918 orthography (**ъ ѣ і ѳ ѵ**) is preserved verbatim
in Russian labels — never modernized silently. Where a cell could not be read,
it is recorded as unreadable; it is never interpolated, and no value anywhere
in the corpus is synthetic or estimated.

## Known issues

- **Title truncation**: series keys and sample titles are capped at 48
  characters in the inventory (a display decision), with an ellipsis marker on
  the site; full titles live in the knowledge base.
- **Orthography**: labels mix pre- and post-1918 spelling depending on
  publication date; transliteration for clustering uses a fixed map that
  handles both (see dpr/D04).
- **Coverage is what survived**: Imperial runs are incomplete — the war-ministry
  series has 54 volumes over 1859–1911, not 53 consecutive years. Gaps are
  preserved as gaps; no volume is ever imputed.

## Validation

V01 checks the shipped inventory (266 rows, non-negative counts, well-formed
spans, generator ordering) and cross-checks every declared total in
`inventory.json` and `headlines.json` against recomputation from the CSV.
