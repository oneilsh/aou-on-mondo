---
status: done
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
- 2026-12-28, run 1 (commit a77187d): completed, right after experiment
  2026-12-28-1647-susceptibility-diseases in the same command. Vocabulary only. guards-v6
  before its two curated entries.
- 2026-12-28, run 2 (commit 0831198): completed, with the two curated entries. The figures
  below and on the explainer page are run 2's.

## Results
Identity: `aou_mondo=0.1.0|mondo=2026-06-02|hpo=hp/releases/2026-06-23|vocab=v5.0 30-AUG-24|guards=guards-v6|rungs=source_exact,standard_exact,hpo_exact,climb`.
All counts are of Mondo labels, concepts, codes or links. The guards-v4 column is
experiment 2026-12-15-2149-mapping-stats (run 2), the last time these figures were taken.

| figure | guards-v4 | guards-v6 run 1 | guards-v6 run 2 (release) |
|---|--:|--:|--:|
| Mondo human-disease labels | 22,918 | 23,207 | 23,207 |
| of which rare (any rare subset) | 16,095 | 16,376 | 16,376 |
| `same_as` matched in the OHDSI vocabulary: SNOMED / ICD-10-CM | 8,871 / 1,940 | 8,935 / 1,949 | 8,934 / 1,949 |
| Mondo labels with a matched cross-reference (= labels reached) | 8,940 (39%) | 9,004 | 9,003 (39%) |
| rare labels reached | 5,849 (36%) | 5,913 | 5,912 (36%) |
| standard-exact links (Mondo label -> OHDSI standard concept) | 9,200 | 9,218 | 9,216 |
| from SNOMED cross-references only / ICD-10-CM only | 7,288 / 437 | 7,310 / 431 | 7,308 / 431 |
| step 1: source codes | 10,811 | 10,884 | 10,883 |
| step 2: OHDSI standard concepts | 9,107 | 9,168 | 9,167 |
| step 3: standard concepts claimed by HPO | 2,637 | 2,635 | 2,635 |
| step 4: standard Condition concepts that climb | 129,655 | 129,596 | 129,597 |
| of which tied between unrelated Mondo labels | 31,639 | 31,639 | 31,632 |
| step 2 concepts reaching 2+ Mondo labels | 91 (47 unrelated) | 50 (all unrelated) | 49 (all unrelated) |
| guards: xrefs excluded / Maps to excluded / subtype capture / most specific (step 2) | 3 / 18 / 27 / (v5: 44) | 3 / 18 / 28 / 45 | 4 / 19 / 28 / 45 |
| hierarchy-flagged links in the release | 301 | 305 | 305 |

## Interpretation
- **The returning Mondo labels are the local prediction, less the goiter xref.** 289 more
  human-disease labels, 281 of them rare. 64 SNOMED and 9 ICD-10-CM cross-references
  matched in run 1; run 2 excludes one SNOMED cross-reference (familial multinodular
  goiter 1 -> 'Simple goiter'), so 63 returning labels are reached. No label is reached
  only by climbing, as before.
- **The reach stays at 39% of Mondo's human-disease labels and 36% of its rare ones.**
- **Step 4 loses 58 concepts** that now stop at step 1 or 2 on a returning label's
  cross-reference. 'Simple goiter' climbs again in run 2, and 7 fewer concepts tie
  between unrelated labels.
- **Step 2 concepts reaching two unrelated Mondo labels: 47 -> 49.** Run 1 had 50; the NF1
  concept (377252) was one, and the `EXCLUDED_MAPS_TO` entry resolves it. Two new ones
  remain, both from the returning labels; they are listed by the dashboard's review data,
  not here.
- **One more subtype-capture link** (27 to 28: 'neurofibromatosis, type III' gives
  'Schwannomatosis' to 'schwannomatosis') and **4 more hierarchy flags**, all `declared`.
- The explainer page shows the run 2 figures.
