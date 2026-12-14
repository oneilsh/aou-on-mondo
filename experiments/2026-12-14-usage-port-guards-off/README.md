---
status: pending
created: 2026-12-14
---

# Experiment 2026-12-14 — usage-port-guards-off

## Intent

The equivalence check for the dashboard port (handoff step 3; spec
[2026-12-14-usage-dashboard-strategies-and-review-design](../../docs/superpowers/specs/2026-12-14-usage-dashboard-strategies-and-review-design.md),
phase 1; plan
[2026-12-14-usage-dashboard-phase-1](../../docs/superpowers/plans/2026-12-14-usage-dashboard-phase-1.md)).
The ported driver (BigQuery plus pandas, fed by our ladder) runs with guards off, in the
`source_climb` space with the HPO axis, HPO first xref per SNOMED code. It should
reproduce CHARMPheno exp 0120 run 2
(`charmpheno:main:docs/experiments/0120-mondo-usage-provenance-split.md`), as quoted in the
handoff §2a:

| figure | 0120 run 2 |
|---|---|
| Mondo terms used | 4,822 |
| Mondo terms reported | 3,063 |
| catalog entries (term, code) by step 1 / 2 / 4 | 5,074 / 13,595 / 44,520 |
| HPO terms used | 1,347 |
| persons reaching a term by climbing | 322,454 |

The script prints one `[equivalence]` line per figure and writes `equivalence.json`.

What a difference would mean:

- **"Reported" terms will differ** and that is expected: 0120 published exact counts over
  20, so a term was "reported" when its total exceeded 20; since 0122 a term is "reported"
  when at least one of its cells is above the floor. Compare "used" instead.
- **Catalog entries:** we count every (term, code) cell (`catalog_entries_by_step`) and,
  separately, the entries in the payload after the per-term display cap of 400
  (`..._in_payload`). Whichever matches 0120 tells us how it counted.
- **Small differences** are plausible from the CDR or vocabulary having moved, the Mondo
  cache, or the climb universe (here: standard concepts in `condition_occurrence`; the
  driver climbed exactly the rows' unmatched concepts, which should be the same set).
  Large ones mean a rung differs, and are explained or fixed before phase 2.

Disclosure: the run writes payloads to the run directory only. They are not committed or
published until a disclosure check (spec phase 5). The summary and the `[equivalence]`
lines carry counts of terms and codes, and cohort-wide person figures suppressed under the
floor.

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only && make aou-run SLUG=usage-port-guards-off
```

The scrubbed record is `$RUNS_ROOT/2026-12-14-usage-port-guards-off/summary.md`.

## Run log
- 2026-12-14, run 1: failed after the ladder (16 s) at the first counting query, 403 "User
  does not have permission to query table ... condition_occurrence". The same table had
  been queried plainly in the ladder build, so the refusal was of copying CDR rows into a
  session temp table (`CREATE TEMP TABLE hits AS SELECT ...`). Fix: `hits` is inlined as a
  subquery in each query; only the vocabulary-only `links` stays a temp table
  (`BigQueryUsage`).
- 2026-12-14, run 2: the same 403 at the first counting query: queries in a BigQuery
  session cannot read the CDR at all. Fix: no session and no temp tables; the links go
  with each query as three INT64 array parameters (`BigQueryUsage`), the way the ladder
  build's vocabulary queries pass ids.
- 2026-12-14, run 3: cancelled. The first counting query ran 28 minutes and used 634
  slot-hours before it was stopped (output was buffered by the runner's tee, so it looked
  hung; now line-buffered, with a `[bq]` line per query). Causes: the attribution
  self-joined uncollapsed condition rows, a `NOT IN (subquery)` anti-join, and one query
  per figure, each re-reading `condition_occurrence`. Fix (`counting.COUNT_SQL`): one
  statement for every figure; repeat diagnoses collapse to distinct (person, source,
  standard) first; anti-joins are LEFT JOIN ... IS NULL; each query is dry-run, capped in
  bytes billed (`max_gb`) and timed out by BigQuery (`timeout_min`). Run 4 is a trial on
  about 1% of persons (`sample_pct: 1`), to measure bytes and slot time before the full run.
- 2026-12-14, run 4 (1% trial): completed. Dry run 4.1 GB; billed 4.1 GB, 9.19
  slot-hours, 701 s, for about 1% of persons. Ladder: 54,503 links (step 1: 10,814;
  2: 9,248; 3: 2,635; 4: 31,806). Too slow for 1% of the data: the cost came from the
  sample-independent part, the `links` subquery, which joined two 54k-element arrays
  on their offsets and was re-evaluated at each reference. Fix: one packed INT64 array
  (`vocab.pack_links`), no join. Run 5 repeats the 1% trial; its slot-hours times 100
  bound the full run. Trial figures are not compared with 0120 (a sample). The HPO
  probe's climbed concepts with an exact HPO term are 0 by construction: the HPO rung
  takes precedence over the climb (as in 0120, handoff section 3).
- 2026-12-14, run 5 (1% trial, packed links): completed. Billed 4.1 GB, 0.12
  slot-hours, 5 s for the counting query (run 4: 9.19 slot-hours, 701 s); every figure
  identical to run 4. The full run is bounded at about 12 slot-hours (100 times the
  trial). Run 6: the full run, sample removed.
- 2026-12-14, run 6 (full): completed. Counting query 4.1 GB billed, 0.93 slot-hours
  (run 3's first query: 634 slot-hours and unfinished). Figures under Results.
  Checking them against CHARMPheno showed two faults in this experiment's reference,
  not in the port. (a) 0120 ran on CDR R2024Q3R8 (v8): the `cdr` in the meta of the
  payload it published (charmpheno:main:mondo-usage-dashboard/mondo_usage.json). Ours is
  v9 (`C2025Q4R6`), with a newer vocabulary, so person-level figures cannot match.
  (b) 0120's catalog figures are in-payload counts (capped at 400 codes per term; the
  published payload holds 5,073 / 13,595 / 44,521), but run 6 compared them with our
  uncapped totals. `build_usage.py` now compares in-payload with in-payload, and adds
  the mapping-side stats (mapped terms, codes), which do not depend on the CDR's persons.

## Results
Run 6, v9 CDR, guards off, HPO first xref per SNOMED code. Counts of terms and codes, and
pooled cohort-wide person counts.

| figure | ours (v9) | 0120 (v8) | ratio |
|---|--:|--:|--:|
| Mondo mapped terms | 9,918 | 9,927 | 1.00 |
| codes mapped (Mondo xrefs) | 10,768 | 10,772 | 1.00 |
| Mondo used terms | 5,399 | 4,822 | 1.12 |
| Mondo reported terms (>20) | 3,175 | 3,063 (2,882 in the published payload) | 1.04 |
| HPO used terms | 1,322 | 1,347 | 0.98 |
| persons source-exact | 304,299 | 247,122 | 1.23 |
| persons standard-exact | 415,294 | 325,284 | 1.28 |
| persons climbed | 413,387 | 322,454 | 1.28 |
| persons rolled-up only | 408,359 | 311,334 | 1.31 |
| catalog entries, all (steps 1 / 2 / 4) | 5,212 / 19,307 / 80,023 | not recorded | |
| catalog entries, in payload (steps 1 / 2 / 4) | 5,212 / 19,208 / 59,235 | 5,074 / 13,595 / 44,520 | 1.03 / 1.41 / 1.33 |
| collision terms: shared-concept / climb-tie / mixed | 182 / 1,078 / 601 | 297 / 494 / 1,400 | |

Persons coded: 436,504 of 747,029; on any mapped Mondo term 430,948 (98.7% of coded).

## Interpretation
A run-level equivalence with 0120 is not possible: 0120 counted CDR v8, and this
workspace holds v9. What can be checked agrees:

- **Mapping side** (independent of the CDR's persons): mapped terms 9,918 against 9,927,
  codes 10,768 against 10,772, HPO terms used 1,322 against 1,347. The small gaps fit the
  newer vocabulary (v5.0 30-AUG-24).
- **Counting:** the SQL equals the pandas reference on synthetic rows (tests), and the
  assembly helpers are the driver's, unchanged.
- **Person figures** rise 23 to 31% at every tier, consistently, as a larger CDR would
  give.
- **Catalog entries:** step 1 is bounded by the xref codes and barely moves (+3%). Steps
  2 and 4 count every code in use, so they grow with the cohort's long tail of rarely
  used codes (+41%, +33% in payload). This is plausible, not proven.
- **Collision split:** the counts moved (mixed 1,400 to 601; climb-tie 494 to 1,078). The
  driver builds this input the same way we do, so the shift is in the data or the
  vocabulary, not the port. It is unexplained beyond that.

A stronger check would run CHARMPheno's driver on v9 (a Spark cluster). It would separate
the CDR from the port, and it would be the only way to explain the collision shift.

