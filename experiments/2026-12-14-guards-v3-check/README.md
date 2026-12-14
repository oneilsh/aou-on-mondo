---
status: pending
created: 2026-12-14
---

# Experiment 2026-12-14 — guards-v3-check

## Intent

Check guards-v3 on the real vocabulary before anything downstream uses it. guards-v3
turns the hierarchy-consistency test from a drop into a flag and drops the 18 links the
2026-12-14 review confirmed as wrong through the new curated `EXCLUDED_MAPS_TO` list
(ADR [2026-12-14-hierarchy-test-flags-not-drops](../../docs/decisions/2026-12-14-hierarchy-test-flags-not-drops.md);
review [2026-12-14-hierarchy-drop-review](../../docs/reports/2026-12-14-hierarchy-drop-review.md)).

Same rungs and universe as
[2026-12-14-guards-one-at-a-time](../2026-12-14-guards-one-at-a-time/README.md), with
`--compare-guards`, which now also builds `guards_v2_equivalent` (hierarchy in drop mode,
no maps-to exclusions) and compares `guards_on` against it.

What each outcome would mean:

- **`only_hierarchy_drop` drops 49 rows over 48 terms**, as in the earlier runs. The drop
  logic is unchanged; anything else means the refactor moved it.
- **`only_excluded_maps_to` drops 18 rows over 17 terms** (vertebral artery occlusion has
  two). Fewer means an entry's key does not match the vocabulary (a typo, or a 'Maps to'
  that is not in this CDR).
- **`guards_on` vs `guards_v2_equivalent`** changes only codes at or under the six
  reviewed-and-kept concepts (377368 Anencephalus, 42537727 Degeneration of posterior
  pole of eye, 75650 Proteinuria, 4103532 Immune thrombocytopenia, 135923 Cleft palate,
  4162283 Syndactyly), all as `gained` or `retargeted`. A change elsewhere is a bug.
- **Flags.** `[flags]` should show 49 flag-level ICD rows: 18 `excluded`, 6 `kept`, and
  25 `pending` with a SNOMED twin (the old no-ops; their links read `declared`). The
  `[flag] pending` queue should be empty. `[flag] declared` lines are the SNOMED
  suspects; there can be more than the 31 of the earlier runs, because SNOMED rows are
  now scored for every target, not only for targets an ICD row also reaches.

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only
make aou-run SLUG=guards-v3-check
```

The scrubbed record is `$RUNS_ROOT/2026-12-14-guards-v3-check/summary.md`.

## Run log
<dated entries: launches, failures and their fixes, with commits>

## Results
<aggregate figures only (counts of codes and terms; patient figures under the egress floor)>

## Interpretation
<what you concluded>
