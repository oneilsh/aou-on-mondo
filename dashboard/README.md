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
  flagged Mondo labels in the graph; a ⚑ icon in the drawer, on the Mondo label and on each code
  in its list that resolves through a flagged link), and the **review queue** (the ⚑ Review button; since issue #10 on the workbench copy only): the flagged links from `review.json`
  with their impact, filters, a decision and reason per link kept in the browser, and a
  TSV export, the review record that becomes `aou_mondo/guards.py` entries. Each score
  opens to list the Mondo terms behind it (from `review.json`). The run's `review.html`
  (the page with both payloads and a concept-name table embedded) also shows concept
  names in the queue and the drawer. It stays on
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
- **Flags** come from the hierarchy test: level `flag` (at least 10 Mondo labels,
  `HIERARCHY_MIN_UNRELATED`, that SNOMED files beneath the concept but Mondo files
  elsewhere) or `near` (at least 3, `HIERARCHY_NEAR_FLOOR`; `FLAG_MIN` and `FLAG_NEAR` in
  the page). In the drawer a flag is an icon only, in the explorer's flag colour (fainter
  for `near`), with the hover text "Explore the mapping neighborhood for detail on flagged
  sources"; a click opens the explorer with the flag neighbourhood open. A flagged label with no
  source codes has no explorer: its drawer ⚑ is a mark only, with the flag's words on hover. The graph tooltip
  carries a short line ("May be too broad: its SNOMED concept also covers 53 Mondo
  diseases filed elsewhere in Mondo.").
- **The drawer**: an **Explore mapping neighborhood** button above the source-code list
  opens the mapping explorer (only for a label with source codes), and clicking a code opens it on that code (cmd or ctrl-click
  still opens Athena). Below the list, a one-line key to the step marks and the counts.
  The subtree roll-up has no "Used terms" row, and there is no "Shares diagnoses with"
  list (the explorer shows which codes reach several Mondo labels).
- **Review queue: workbench only** (issue #10). `review.json` is not published, so the
  public page has no ⚑ Review button; the workbench copy `review.html` (with concept
  names) keeps the queue for curation.
- **Deep links** (issue #10): the address bar follows the view (`#v1=` + the state,
  compressed): search, selection, focus, expansions, collapses, pins, filters, zoom/pan and
  drag order. "Copy link" copies it. A link from an earlier data release opens with a
  notice and skips ids the release no longer has.
- **Before committing payloads here** (the repository is public: a pushed payload is
  published): `python scripts/check_dashboard_payloads.py dashboard --expect 3` (both
  payloads and the neighbourhood file), the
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

## The mapping explorer

One dialog per Mondo label or HPO phenotype, showing how every diagnosis reaches it:
source code (as recorded), OMOP Maps to, SNOMED Is a, Mondo same_as (or HPO
cross-reference), with the diagnoses on every step. Edges are coloured by relation and
their widths follow diagnoses. Design:
`docs/superpowers/specs/2026-12-30-mapping-explorer-design.md`.

- **Opening view**: the source codes covering 80% of the diagnoses (at least 8, at most
  40; all of them for 12 or fewer); the rest wait in "+ N more" boxes, and a folded box
  opens on click. A click on a box lights its route and pins its card beside it: what the
  hover card says, the ladder step that placed a code, the flag's count, and links to
  Athena and Monarch. The toolbar never moves the view (the label, or the flagged concept,
  stays where it is); opening the dialog, a link, Fit and Reset view do. Esc closes the Key,
  then clears the selection, then closes the dialog.
- **Toolbar**: Expand all, Reset view, Relation names, Collapse custom concepts (custom
  concepts, outside the OHDSI vocabularies, that reach the same box become one box, their
  diagnoses added up), ⚑ Flag neighborhood, ✓ Agreeing labels, Key; zoom and Fit. Drag to
  pan; scroll or pinch to zoom.
- **Hover cards**: a box or an edge under the pointer shows its details at reading size:
  the name, its role (source code, concept Mondo maps to, …), its diagnoses; an edge its
  relation, ends and load, and a folded chain (a pill on the edge, "· n steps") every
  node it stands for. Edges that carry no diagnoses to the label are dashed; a climb whose
  steps are not recorded is dotted. A source code with 1–20 diagnoses reads ≤20.
- **Flag neighbourhood** (flagged labels only; folded until opened by the ⚑ line, the
  header ⚑ or the toolbar): in a band below this label's flows, the SNOMED concepts that
  other Mondo labels map to beneath the flagged concept, the codes that flow into them and
  on to their own labels, and one Mondo hierarchy showing where Mondo files those labels
  (⚑, orange stripe). ✓ Agreeing labels adds this label's Mondo descendants found there
  (green stripe). More than 12 labels of a kind shows 8 and "+ N more".
- **SNOMED concepts show their codes only**: SNOMED CT text is licensed.
- **Deep links**: while the explorer is open, the link also holds its label, whether the
  neighbourhood and agreeing labels are open, whether "+ N more labels" was opened, and the
  selected box.

## The neighbourhood file

`flag_neighbourhood.json`, beside the payloads, holds what the flag neighbourhood draws:
ids, codes and Mondo labels only (no patient or diagnosis counts, no SNOMED CT text). Per
flagged concept: the SNOMED concepts beneath it that a Mondo label maps to, the concepts
on the paths between and their Is a edges, and the Mondo paths to those labels. It is
about 9.4 MB raw and 1.7 MB gzipped, and the page fetches it only when a neighbourhood is
first opened. It is drawn only if its mapping identity is the payload's. The file lists 790
(flagged concept, label) pairs, 81 of which the page cannot open (no code of that label
carries the flag in the payload); trimming them would need the payload at build time (left
for later).

It is built locally, from the workbench export of experiment
`2026-12-30-1959-flag-neighbourhood` (`flag_neighbourhood.json.gz`, the SNOMED side) and
the pinned Mondo release (the Mondo side):

```bash
python scripts/flag_neighbourhood_payload.py --export <the workbench export> --out dashboard/flag_neighbourhood.json
```

Rebuild it whenever the payloads are rebuilt, so that their identities match.
