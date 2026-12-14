---
id: 1
slug: first-guarded-build
status: done
driver: scripts/build_mapping.py
cdr: v9 ($WORKSPACE_CDR)
mondo: 2026-06-02
hpo: none (space source_climb)
space: source_climb
universe: all (every standard Condition concept)
guards: off and on (--compare-guards), hierarchy min_unrelated 10
---

# 0001 — First guarded build on the CDR vocabulary

## Rationale

The first real run of `aou_mondo` (ADR 0001). It has two jobs:

1. **Smoke-test `BigQueryVocab` on the CDR.** Its SQL has only been checked against a fake
   client.
2. **Measure, at code level, what the guards move.** Do this before any patient counts
   are taken (handoff §7.1 is the patient-weighted version, after the dashboard port).

Everything this run writes is vocabulary-only: concept ids and Mondo ids, no patient data.
`report.json` and `guard_comparison.json` hold counts of codes and terms.

**What to expect, from CHARMPheno's own builds** (cite as
`charmpheno:claude/dismech-ribbon:docs/experiments/0136`, `0137`):

- **Multi-map guard:** it drops 444094 ('Finding related to pregnancy') from O90.3 and
  the pregnancy codes stop climbing to peripartum cardiomyopathy.
- **Hierarchy test:** it drops tularemia's GI-tract target.
- **Exclusion:** it removes Venous thrombosis from thrombophilia due to thrombin defect.

**Sanity anchors** from `charmpheno:main` exp 0120 run 2. They use a different universe
(codes in use), so they are not directly comparable:

- step 1 = 5,074 catalog entries;
- step 2 = 13,595;
- step 4 = 44,520.

## Run

On the workbench Jupyter VM, in a terminal:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only
RUNS="$HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs" && mkdir -p "$RUNS/0001-first-guarded-build" && pip install -e ".[test]" && make test && python scripts/build_mapping.py --out "$RUNS/0001-first-guarded-build" --compare-guards 2>&1 | tee "$RUNS/0001-first-guarded-build/build_log.md"
```

Report back: the `[build]` and `[compare]` lines, and `report.json` of each setting.

## Run log

**2026-12-14, first attempt.** `make test` failed: pytest was not installed on the VM.
Fixed by installing the `test` extra (commit a610d18).

**2026-12-14, run 1 (commit a610d18).**
- `BigQueryVocab` worked first time against the CDR.
- Vocabulary `v5.0 30-AUG-24`.
- Wall time 49 s for both builds.
- Identity: `aou_mondo=0.1.0|mondo=2026-06-02|hpo=none|vocab=v5.0 30-AUG-24|guards=guards-v1|rungs=source_exact,standard_exact,climb|on=excluded_xrefs,hierarchy,multimap`.

## Results

Every figure below is a count of codes, terms or rows. None is a patient count.

| | guards off | guards on |
|---|---|---|
| `same_as` xrefs (SNOMED / MeSH / ICD10CM) | 18,694 | 18,694 |
| source-exact codes (rung 1) | 10,814 | 10,813 |
| mondo2omop rows before guards | 10,749 | 10,748 |
| standard-exact codes (rung 2) | 9,117 | 9,102 |
| climbed codes (rung 4, all standard Condition concepts) | 133,918 | 131,087 |
| of which orthogonal ties (≥ 2 incomparable terms) | 32,961 | 31,873 |
| guard drops | 0 | 50 |

**Guard detail (guards on):**
- **Curated exclusions:** 1 xref.
- **Hierarchy test:** 49 rows over 48 terms dropped. Another 110 rows sit in the near band
  (3–9 unrelated terms) and are kept. 31 SNOMED xrefs are flagged as suspects (kept, for
  review).
- **Multi-map guard:** only 3 source codes still map to more than one target, and none
  is dropped.

**Guards on vs off, over standard codes:**
- 136,124 unchanged;
- 4,065 retargeted;
- 2,846 lost;
- 0 gained.

That is 6,911 of 143,035 codes (4.8%) moved.

**Comparison with CHARMPheno's whole-Mondo build**
(`charmpheno:claude/dismech-ribbon:docs/experiments/0152`, native-mondo-v6, same guards):

- **Multi-map guard:** "3 source codes, 0 ancestor targets dropped". Matches exactly.
- **Hierarchy test:** 53 rows over 52 terms there, against 49 over 48 here. The 4-row gap
  is unexplained (see open questions).
- **Suspects:** 12 there, 31 here. Not a discrepancy: CHARMPheno's receipt printed at most
  12 (`[:12]`); this is the full count.

**Reading:**
- On whole Mondo, the hierarchy test runs before the multi-map guard and already removes
  the broad context targets. Finding related to pregnancy from O90.3 is the expected case.
  So the multi-map guard has nothing left to drop. This is *tentative*, pending
  experiment 0002's one-guard-at-a-time builds and the guard log.
- A quarter of climbed codes (24%) tie to two or more incomparable Mondo terms. That is a
  property of the all-concepts universe: the patient-weighted share is the dashboard's to
  measure.

**Open questions:**
1. **The 49 vs 53 gap with exp 0152.** Is it a different vocabulary or Mondo read, or a
   difference in how the rows were counted?
2. **The 31 SNOMED suspects need review** for `EXCLUDED_MONDO_XREFS` (each addition bumps
   the guard version).
