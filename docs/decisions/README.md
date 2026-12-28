# Architecture Decision Records

Numbered by date: `YYYY-MM-DD-<slug>.md`. Each ADR records *why* a non-obvious
structural or design choice was made — including the alternatives that were
rejected and why — so a puzzling bit of code later resolves to a durable answer
instead of a rewrite.

Create one with `make new-decision SLUG=<slug>`. Format skeleton:

    # YYYY-MM-DD — Short Title
    **Status:** Accepted | Superseded by <YYYY-MM-DD-slug>
    **Date:** YYYY-MM-DD
    ## Context
    ## Decision
    ## Alternatives considered
    ## Consequences

Edit ADRs in place for corrections (fix a link, flip Status), but never silently
overwrite a past decision. When one materially supersedes another, add a dated
amendment at the top of the old file pointing to the superseding ADR, and keep
the old reasoning readable as the historical record. Cross-reference by filename
(there is no short number), e.g. "supersedes 2026-07-01-old-slug".

## Index

- [2026-12-14-bigquery-and-pandas-not-spark](2026-12-14-bigquery-and-pandas-not-spark.md):
  BigQuery SQL and pandas, not Spark, for the mapping build. (Was 0001.)
- [2026-12-14-the-ladder-is-a-vocabulary-only-table](2026-12-14-the-ladder-is-a-vocabulary-only-table.md):
  the ladder is a vocabulary-only table; count spaces are rung settings. (Was 0002.)
- [2026-12-14-hierarchy-test-flags-not-drops](2026-12-14-hierarchy-test-flags-not-drops.md):
  the hierarchy test flags links for review; curated `EXCLUDED_MAPS_TO` /
  `REVIEWED_KEEP_MAPS_TO` lists do the dropping (guards-v3).
- [2026-12-28-susceptibility-diseases-are-diseases](2026-12-28-susceptibility-diseases-are-diseases.md):
  a Mondo label that is a human disease as well as a disease susceptibility is kept
  (hereditary tumour syndromes); susceptibility-only labels stay out (guards-v6).
- [2026-12-28-hpo-snomed-xrefs-from-mapping-commons](2026-12-28-hpo-snomed-xrefs-from-mapping-commons.md):
  the HPO step's SNOMED xrefs come from the Monarch mapping commons
  `hp-snomed-xref.sssom.tsv`, pinned by commit and sha256; `hp.obo` 2026-06-23 stays the
  HPO hierarchy pin.
