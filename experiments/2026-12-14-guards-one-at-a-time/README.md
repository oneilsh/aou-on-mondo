---
status: pending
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
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only
make aou-run SLUG=guards-one-at-a-time
```

Report back: the `[compare]` and `[suspect]` lines of
`$RUNS_ROOT/2026-12-14-guards-one-at-a-time/summary.md`, and the guard log:

```bash
RUN="$HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-14-guards-one-at-a-time"
cut -f1,2,4,5,6,8,9 "$RUN/guards_on/guard_log.tsv"; grep -c . "$RUN/only_multimap/guard_log.tsv"
```

## Run log

(none yet)

## Results

(none yet)

## Interpretation

(none yet)
