# Explainers

Standalone HTML pages that explain the mapping to colleagues. GitHub shows HTML as
source, so download the file (or clone) and open it in a browser.

- [`2026-12-16-mondo-mapping-diagram.html`](2026-12-16-mondo-mapping-diagram.html):
  how a `condition_occurrence` row gets its Mondo terms. It covers the cascade
  (source code, OHDSI standard concept, HPO phenotype, climb), an interactive
  diagram of each case, when one code maps to more than one term, and the guards
  (guards-v6). It carries no figures from a build: they can be counted from the
  mapping's SSSOM files ([`docs/sssom.md`](../sssom.md)). It has no patient data. The diagram's
  names are real, but its links are illustrative. Its versions table says where the HPO
  step's SNOMED cross-references come from (the Monarch mapping commons; HPO removed them
  on 2026-09-01).

These pages are not on the dashboard's Pages site. That site publishes only
`dashboard/`, and its check refuses any HTML file but `index.html`. This page also
carries OMOP concept names (SNOMED text) in its guard lists.
