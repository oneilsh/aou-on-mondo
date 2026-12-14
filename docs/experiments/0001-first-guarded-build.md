---
id: 1
slug: first-guarded-build
status: planned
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

(none yet)

## Results

(none yet)
