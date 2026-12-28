---
status: pending
created: 2026-12-28
---

# Experiment 2026-12-28 — susceptibility-diseases

## Intent
Issue #1; ADR [2026-12-28-susceptibility-diseases-are-diseases](../../docs/decisions/2026-12-28-susceptibility-diseases-are-diseases.md).
guards-v6 keeps a Mondo label that is a human disease as well as a disease susceptibility,
so the hereditary neoplastic syndrome subtree (NF1, tuberous sclerosis, MEN1, Lynch,
Li-Fraumeni) returns: 289 Mondo labels on Mondo 2026-06-02, 64 with a SNOMED or ICD-10-CM
`same_as` (checked locally, vocabulary only). This run counts the release at guards-v6
(`aou_mondo`) beside the guards-v5 behavior (`aou_mondo_v5`) on the v9 CDR. Three
questions:

1. **What the returning Mondo labels carry in All of Us:** how many are used and reported
   (published counts above the floor), and the largest (`[returned]` lines).
2. **What else moves:** standard-exact links, climbed codes and terms, side by side
   (`strategies.json`). Expected: links and labels only gained, and some climbed codes
   now stopping at a returning label (NF1 codes no longer climbing past it).
3. **NF1 and 'fibromatosis multiple non ossifying' (MONDO:0023154):** which OHDSI standard
   concept MONDO:0023154's `same_as` SNOMED 715432009 reaches, and whether NF1 now shares
   it (`[focus]` lines). That settles the curated entry: `EXCLUDED_MONDO_XREFS` if the
   xref is wrong, `EXCLUDED_MAPS_TO` if the xref is right and OMOP 'Maps to' sends it to
   the NF1 concept. The maintainer decides the entry.

If the returning labels are mostly unused, the change matters for the label space but not
for counts. If NF1 and MONDO:0023154 share a standard concept, the curated entry goes in
right after this run, with its own guard-version bump.

## Run
On the workbench (branch `fix/susceptibility-filter`, PR for issue #1):

```bash
cd ~/repos/aou-on-mondo && git fetch origin fix/susceptibility-filter && git checkout fix/susceptibility-filter && git pull --ff-only && make aou-run SLUG=susceptibility-diseases && make aou-run SLUG=mapping-stats-v6
```

The second experiment ([2026-12-28-1707-mapping-stats-v6](../2026-12-28-1707-mapping-stats-v6/README.md))
is vocabulary only: the guards-v6 figures for the explainer page.

Outputs in `$RUNS_ROOT/2026-12-28-1647-susceptibility-diseases/`: one folder per strategy
(payloads, `identity.json`, summary), `strategies.json`, and `review.json` /
`review.html` for the release. The run prints `[strategy]`, `[returned]` and `[focus]`
lines. The `[focus]` lines carry concept names and stay on the workbench: report the
concept ids and what they show.

## Run log

## Results

## Interpretation
