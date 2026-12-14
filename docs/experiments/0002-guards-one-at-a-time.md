---
id: 2
slug: guards-one-at-a-time
status: planned
driver: scripts/build_mapping.py
cdr: v9 ($WORKSPACE_CDR)
mondo: 2026-06-02
hpo: none (space source_climb)
space: source_climb
universe: all (every standard Condition concept)
guards: off, each alone, all on (--compare-guards), hierarchy min_unrelated 10
---

# 0002 — Each guard alone, and the SNOMED suspects by name

## Rationale

Experiment 0001 found that, with all guards on, the multi-map guard drops nothing: the
hierarchy test, which runs first, appears to remove the broad context targets
(O90.3 -> Finding related to pregnancy) itself. This run builds with each guard alone so
each code's change can be attributed to the guard that causes it. That attribution is
what the paper's guard before/after section (handoff §7.1) reports.

The run also prints the 31 SNOMED suspects and writes the guard log with Mondo labels and
concept names, for review into `EXCLUDED_MONDO_XREFS`.

All outputs are vocabulary-only.

## Run

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only
RUNS="$HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs" && mkdir -p "$RUNS/0002-guards-one-at-a-time" && pip install -e ".[test]" && make test && python scripts/build_mapping.py --out "$RUNS/0002-guards-one-at-a-time" --compare-guards 2>&1 | tee "$RUNS/0002-guards-one-at-a-time/build_log.md"
```

Report back: the `[build]`, `[compare]` and `[suspect]` lines. Then, from the guard log:

```bash
RUN="$HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/0002-guards-one-at-a-time"
cut -f1,2,4,5,6,8,9 "$RUN/guards_on/guard_log.tsv"; grep -c . "$RUN/only_multimap/guard_log.tsv"
```

## Run log

(none yet)

## Results

(none yet)
