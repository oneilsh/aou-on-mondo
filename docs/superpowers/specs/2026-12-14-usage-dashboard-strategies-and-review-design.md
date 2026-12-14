# Mondo usage dashboard: port, link flags and review, mapping strategies (design)

**Date:** 2026-12-14
**Status:** accepted 2026-12-14 (maintainer answers below); phase 1 in progress
**Builds on:** handoff step 3
([2026-12-14-mapping-paper-handoff](../../reports/2026-12-14-mapping-paper-handoff.md));
ADR [2026-12-14-hierarchy-test-flags-not-drops](../../decisions/2026-12-14-hierarchy-test-flags-not-drops.md);
CHARMPheno's dashboard design
`charmpheno:main:docs/superpowers/specs/2026-11-02-mondo-usage-mapping-provenance-design.md`
(with its Revisions 2 and 3), driver `charmpheno:main:analysis/cloud/mondo_usage_cloud.py`
and page `charmpheno:main:mondo-usage-dashboard/index.html` (commit 7f7883c).

## Intent

The dashboard answers "how much of Mondo does All of Us use, and through which codes",
counts only. This design moves it into this repository and gives it two new jobs:

1. **Review.** guards-v3 flags links instead of dropping them, so the dashboard becomes
   the place a flagged link is reviewed: what it captures, how many diagnoses ride on it,
   and a decision that ends up as a curated entry in `aou_mondo/guards.py`.
2. **Compare mapping strategies.** The same page shows usage under any *link set*: ours
   with guards on, ours with guards off or in the guards-v2 behavior (handoff §7.1), and
   other mappings such as OMOP2OBO (§7.5 to §7.7), side by side, on the same
   disclosure-safe cells.

## Non-goals

- Changing the counting unit or the disclosure scheme. Revision 3 of the CHARMPheno design
  (cells per (term, source code), published at AoU bin midpoints, every aggregate a sum of
  published cells, no `frac`) is adopted as it is.
- Writing from the page to the repository. The page exports review decisions; a person
  (or an agent, with the maintainer's approval) commits them.
- Patient-level views of any kind, and the topic-model dashboard.
- Per-patient agreement between strategies (who is in cohort A and not B). Only cell sums.

## Constraints

- **Egress floor 20** (`aou_mondo.disclosure.EGRESS_FLOOR`). Port `publish_cell`,
  `cell_sums`, `rollup_cells` and `assert_cells_safe` from the CHARMPheno driver into
  `aou_mondo/disclosure.py`; don't write second versions.
- **No Spark** (ADR 2026-12-14-bigquery-and-pandas-not-spark): counts are BigQuery SQL,
  assembly is pandas and plain Python, on the Jupyter VM.
- **Identity:** every payload records the identity tuple of each strategy it contains;
  for a strategy that is not ours, its own source and version instead.
- **Names:** the payload carries ids only, as today (SNOMED licensing). ICD names resolve
  client-side from NIH Clinical Tables; SNOMED links to Athena. The review export carries
  ids only too.
- **Old payloads still load** (CHARMPheno's 0122 format), with the new panels hidden.

## Architecture

The work splits cleanly along the line ADR 2026-12-14-the-ladder-is-a-vocabulary-only-table
already drew: link sets are vocabulary-only; counts are the only patient-derived part.

```
            vocabulary only (no egress concern)              patient-derived (egress floor)
 Mondo ---> build_mapping ---> link set "aou_mondo" ---+
 OMOP2OBO -> import_strategy -> link set "omop2obo" ---+--> count_cells (BigQuery) --> cells
 (others) ------------------> link set "..."  --------+       per (strategy, term, code)
                                                                    |
                                    assemble (pandas) <-------------+
                                    assert_cells_safe
                                          |
                    graph.json + usage_<strategy>.json + compare_<a>__<b>.json
                                          |
                                   index.html (static, Pages)
```

### A link set (strategy)

A strategy is a table of links in the shape the ladder already writes, so ours needs no
conversion:

| column | meaning |
|---|---|
| `key_kind` | `source` (matched on `condition_source_concept_id`) or `standard` (`condition_concept_id`) |
| `concept_id` | the OMOP concept matched |
| `target_id` | Mondo id (or HP id on the HPO axis) |
| `step`, `via` | ladder step 1 to 4 for ours; the strategy's own category otherwise (below) |
| `flag_n_unrelated`, `flag_level`, `flag_review` | the hierarchy flag the link carries, or empty |
| `std`, `path` | provenance: the standard concept passed through, and the climb chain |

A record resolves the way `CodeLadder.resolve` does: a `source` hit first, else a
`standard` hit; and a code with an exact target never climbs. A strategy with only
standard-keyed links (OMOP2OBO) simply never hits the first branch. One generic resolver
serves every strategy, so differences between strategies are differences of links, never
of counting code.

Strategies in the first version:

| name | source | notes |
|---|---|---|
| `aou_mondo` | `build_mapping`, guards on (guards-v3) | the release; default view |
| `aou_mondo_guards_off` | `build_mapping(GUARDS_OFF)` | handoff §7.1 before/after |
| `aou_mondo_v2` | `GUARD_SETTINGS["guards_v2_equivalent"]` | what the hierarchy drops cost |
| `omop2obo` | imported (phase 4) | standard-keyed; `via` = OMOP2OBO's mapping category |

### Counting

One BigQuery pass per strategy over `condition_occurrence`. The strategy's links are passed
as array query parameters (about 11k source and 150k standard links; well inside BigQuery's
request limit) or, if that proves too slow, loaded into a scratch table (the maintainer
names the dataset; don't guess one). The query returns, per (target, source concept), the
number of distinct persons with that source code whose rows resolve to the target, plus
each row's step: exactly the CHARMPheno cells. Nothing patient-level leaves BigQuery; the
cells pass through `publish_cell` before anything is written.

### Payload files

- `graph.json`: the Mondo graph, labels, rare flags, mapped-term list, identity of the
  Mondo release. Shared by all strategies (it is most of today's 12 MB).
- `usage_<strategy>.json`: per term, its published cells (code, step, `n`), split and roll-up
  sums, flags on its links, provenance (`std`, `path`, the `concepts` id table), and the
  strategy's identity. Same node fields as the 0122 payload, so the page's count code is
  reused.
- `compare_<a>__<b>.json` (optional, computed offline): per term, the concept-level
  agreement categories of §7.5 (below), which need the two link sets but no patient data.
  The count side of a comparison is computed in the page from the two usage files.
- `review.json`: the flagged links with their scores, review states and impact (below).
- `summary.md`: the disclosure-safe summary, as today: counts of terms, cohort-wide
  distinct-person figures suppressed with `suppress_count`, never sums of per-term parts.

## Disclosure

Nothing new is published except more cells and sums of published cells:

- A strategy's cells are published exactly like today's: 0, or a bin midpoint (10, 30, 50, …).
- **Every comparison figure is computed from published cells only** ("band both sides,
  then difference", AGENTS.md). The page's A-minus-B count for a term is the difference of
  two sums of midpoints. The assembler never computes a true difference.
- Why that is safe: each published cell reveals only its bin. Two binned cells for the same
  (term, code) under two strategies reveal two bins, as two runs of today's dashboard
  would; arithmetic on them can only recover midpoints. The tripwire checks every file
  (`assert_cells_safe` on each `usage_*.json`; and that no `compare_*` or `review` file
  carries a person figure that is not a sum of published cells).
- **Review impact** (diagnoses riding on a link) is the sum of the published cells of the
  codes that resolve through it, so it is safe on the same argument. The flag scores are
  vocabulary-only.
- `summary.md` keeps CHARMPheno's rule: counts of terms, and cohort-wide distinct-person
  counts suppressed under the floor. No per-strategy sum of per-term parts.

## Link flags and review

### What the page shows

- **On a term:** a flag badge when any of its links is flagged (`flag` level; `near` on
  hover only), coloured by review state: `pending` loud, `declared` amber, `kept` and
  `excluded` quiet. Glyph plus colour, as with the steps.
- **In the drawer:** each source code shows the flag it inherits (its own link's, or, for a
  climbed code, the highest-scoring flagged link it climbed through, as
  `CodeLadder.flag_of` does). The mapping-path dialog names the flagged link.
- **Review queue view** (new): one row per flagged link: term, source code (ICD name via
  NIH), standard concept (Athena link), score, review state, and **impact**: the number of
  codes resolving through the link (exact and climbed) and their summed published cells.
  Sorted by impact × score by default; filters by review state, source vocabulary and
  score band. This is where the 296 `declared` SNOMED flags of experiment
  2026-12-14-guards-v3-check get triaged.
- **Excluded links stay visible** in the queue (their codes and the cells they would have
  carried come from the `aou_mondo_guards_off` strategy), so a past decision can be revisited.

### Decisions and the export

Each queue row takes one decision: **exclude this 'Maps to'** (an `EXCLUDED_MAPS_TO`
entry), **exclude this xref** (an `EXCLUDED_MONDO_XREFS` entry; the only remedy for a
`declared` SNOMED link), **keep** (`REVIEWED_KEEP_MAPS_TO`), or **undecided**, with a free-
text reason. The page saves decisions in the browser and exports them as a TSV:

`mondo_id, source_vocabulary_id, source_concept_code, standard_concept_id, decision, reason,
reviewer, date, guard_version_reviewed, score`

The export is the review record. It is committed as a dated report
(`docs/reports/YYYY-MM-DD-<slug>-link-review.md` with the TSV beside it) and turned into
commented entries in `aou_mondo/guards.py` in the same change, with a guard-version bump,
exactly as the first review was (2026-12-14-hierarchy-drop-review). The maintainer
decides; an agent may prepare the change.

## Strategy comparison

- **Selector:** a primary strategy drives the graph (sizes, colours, hide-unused); an
  optional second strategy turns on comparison.
- **Per term, with a comparison on:** A count, B count, and A − B, each a sum of published
  cells; node colour switches to a diverging scale on A − B; the drawer lists codes present
  in one strategy and not the other, and codes whose step or target differs.
- **Concept-level agreement** (handoff §7.5), from `compare_<a>__<b>.json`: for each
  condition concept used in AoU, the category of A's resolved term(s) against B's:
  `same`, `A ancestor of B`, `A descendant of B`, `disjoint`, `only A`, `only B`. Shown as
  counts of concepts per term and as a whole-CDR table, weighted by concepts and by
  published cells.
- **Before/after for the guards** (§7.1) is the comparison `aou_mondo_guards_off` vs
  `aou_mondo`, with nothing special-cased. The named cases (O90.3, tularemia,
  thrombophilia) are links in the deep-link list below.
- **Deep links:** the URL carries strategy, comparison, selected term and view, so a
  figure in the paper can cite a dashboard state.

## Importing OMOP2OBO (phase 4)

- **Licence first.** Confirm the licence of the OMOP2OBO mapping release before downloading
  or publishing anything derived from it; record it in the import's docstring and in an ADR.
  Not yet checked.
- **Which release.** The npj Digital Medicine 2023 release (Mondo 2020-09-14, HPO 2020-08-11,
  SNOMED 2018) or the SSSOM conversion used in the JAMIA Open 2025 paper; choose with the
  maintainer.
- **Bringing it to our versions:**
  - Mondo ids: resolve obsolete ids through Mondo 2026-06-02's `replaced_by` (and
    `consider`, reported separately, never auto-resolved); count what could not be resolved.
  - OMOP concepts: resolve concepts no longer standard in the CDR v9 vocabulary through
    `Maps to` (and `Concept replaced by`); count the rest.
  - Keep OMOP2OBO's mapping category (exact / ancestor / manual / similarity, as its files
    name them) as `via`, so the comparison can split by it.
- **No guards applied** to an imported strategy. It is compared as published. Our flags can
  still be computed on its links, as an extra column, to ask whether it shares our failure
  cases (§7.7).

## Phases

Each phase ends with a workbench experiment and leaves the dashboard deployable.

1. **Port, guards off: the equivalence check** (handoff step 3). Port the counting and
   assembly (cells, roll-ups, provenance and chains, HPO axis, survey) onto the ladder
   tables, BigQuery plus pandas; port the page unchanged. Run `aou_mondo_guards_off` in
   the `source_climb` space with HPO. Compare with exp 0120 run 2 /
   0122 aggregates: Mondo terms used (4,822); catalog entries by step (5,074 / 13,595 /
   44,520); HPO terms used (1,347); persons reaching a term by climbing (322,454). Any
   difference is explained or fixed before phase 2.
2. **Guards on, flags, and the review queue.** `aou_mondo` and `aou_mondo_v2` strategies;
   flag badges, drawer flags, review queue, export. Experiment: the guards before/after
   (§7.1), and the first triage of the declared SNOMED flags.
3. **Strategy selector and comparison** among our own strategies; the split payload
   (`graph.json` + `usage_*.json`); deep links.
4. **OMOP2OBO import** and the agreement view (§7.5 to §7.7).
5. **Pages.** A workflow in this repository publishing `dashboard/` (the page plus
   payloads committed after a disclosure check), replacing the CHARMPheno deployment at
   `/mondo-aou-usage/` once the maintainer agrees.

Phases 1 and 2 can share one workbench run if both are built first.

## Code layout (proposed)

- `aou_mondo/disclosure.py`: the ported cell functions and the tripwire.
- `aou_mondo/strategies.py`: the link-set type, the generic resolver, our strategies from
  `build_mapping`, and (phase 4) the OMOP2OBO import. Pure.
- `aou_mondo/usage.py`: the counting SQL (via `vocab`'s BigQuery client) and payload assembly
  (pure, tested on synthetic cells).
- `scripts/build_usage.py`: the workbench entry point, run through `make aou-run`.
- `dashboard/`: `index.html`, a synthetic sample payload (real Mondo structure, seeded
  counts, labelled SAMPLE DATA, as today), the published payloads.

## Decisions (maintainer, 2026-12-14)

1. **Pages:** publish from this repository. The maintainer enables Pages.
2. **Payload shape:** left to the builder. Split files as proposed (`graph.json` plus one
   `usage_<strategy>.json` per strategy), so the page loads only what it shows.
3. **Strategies published:** all of them, every one under the egress floor (each usage file
   passes `assert_cells_safe`).
4. **OMOP2OBO:** the latest release. The maintainer contacts the authors before any
   comparison against it is published.
5. **Reviewers:** the maintainer is the only reviewer for now. The export keeps a `reviewer`
   column so more can be added later.
6. **Scratch dataset:** unknown. So the counting avoids needing one: the link set is passed
   as array query parameters, and, if a join on them is slow, materialized inside a
   multi-statement query as a `CREATE TEMP TABLE` (script temp tables need no dataset).
   A named dataset is asked for only if both fail.
