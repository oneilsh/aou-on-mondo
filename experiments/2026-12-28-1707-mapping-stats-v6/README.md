---
status: pending
created: 2026-12-28
---

# Experiment 2026-12-28 — mapping-stats-v6

## Intent
Refresh the vocabulary-only figures of experiment
[2026-12-15-2149-mapping-stats](../2026-12-15-2149-mapping-stats/README.md) on guards-v6
(issue #1; ADR
[2026-12-28-susceptibility-diseases-are-diseases](../../docs/decisions/2026-12-28-susceptibility-diseases-are-diseases.md)),
for the explainer page (`docs/explainers/2026-12-16-mondo-mapping-diagram.html`) and the
methods text. Same configuration as that run: rungs `source_climb_hpo`, every OHDSI
standard Condition concept, no patient data.

Expected from the local check: Mondo human-disease terms 22,918 -> 23,207, rare terms up
by 281; a few more terms and links reached through the 64 SNOMED and 9 ICD-10-CM
cross-references of the returning Mondo labels (their MeSH cross-references match nothing
in the CDR v9 vocabulary). Anything else moving would need explaining.

## Run
Run together with experiment 2026-12-28-1647-susceptibility-diseases, in one line:

```bash
cd ~/repos/aou-on-mondo && git fetch origin fix/susceptibility-filter && git checkout fix/susceptibility-filter && git pull --ff-only && make aou-run SLUG=susceptibility-diseases && make aou-run SLUG=mapping-stats-v6
```

The run prints `[stats]` lines and writes `guards_on/mapping_stats.json` in
`$RUNS_ROOT/2026-12-28-1707-mapping-stats-v6/`. All are counts of terms, codes and links.

## Run log

## Results

## Interpretation
