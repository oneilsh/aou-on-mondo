# Usage dashboard, phase 2: guards on, link flags, the review queue (plan)

**Date:** 2026-12-14
**Spec:** [`2026-12-14-usage-dashboard-strategies-and-review-design.md`](../specs/2026-12-14-usage-dashboard-strategies-and-review-design.md),
sections "Link flags and review" and "Phases" (2).
**Follows:** phase 1, closed by experiment `2026-12-14-usage-port-guards-off`.

## Scope

1. **Several strategies in one run.** `build_usage.py --strategies aou_mondo,aou_mondo_guards_off,aou_mondo_v2`
   builds one ladder per strategy (`Guards()`, `GUARDS_OFF`,
   `GUARD_SETTINGS["guards_v2_equivalent"]`) and runs one counting query per strategy:
   about 1 slot-hour each at phase 1's cost. Each strategy's payloads go in
   `<out>/<strategy>/`. Without `--strategies` the run is phase 1's (one strategy from
   `--guards`, in `<out>/`), so closed experiments still re-run.
   The page keeps loading one `mondo_usage.json`; the selector and the split payload are
   phase 3.
2. **Flags in the payload** (the `aou_mondo` strategy; the others carry the flags their own
   ladder has, which for guards off is none):
   - per catalogued code (steps 2 and 4): `flag: [n_unrelated, level, review]`, the flag it
     inherits (`CodeLadder.flag_of`; for a climbed code, the highest-scoring flagged link it
     climbed through). Taken at the code's representative standard concept (`std`), as the
     rest of its provenance is.
   - per term: `flag: {n, level, review}` over the term's own flagged links (excluded ones
     included): the highest score, `flag` level before `near`, and the most urgent review
     state (pending, then declared, kept, excluded).
3. **`review.json`**: one row per flagged link of the guards-on build (`build.flags`: term,
   source code, standard concept, score, level, SNOMED twin, review state), plus
   **impact**: the codes resolving through the link (exact and climbed) and the sum of
   their published cells. Impact comes from the `aou_mondo` cells for links in the
   release, and from the `aou_mondo_guards_off` cells for excluded links (null when that
   strategy was not counted). Only published cells are summed (`publish_cell`), so it is
   safe on the spec's argument; codes are counted as identities.
4. **The page**:
   - a flag glyph on flagged terms in the graph, coloured by review state;
   - flags in the drawer (term pill; per-code mark; named in the mapping-path dialog);
   - a review-queue view (toolbar button): filters by review state, source vocabulary and
     score band; sorted by impact times score; per row a decision (exclude Maps to,
     exclude xref, keep, undecided) and a reason, saved in the browser;
   - a TSV export in the spec's columns.
   Loads `review.json` beside the payload; `review.sample.json` (synthetic) beside the
   sample.
5. **Tripwire**: `review.json` carries no person figure but impact sums of published cells;
   the Pages workflow checks it.
6. **Experiment** `2026-12-14-guards-before-after`: the three strategies on v9; reports
   per-strategy used terms, catalog entries by step, and the flagged links by review state
   with their impact. The first triage of the 296 declared SNOMED flags uses its
   `review.json`.

## Not in this phase

Strategy selector, split payload, deep links (phase 3); OMOP2OBO (phase 4); publishing real
payloads (phase 5, after a disclosure check).
