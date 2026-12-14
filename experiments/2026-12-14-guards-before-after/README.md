---
status: pending
created: 2026-12-14
---

# Experiment 2026-12-14 — guards-before-after

## Intent
Dashboard phase 2 (plan `docs/superpowers/plans/2026-12-14-usage-dashboard-phase-2.md`).
Count three link sets on the v9 CDR: `aou_mondo` (guards-v3, the release),
`aou_mondo_guards_off`, and `aou_mondo_v2` (the guards-v2 hierarchy drops). Two
questions:

1. **Before and after the guards (handoff §7.1):** how many terms, catalog entries and
   standard-exact links each strategy has, and how the guards move them. Phase 1
   (experiment `2026-12-14-usage-port-guards-off`) is the guards-off baseline.
2. **The review queue:** `review.json` lists every flagged link of the release with its
   impact (the codes resolving through it and the sum of their published cells). It is
   the input to the first triage of the 296 declared SNOMED flags of experiment
   `2026-12-14-guards-v3-check`.

If the guards move few terms, the release and guards-off dashboards differ only at the
flagged links, and the queue is where the difference lives. If they move many, phase 3's
strategy comparison view matters more.

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only && make aou-run SLUG=guards-before-after
```

Outputs in `$RUNS_ROOT/2026-12-14-guards-before-after/`: one folder per strategy (the
payloads, `identity.json`, the summary), `review.json` and `strategies.json`. The run
prints `[strategy]` lines (counts of terms, codes and links; persons climbed floored) and
`[review]` lines (flagged links by level and review state).

## Run log
<dated entries: launches, failures and their fixes, with commits>

## Results
<aggregate figures only (counts of codes and terms; patient figures under the egress floor)>

## Interpretation
<what you concluded>
