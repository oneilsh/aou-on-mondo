# Mondo usage dashboard

A single-file static page (`index.html`) showing how much of Mondo All of Us uses, counts
only. Copied unchanged from `charmpheno:main:mondo-usage-dashboard/` (commit 7f7883c); its
README there documents the views, the counting (cells per (term, source code) at AoU bin
midpoints, every aggregate a sum of published cells) and the mapping provenance.

- `mondo_usage.sample.json`: real Mondo hierarchy, synthetic seeded counts, labelled SAMPLE
  DATA. No patient data. The page falls back to it when no payload is present.
- Payloads (`mondo_usage.json`, `hpo_usage.json`) come from `scripts/build_usage.py` on the
  workbench (`make aou-run SLUG=...`). They are copied here only after a disclosure check;
  the Pages workflow re-runs `assert_cells_safe` on every committed payload before
  publishing.
- View locally: `python3 -m http.server` in this folder, then http://localhost:8000/.

Published from the default branch by `.github/workflows/pages.yml`. Design and the work still to come
(flags and review, strategies, comparison):
`docs/superpowers/specs/2026-12-14-usage-dashboard-strategies-and-review-design.md`.
