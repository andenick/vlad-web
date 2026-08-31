# D04: Series Clustering — Data Provenance Record

## What this covers

How the 1,246 VERIFIED documents were grouped into **266 publication series**
— the rows of `app/data/anu_series_inventory.csv` — and what those rows do and
do not mean. The clustering is the one fully reproducible computation in this
package: `scripts/P01_rebuild_inventory.py` is a self-contained port of the
campaign's generator, verified to produce **byte-identical output** on the
same master catalog.

## The algorithm (exactly what P01 implements)

For each document row in the master catalog with `status == VERIFIED` and
`kb_body >= 4`:

1. **Mojibake reversal** — document names that passed through a cp1252
   detour are repaired by re-encoding (UTF-8 bytes misread as cp1252 →
   real Cyrillic). Names that don't round-trip pass through unchanged.
2. **Transliteration** — the name is lowercased and transliterated with a
   fixed map covering modern Russian **and pre-1918 orthography**
   (і→i, ѣ→e, ѳ→f, ѵ→i; hard/soft signs ъ ь are dropped — they carry no
   sound).
3. **Year stripping** — any standalone 16xx/17xx/18xx/19xx/20xx token is
   removed, so *Народное хозяйство СССР в 1956 г.* and *…за 1965 год*
   collapse to the same key.
4. **Volume/part stripping** — вып/выпуск/часть/том/vyp/chast/part plus a
   number are removed (multi-volume works cluster as one series).
5. **Stop-word removal** — form words that name a publication's genre, not
   its identity: *sbornik, statisticheskij, statistika, god/goda/godu,
   chast, tom, vypusk, svedeniya*, plus pure function words (v, i, za, po…)
   and *SSSR / Rossii* (the polity is usually redundant with the title).
6. **Key = first 5 significant words** (words of ≥ 3 letters after the
   above), truncated to 48 characters.

Documents sharing a key form one **publication series**. Per series the
inventory records: document count, distinct detected years, span
(first–last year detected **in the titles**), summed extracted tables,
summed body chunks, and the verbatim (mojibake-reversed, 48-char-capped)
title of the first member. Rows are sorted by document count desc, then
table count desc.

## What the numbers mean — and what they don't

- `n_docs` counts **volumes**, not calendar years: a 54-volume run over
  1859–1911 has `n_docs=54`, `years=31` (years are only detected when they
  appear in the title text).
- `tables`/`body` are **extraction counts** (CSV tables written, body chunks
  stored) — a measure of corpus richness, not of validated observations.
- `span` derives from title mentions and can be empty even for multi-volume
  series (English-coded catalog slugs like `USSR-REP-0001` carry no year) —
  absence of a span means "not detected in titles", not "no coverage".
- **Panel-capable** is defined two ways on the site, both recomputed by V01:
  `inventory.json` uses span-nonempty AND ≥2 distinct title-years (98
  clusters); `headlines.json` uses ≥2 documents (108 clusters).

## Known issues

- **48-character truncation** — long titles are cut mid-word in the key and
  the sample (the site renders an ellipsis). Full titles live in the
  knowledge base. Truncation can in principle merge two distinct keys:
  on the current master catalog exactly **one** collision exists (two key
  variants of the Great Soviet Encyclopedia yearbook family —
  *ezhegodnik bolshoj sovetskoj entsiklopedii dvadtsat…* — share their
  48-character prefix). The merge joins volumes of the same encyclopedia
  annual, so no distinct publications are conflated in the shipped data;
  the limitation is recorded here rather than claimed away.
- **English-coded slugs** — Soviet documents cataloged under English slugs
  (`USSR-IND-####`, `Foreign_Trade_1918-1921`) transliterate to themselves;
  they cluster on the slug prefix. That is why several large clusters have
  English keys while their sample titles are Russian — the enrichment
  cataloging decision, inherited faithfully.
- **Vintage drift** — the shipped inventory is the campaign-close build
  (2026-06) over the then-current master catalog: 266 clusters / 797 docs /
  95,827 tables. The master catalog was later regenerated with 5 more
  verified documents, which rebuilds to 271 clusters / 802 docs. The shipped
  CSV is the frozen campaign-close artifact; P01 documents this and its
  `--compare` mode reports exactly this kind of drift rather than hiding it.

## Validation

- **Port equivalence**: P01's output on the current master catalog is
  byte-identical to the original campaign generator run on the same input
  (verified 2026-08-14).
- **V01**: 266 rows, contract columns, non-negative counts, well-formed
  spans, generator ordering, and every `inventory.json`/`headlines.json`
  total recomputed from the CSV under its own definition.
