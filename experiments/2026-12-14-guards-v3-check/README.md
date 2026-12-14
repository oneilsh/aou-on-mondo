---
status: done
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
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only && make aou-run SLUG=guards-v3-check
```

The scrubbed record is `$RUNS_ROOT/2026-12-14-guards-v3-check/summary.md`.

## Run log
- 2026-12-14: run by the maintainer at commit "guards-v3: the hierarchy test flags; ...".
  Completed.

## Results

Standard codes, each setting against guards off (vocabulary-only counts):

| setting | unchanged | retargeted | lost | gained |
|---|---|---|---|---|
| only_excluded_xrefs | 142,648 | 387 | 0 | 0 |
| only_hierarchy_drop | 136,388 | 3,801 | 2,846 | 0 |
| only_excluded_maps_to | 136,517 | 3,720 | 2,798 | 0 |
| only_multimap | 143,035 | 0 | 0 | 0 |
| guards_v2_equivalent | 136,025 | 4,164 | 2,846 | 0 |
| guards_on (v3) | 136,154 | 4,083 | 2,798 | 0 |

guards_on against guards_v2_equivalent: 140,108 unchanged, 81 retargeted, 48 gained,
0 lost.

Flags (guards_on): 345 flag-level rows over 318 terms, plus 540 near rows. By review:
296 declared (all SNOMED rows), 18 excluded, 6 kept, 25 pending (all ICD10CM rows with a
SNOMED twin, so their links read declared). Links in the release with a flag: 302
(296 declared, 6 kept); no pending link. Flag-level scores: 142 at 10-19, 97 at 20-49,
51 at 50-99, 55 at 100 or more.

## Interpretation

- The expectations hold. `only_hierarchy_drop` reproduces the earlier hierarchy-only
  comparison exactly (3,801 / 2,846). All 18 curated maps-to entries match the
  vocabulary. The pending queue of ICD links is empty: the 25 pending rows are the old
  no-ops, whose links stay through the term's SNOMED xref.
- guards-v3 differs from the guards-v2 behavior by 129 codes (48 gained, 81 retargeted),
  and every one resolves after the change to one of the 6 kept terms (checked on
  `guard_comparison.json`, 2026-12-14: 129 changed, 0 elsewhere). guards-v3 changes
  nothing else.
- **Declared SNOMED flags: 296, not about 31.** The earlier runs scored a SNOMED row only
  if an ICD row reached the same target. guards-v3 scores every exact row. These are
  Mondo's own declared equivalences; the score marks granularity disagreement
  (insight 2026-12-14-hierarchy-test-measures-granularity-disagreement), and a wrong
  one needs an `EXCLUDED_MONDO_XREFS` entry, as for epilepsy and TWIST1 craniosynostosis
  (guards-v2). They are not reviewed here: they are left for triage in the dashboard
  rather than reviewed one by one in chat.
