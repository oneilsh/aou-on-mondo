---
status: done
created: 2026-12-15
---

# Experiment 2026-12-15 — mapping-stats

## Intent
Describe the release mapping with vocabulary-only figures, for the methods text and the
explainer page:
- the rule: rungs `source_climb_hpo`, guards-v4;
- the climb's universe: every OHDSI standard Condition concept;
- no patient data is read.

The figures (`build.mapping_stats`):
- Mondo human-disease and rare terms;
- Mondo cross-references matched in the vocabulary, by vocabulary;
- standard-exact links, and those that exist through only one vocabulary (which answers
  how much the MeSH cross-references contribute);
- codes and terms per rung;
- guard counts.

## Run
On the workbench (vocabulary only; a few minutes):

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only && make aou-run SLUG=mapping-stats
```

The run prints `[stats]` lines and writes `guards_on/mapping_stats.json` with the ladder
tables. All of these are counts of terms, codes and links.

## Run log
- 2026-12-15, run 1 (commit 1cf452f): completed. Vocabulary only.
- 2026-12-15, run 2: adds how many codes map to two or more Mondo terms at each step
  (`multi_term_rung*`), and how many of those are unrelated (neither term is an ancestor
  of the other).

## Results
Identity: `aou_mondo=0.1.0|mondo=2026-06-02|hpo=hp/releases/2026-06-23|vocab=v5.0 30-AUG-24|guards=guards-v4|rungs=source_exact,standard_exact,hpo_exact,climb`. All counts are of terms, concepts or links.

| figure | value |
|---|--:|
| Mondo human-disease terms | 22,918 |
| of which rare (any rare subset) | 16,095 |
| `same_as` cross-references read (SNOMED, ICD-10-CM, MeSH) | 18,694 |
| matched in the OHDSI vocabulary: SNOMED / ICD-10-CM / MeSH | 8,871 / 1,940 / 0 |
| Mondo terms with a matched cross-reference (all reached by step 1) | 8,940 (39%) |
| rare terms reached | 5,849 (36% of rare) |
| links Mondo term -> OHDSI standard concept (step 2) | 9,200 |
| from SNOMED cross-references only / ICD-10-CM only / both | 7,288 / 437 / 1,475 |
| step 1: source codes | 10,811 |
| step 2: OHDSI standard concepts | 9,107 |
| step 3: standard concepts claimed by HPO (no climb) | 2,637 |
| step 4: standard Condition concepts that climb | 129,655 |
| of which tied between two or more unrelated terms | 31,639 |
| guards: xrefs excluded / Maps to excluded / subtype-capture links / multi-map drops | 3 / 18 / 27 / 0 |
| hierarchy flags: rows / links in the release (declared SNOMED, kept) | 345 / 301 (295, 6) |

### Run 2: codes that map to more than one Mondo term
| step | codes | to 2+ terms | to 2+ unrelated terms |
|---|--:|--:|--:|
| 1, source code | 10,811 | 0 | 0 |
| 2, OHDSI standard concept | 9,107 | 91 | 47 |
| 4, climb | 129,655 | 31,639 | 31,639 |

- No source code is listed in more than one Mondo term's cross-references, after the guards.
- Step 2 was the one place a code could get both a term and its Mondo ancestor: 44 of the 91
  multi-term standard concepts link only to terms on one Mondo lineage. The climb drops
  ancestors (`reduce_tie_map`); guards-v5 applies the same reduction at steps 1 and 2.
- Every step 4 multi-term concept is a tie between unrelated terms, as `reduce_tie_map`
  guarantees.

## Interpretation
- **MeSH contributes nothing.** None of Mondo's MeSH cross-references match a concept in
  the CDR v9 vocabulary, so the mapping rests on SNOMED (8,871) and ICD-10-CM (1,940)
  cross-references. The methods can say so and drop MeSH from the description.
- **ICD-10-CM adds 437 links** that no SNOMED cross-reference gives.
- **No term is reached only by climbing.** The climb targets are terms that already
  have an exact link, so the 8,940 terms with a matched cross-reference are the
  mapping's whole reach. That is 39% of Mondo's human-disease terms and 36% of its rare
  ones.
- **The multi-map guard drops nothing in the v9 vocabulary**, as in experiment
  2026-12-14-first-guarded-build: only 3 source codes map to more than one standard
  concept. Its motivating case (O90.3 -> a pregnancy finding) came from CDR v8. It stays
  as a safeguard for later vocabularies.
- **The 295 declared SNOMED flags are mostly grouping terms** (disorder of skin,
  autosomal recessive disease, cancer) whose SNOMED concept sits above many unrelated
  Mondo terms, the granularity disagreement of insight
  2026-12-14-hierarchy-test-measures-granularity-disagreement. They are Mondo's own
  `same_as`, kept as declared.

