---
status: done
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
- 2026-12-14, run 1: completed. Three counting queries, 4.1 GB billed each (12.4 GB),
  0.67 / 0.57 / 0.51 slot-hours (1.75 in all), 8 to 10 s each.
  Follow-ups for run 2: `review.json` rows outside the release now name the guard that
  removed their link (`removed_by`, from the build's guard log), and the page does not
  count them as pending. The run also writes `review.html`, the page with the release
  payload and the queue embedded, for triage on the workbench.
- 2026-12-14, run 2: completed, same figures as run 1. `[review]`: rows outside the
  release are only the 18 excluded ones (removed by `excluded_maps_to`); see
  Interpretation for the 25 pending rows. Follow-up: `link_review` per row.

## Results
v9 CDR; every HPO xref per SNOMED code. Counts of terms, codes and links; one pooled
person count.

| figure | guards off | guards-v2 (hierarchy drops) | guards-v3 (release) |
|---|--:|--:|--:|
| Mondo mapped terms | 9,918 | 9,913 | 9,913 |
| Mondo used terms | 5,399 | 5,392 | 5,392 |
| Mondo reported terms (>20) | 3,175 | 3,163 | 3,165 |
| standard-exact links | 9,248 | 9,221 | 9,227 |
| climbed standard concepts | 27,165 | 26,326 | 26,333 |
| catalog entries, step 1 | 5,212 | 5,210 | 5,210 |
| catalog entries, step 2 | 19,307 | 19,080 | 19,109 |
| catalog entries, step 4 | 80,023 | 76,466 | 76,519 |
| HPO used terms | 1,369 | 1,374 | 1,371 |
| persons climbed (pooled) | 413,387 | 412,110 | 412,110 |

Review queue (`review.json`, the release's flag rows; a link reached from several source
codes has a row per code): 885 rows.

| level | declared | pending | kept | excluded |
|---|--:|--:|--:|--:|
| flag | 296 | 25 | 6 | 18 |
| near | 430 | 110 | 0 | 0 |

330 of the 345 flag-level rows have at least one code resolving through their link. The
release's own flagged links (`flagged_links_in_release_by_review`) are declared 296 and
kept 6: the 25 pending flag rows are not in the release.

## Interpretation
- **The guards move little.** Against guards off, the release loses 5 mapped terms, 7
  used terms and 21 standard-exact links (0.2%). Catalog entries fall 1.0% at step 2
  and 4.4% at step 4. The climb loses the most: 832 fewer climbed concepts (3.1%),
  because a removed link is also a climb target lost. Persons reaching a term by
  climbing fall 0.3%.
- **v2 against v3** differs by the 6 reviewed-and-kept links, as designed: 6 links, 2
  reported terms, 29 step-2 and 53 step-4 entries, 7 climbed concepts.
- **HPO gains a little** as the guards remove Mondo links (1,369 to 1,371 or 1,374):
  a concept that loses its exact Mondo term can fall to the HPO rung.
- **The queue is mostly the declared SNOMED flags** (296 at flag level, 430 near). Their
  only remedy is `EXCLUDED_MONDO_XREFS`; triaging them is the next step.
- **The 25 pending flag-level rows sit on declared links.** Run 2: only the 18 excluded
  rows are outside the release (removed by `excluded_maps_to`). In the release, every
  flag-level link is declared (296) or kept (6), 302 links for 327 rows, so the 25 pending
  rows are ICD or MeSH codes on links the term's SNOMED `same_as` already makes. A link
  takes its strongest row's state. Excluding such a row's Maps to would not remove the
  link; they are settled by the declared triage. `review.json` now carries each row's
  `link_review`, and the page counts pending by it (0 pending links in this run).
- **Closed (2026-12-29).** Phase 2 is done. The published payloads come from experiment
  `2026-12-29-1521-usage-release` (guards-v6, issue #3), not from this run.
