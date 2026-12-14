# Usage dashboard, phase 1: the port, guards off (plan)

**Date:** 2026-12-14
**Spec:** [2026-12-14-usage-dashboard-strategies-and-review-design](../specs/2026-12-14-usage-dashboard-strategies-and-review-design.md), phase 1
**Source:** `charmpheno:main:analysis/cloud/mondo_usage_cloud.py` (commit 7f7883c), its tests
`charmpheno:main:analysis/cloud/tests/test_mondo_usage.py`, and the page
`charmpheno:main:mondo-usage-dashboard/` (same commit).

## Goal

The CHARMPheno driver's `source_climb` space with `--with-hpo`, on BigQuery plus pandas, fed by
our ladder instead of its own Spark tiers. Run it with guards off and compare with exp 0120 /
0122 (the equivalence check). Payload format unchanged (0122: cells at bin midpoints), so the
page is copied as it is.

## How the driver's tiers map onto the ladder

The driver resolves each `condition_occurrence` row by its (source, standard) concept pair:
source-exact, else standard-exact, else HPO-exact (on the standard concept), else climbed. That
is `CodeLadder.resolve`, and the ladder's tables are already disjoint by precedence. So:

- **Links:** `usage.link_rows(ladder)`: source-keyed rows (step 1) and standard-keyed rows
  (steps 2, 3, 4), each `(key_kind, concept_id, axis, target, step)`.
- **Counting** (`counting.COUNT_SQL`; this paragraph first described per-figure
  statements, superseded after run 3 of the experiment, below): one statement over `condition_occurrence` joined to the
  links: a source hit wins; otherwise the standard links apply. It groups by (axis, target,
  origin code), where the origin is the source concept, or the standard concept when no
  source concept was recorded. It returns the lowest step, the distinct persons (the cell),
  and the representative standard concept at that step (most persons, tie: lowest id). The
  survey figures (persons per step, rolled-up only, coded, unmatched codes, the HPO
  probe's per-concept counts) come from the same statement, in a long result keyed by
  `kind` (`counting.parse_counts`), so `condition_occurrence` is read once. Repeat
  diagnoses collapse first (distinct person, source, standard); anti-joins are LEFT JOIN
  ... IS NULL. Every BigQuery query is dry-run first, capped in bytes billed
  (`--max-gb`) and timed out (`--timeout-min`); `--sample-pct` counts a person sample
  for a trial run.
- **Links into BigQuery:** a BigQuery session temp table, filled by parameterized `INSERT`s of
  at most 20,000 rows (no named dataset; spec decision 6). The climb universe is
  `condition_occurrence`, which keeps the standard-keyed links to the concepts in use.
- **Pure assembly:** the driver's pure helpers move as they are: cells and the tripwire into
  `aou_mondo/disclosure.py`; skeleton, collisions, rare flags, climb chains, payload assembly
  and the summary into `aou_mondo/usage.py`. Spark code is not ported.
- **Climb chains:** `concept_ancestor` rows and `Is a` edges inside the climb closure, fetched
  with array parameters, then the driver's `build_climb_paths`.

## Tasks

1. Port the disclosure functions and their tests.
2. Port the pure usage helpers and their tests (the Spark tests are replaced by tests of the
   new pure functions and of the SQL).
3. `link_rows`, the cell SQL, and the catalog step (cells into per-term `source_codes`), with a
   pandas reference implementation; the SQL is tested in DuckDB against it on synthetic rows.
4. `BigQueryUsage`: session, temp table, queries.
5. `scripts/build_usage.py`: build the ladder, count, assemble both axes, write
   `mondo_usage.json`, `hpo_usage.json`, the `_nodes.tsv` files and `mondo_usage_summary.md`;
   an end-to-end test on the synthetic world with DuckDB standing in for BigQuery.
6. `dashboard/`: the page and the synthetic sample, copied.
7. Experiment `2026-12-14-usage-port-guards-off`, with the 0120 / 0122 figures to compare.

## Equivalence targets (exp 0120 run 2, 0122)

Mondo terms used 4,822; catalog entries by step 5,074 / 13,595 / 44,520 (steps 1, 2, 4); HPO
terms used 1,347; persons reaching a term by climbing 322,454. Settings: guards off, Mondo
2026-06-02, HPO 2026-06-23 first xref per SNOMED code (`hpo_first_only`), climb universe
`condition_occurrence`.

## Deviations from the driver (recorded as built)

- **Survey person figures in the payload are floored.** The driver wrote the cohort-wide
  person counts (persons per tier, HPO-probe person mass) into `meta.survey` raw and
  suppressed them only in the summary. `usage_run.public_survey` writes them as `≤20` when
  1 to 20. On the CDR they are far above the floor, so the published values do not change.
- **No per-term distinct-person totals are computed.** In cell mode the driver computed
  them but never published them; here `n_persons` is 0 and the counts come from cells only.
- **The climb universe is the standard concepts used in `condition_occurrence`**, where the
  driver climbed the unmatched concepts of the rows themselves: the same set, given the
  ladder never climbs an exact or HPO concept.

## Not in phase 1

Flags in the payload, strategies, the split payload files, Pages: phases 2 to 5.
