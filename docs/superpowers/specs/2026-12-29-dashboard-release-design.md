# Dashboard release on Pages: design

Issue: [#3](https://github.com/oneilsh/aou-on-mondo/issues/3). Status: approved (maintainer,
2026-12-29). Builds on `2026-12-14-usage-dashboard-strategies-and-review-design.md`
(phases 1 and 2 done).

## Intent

Replace the old CHARMPheno dashboard (built before the guards; it still labels pregnancy
codes as peripartum cardiomyopathy) with this repository's dashboard showing the current
release mapping (guards-v6, mapping commons HPO xrefs) on CDR v9, under the egress floor.

## Goals

1. A workbench experiment `usage-release` that builds the release payloads
   (`mondo_usage.json`, `hpo_usage.json`, `review.json`) for the guards-on strategy.
2. The payloads committed to `dashboard/` after a disclosure check, run locally and again
   by the Pages workflow, with one shared check script.
3. The page footer shows the mapping identity: guard version, HPO version and HPO xref
   source, with the HPO statement (from #2) on hover.
4. The published CDR label is "All of Us CDR v9 (<cdm_release_date>)", not the BigQuery
   dataset id: the date tells mid-version updates apart (maintainer, 2026-12-29).
5. The phase 2 experiment's README closed out.
6. A drafted notice for the old page, which the maintainer places in CHARMPheno.

## Non-goals

- Phase 3 (strategy selector, comparison, split payload, deep links): a separate issue.
- Editing CHARMPheno from this repository (AGENTS.md).

## Approaches

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | Reuse `build_usage.py` as is (guards-on strategy), commit its payloads to `dashboard/`. | Built and tested in phases 1–2; payloads are about 14 MB per refresh in git history. |
| B | Host payloads as release assets and fetch them at deploy time. | Smaller history, but a new deploy path to build and test for no present need. |
| C | Do phase 3 first. | Delays replacing the misleading page. |

## Design

- **CDR label:** `identity.cdr_label(date)` gives "All of Us CDR v9 (2025-02-13)", the date
  read from OMOP `cdm_source.cdm_release_date` (`vocab.cdr_release_date()`), or "All of Us
  CDR v9" when the CDR does not fill it in (logged). `build_usage.py` writes it to every
  payload's `meta.cdr` and to `review.json`'s meta, in place of the dataset id.
- **Footer** (`renderSource` in `dashboard/index.html`): adds `guards <guard_version>`,
  `HPO <hpo_version>` and `HPO xrefs <identity.hpo_source_version>` (a title on the last
  carries the HPO statement). Missing fields show "—" (the sample payload has none).
- **Check script:** `scripts/check_dashboard_payloads.py [dir]` runs what the workflow runs
  today (`assert_cells_safe` on every non-sample `*_usage*.json`, `assert_review_safe` on
  every non-sample `review*.json`, no file but `index.html` is HTML, no concept-name keys)
  and exits non-zero on a failure. The workflow calls it.
- **Experiment** `usage-release`: `build_usage.py`, `guards: "on"`, `hpo_first_only: false`,
  `max_gb: 200`, `timeout_min: 15`. The maintainer downloads the three JSON files; the
  check script passes locally before they are committed.
- **Old page:** a short notice with a link to https://oneilsh.github.io/aou-on-mondo/,
  drafted on the issue.

## Left to the builder

Footer wording; where the check script prints; the notice wording.
