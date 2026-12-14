---
status: done
created: 2026-12-14
---

# Experiment 2026-12-14 — guards-one-at-a-time

Configuration: [`config.yaml`](config.yaml) (as the first build, plus each guard alone).

(Numbered 0002 before the move to dated experiments, 2026-12-14; not yet run then.)

## Intent

[2026-12-14-first-guarded-build](../2026-12-14-first-guarded-build/README.md) found that, with all guards on, the multi-map guard drops nothing: the
hierarchy test, which runs first, appears to remove the broad context targets
(O90.3 -> Finding related to pregnancy) itself. This run builds with each guard alone so
each code's change can be attributed to the guard that causes it. That attribution is
what the paper's guard before/after section (handoff §7.1) reports.

The run also prints the 31 SNOMED suspects and writes the guard log with Mondo labels and
concept names, for review into `EXCLUDED_MONDO_XREFS`.

All outputs are vocabulary-only.

## Run

On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only && make aou-run SLUG=guards-one-at-a-time
```

Report back: the `[compare]` and `[suspect]` lines of
`$RUNS_ROOT/2026-12-14-guards-one-at-a-time/summary.md`, and the guard log:

```bash
RUN="$HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-14-guards-one-at-a-time"
cut -f1,2,4,5,6,8,9 "$RUN/guards_on/guard_log.tsv"; grep -c . "$RUN/only_multimap/guard_log.tsv"
```

## Run log

**2026-12-14, run 1 (commit ea9010f).** Ran with `make aou-run`. All five builds succeeded.
The maintainer reported the `[compare]` and `[suspect]` lines and the guards-on guard log
(50 rows, vocabulary only).

## Results

Each guard alone against guards off, over the 143,035 standard codes in the climb's
universe (counts of codes):

| setting | unchanged | retargeted | lost | gained |
|---|---|---|---|---|
| exclusions only | 142,747 | 288 | 0 | 0 |
| hierarchy test only | 136,388 | 3,801 | 2,846 | 0 |
| multi-map guard only | 143,035 | 0 | 0 | 0 |
| all three | 136,124 | 4,065 | 2,846 | 0 |

**Multi-map guard:** it is inert on this CDR. Run alone, it drops nothing (its guard log
is the header only). Only 3 source codes map to more than one standard target at all.

**Exclusion** (thrombophilia due to thrombin defect -> Venous thrombosis): 288 codes
retarget and none is lost. The Venous thrombosis codes climb to another mapped ancestor
instead.

**Hierarchy test:** 49 rows over 48 terms dropped, 31 SNOMED suspects.

- **25 of the 49 drops are no-ops.** The same term also has a SNOMED `same_as` to the same
  standard concept, so the concept stays that term's exact target. Examples:
  - osteoarthritis M19 -> Osteoarthritis;
  - hearing loss H90 -> Hearing loss;
  - albinism E70.3 -> Albinism.

  The test's count depends only on (term, target), never on the source vocabulary. So
  each of these drops has a twin in the suspect list: exactly 25 of the 31 suspects.
- **24 drops change something.** Most are real captures of a broader concept:
  - gastrointestinal tularemia -> Disorder of GI tract;
  - vertebral artery occlusion -> Finding of head and neck region;
  - multiple carboxylase deficiency -> Enzymopathy;
  - lymphocytic colitis -> Colitis;
  - tick-borne encephalitis -> Viral encephalitis;
  - cystic fibrosis-related diabetes -> Diabetes mellitus.

  Several look like equivalents that SNOMED subdivides more finely than Mondo:
  - anencephaly Q00.0 -> Anencephalus;
  - proteinuria R80 -> Proteinuria;
  - cleft palate Q35 -> Cleft palate;
  - syndactyly Q70 -> Syndactyly;
  - autoimmune thrombocytopenic purpura D69.3 -> Immune thrombocytopenia.
- **6 suspects have no ICD twin**, so they are SNOMED-only:
  - epilepsy with generalized tonic-clonic seizures -> Epilepsy (64 unrelated);
  - TWIST1-related craniosynostosis -> Craniosynostosis syndrome (43);
  - vertebral column disorder -> Disorder of vertebral column (33);
  - anencephaly 1 -> Anencephalus (23);
  - inherited retinal dystrophy -> Retinal dystrophy (19);
  - diabetes mellitus -> Diabetes mellitus (13).

  The first two read as Mondo xrefs to a broader concept, the same pattern as the
  thrombophilia case. The others read as correct.

**Back to the first build:**
- The 49 vs 53 gap with `charmpheno:claude/dismech-ribbon` exp 0152 is still open.
- The multi-map figures still match 0152 exactly (3 sources, 0 dropped).

## Interpretation

- **The test cannot tell a correct equivalent from an over-broad one.** It counts the
  Mondo terms a concept subsumes that Mondo does not place under the term. That catches
  real captures, and it also catches every concept where SNOMED groups more under a
  heading than Mondo does. Insight
  [2026-12-14-hierarchy-test-measures-granularity-disagreement](../../docs/insights/2026-12-14-hierarchy-test-measures-granularity-disagreement.md).
  Half its drops are no-ops, and some of the effective ones remove correct equivalents.
  So its 2,846 lost codes overstate the cleanup, and a guard version that skips
  equivalents is worth designing.
- **The O90.3 case does not occur with these inputs** (confirmed 2026-12-14: in this
  vocabulary, ICD10CM O90.3 has a single 'Maps to' target, 312383 'Postpartum
  cardiomyopathy', standard, Condition). Mondo 2026-06-02 still has
  peripartum cardiomyopathy `same_as` ICD10CM O90.3, checked locally. But no O90.3 row is
  dropped by either guard, and there are only 3 multi-target sources. So the multi-map
  guard's founding case (O90.3 -> 'Finding related to pregnancy') is gone from this
  vocabulary; the guard stays on as a safety net.
- **For the curated list, two candidates for review:**
  - epilepsy with generalized tonic-clonic seizures -> Epilepsy;
  - TWIST1-related craniosynostosis -> Craniosynostosis syndrome.

  Both were accepted by the maintainer and added as guards-v2 (2026-12-14).
- **Follow-up (2026-12-14):** the 24 hierarchy drops that changed the mapping were reviewed
  ([2026-12-14-hierarchy-drop-review](../../docs/reports/2026-12-14-hierarchy-drop-review.md)):
  18 dropped by curated entry, 6 kept. The test now flags instead of dropping (guards-v3,
  ADR [2026-12-14-hierarchy-test-flags-not-drops](../../docs/decisions/2026-12-14-hierarchy-test-flags-not-drops.md)).
  The `only_hierarchy` setting here is `only_hierarchy_drop` from guards-v3 on.
