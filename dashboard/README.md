# Mondo usage dashboard

A single-file static page (`index.html`) showing how much of Mondo All of Us uses, counts
only. Copied from `charmpheno:main:mondo-usage-dashboard/` (commit 7f7883c); its
README there documents the views, the counting (cells per (term, source code) at AoU bin
midpoints, every aggregate a sum of published cells) and the mapping provenance.

- `mondo_usage.sample.json`: real Mondo hierarchy, synthetic seeded counts, labelled SAMPLE
  DATA. No patient data. The page falls back to it when no payload is present.
  Since phase 2 its terms also carry synthetic link flags (`flag`), written by
  `scripts/make_review_sample.py` with `review.sample.json` (synthetic flags and impact
  on real Mondo terms and codes), which the page loads beside the sample.
- Payloads (`mondo_usage.json`, `hpo_usage.json`) come from `scripts/build_usage.py` on the
  workbench (`make aou-run SLUG=...`). They are copied here only after a disclosure check;
  the Pages workflow re-runs `assert_cells_safe` on every committed payload before
  publishing.
- **Changes since the copy** (phase 2, plan
  `docs/superpowers/plans/2026-12-14-usage-dashboard-phase-2.md`): link flags (a ⚑ on
  flagged terms in the graph, coloured by review state; a pill in the drawer; a mark on
  each code that resolves through a flagged link, and a note in its mapping-path dialog),
  and the **review queue** (the ⚑ Review button; since issue #10 on the workbench copy only): the flagged links from `review.json`
  with their impact, filters, a decision and reason per link kept in the browser, and a
  TSV export, the review record that becomes `aou_mondo/guards.py` entries. Each score
  opens to list the Mondo terms behind it (from `review.json`). The run's `review.html`
  (the page with both payloads and a concept-name table embedded) also shows concept
  names everywhere: in the queue, the drawer and the mapping-path dialog. It stays on
  the workbench, since SNOMED CT text is licensed; `review.json` and
  everything here carry no names, and the Pages workflow refuses any file that does. The header no
  longer names the CDR version; the footer shows the payload's.
- **⚑ Show flagged** (graph toolbar) pins every term with a flag-level link into the
  graph; a second click unpins them. In the queue, **Expand all scores** opens every
  score's list of the terms behind it.
- **HPO statement** (Methods tooltip): the HPO step's SNOMED cross-references were removed
  from HPO on 2026-09-01 and come from the Monarch mapping commons file (pinned at
  `0707f87`), so the step cannot be rerun on a current HPO release; with HPO's required
  acknowledgement and versions (ADR `2026-12-28-hpo-snomed-xrefs-from-mapping-commons`).
- **Footer:** plain-language sources (All of Us CDR, Mondo, HPO), the counting rule with a
  link to the methods, and links to the released mapping files and the source code; the
  technical provenance (guard version, HPO xref source, OMOP vocabulary, count space) is
  hover text. The CDR shows as "All of Us CDR v9 (<release date>)", or "(queried <date>)"
  when the CDR does not record one (from OMOP `cdm_source`; never the BigQuery dataset id).
- **Flags** carry a short line (e.g. "May be too broad: its SNOMED concept also covers 53
  Mondo diseases filed elsewhere in Mondo. Not reviewed yet.") in the drawer pill, the
  graph tooltip and the code's mapping-path note. Hovering or focusing any ⚑ (or its
  pill, or the note's "What this means" link) opens an explainer, and a click pins it:
  two small figures (dilated cardiomyopathy, a link that fits; tularemia, one that is too
  wide), what the count is for this link, the thresholds (`HIERARCHY_MIN_UNRELATED` 10,
  `HIERARCHY_NEAR_FLOOR` 3; `FLAG_MIN` and `FLAG_NEAR` in the page), and why a flag is
  reviewed rather than dropped. The diseases in the figures are illustrative.
- **Review queue: workbench only** (issue #10). `review.json` is not published, so the
  public page has no ⚑ Review button; the workbench copy `review.html` (with concept
  names) keeps the queue for curation.
- **Deep links** (issue #10): the address bar follows the view (`#v1=` + the state,
  compressed): search, selection, focus, expansions, collapses, pins, filters, zoom/pan and
  drag order. "Copy link" copies it. A link from an earlier data release opens with a
  notice and skips ids the release no longer has.
- **Before committing payloads here** (the repository is public: a pushed payload is
  published): `python scripts/check_dashboard_payloads.py dashboard --expect 2`, the
  same check the Pages workflow runs, plus a count so a wrong folder cannot pass. It
  fails on a missing folder and on trial payloads (`--sample-pct`).
- **Search in the graph** is a layer on browsing (maintainer, 2026-12-29): matches (the 60
  most prevalent) and their lineage are always shown, marked with a dashed accent ring;
  expand, collapse, focus and click work as usual and keep the search. Clearing the box
  drops the matches you did not touch; the ones you clicked or expanded stay pinned. In
  the tree and table views search is still a filter. Regression tests:
  `tests/test_dashboard_search.py` and `tests/test_dashboard_features.py` (headless
  Chrome; skipped without it).
- View locally: `python3 -m http.server` in this folder, then http://localhost:8000/.

Published from the default branch by `.github/workflows/pages.yml`. Design and the work still to come
(flags and review, strategies, comparison):
`docs/superpowers/specs/2026-12-14-usage-dashboard-strategies-and-review-design.md`.
