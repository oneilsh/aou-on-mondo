---
status: done
created: 2026-12-29
---

# Experiment 2026-12-29 — usage-release

## Intent
Build the dashboard's release payloads for Pages (issue #3; design
`docs/superpowers/specs/2026-12-29-dashboard-release-design.md`): the release mapping
(guards-v6, HPO xrefs from the mapping commons) counted over `condition_occurrence` on
CDR v9, so https://oneilsh.github.io/aou-on-mondo/ can replace the old CHARMPheno page.
The payloads are published, so they pass the disclosure check twice: `assert_cells_safe`
in the run, and `scripts/check_dashboard_payloads.py` before the commit and again in the
Pages workflow.

Expected against experiment 2026-12-14-guards-before-after (guards-v3): somewhat more
Mondo labels used and reported, from the hereditary tumour syndromes guards-v6 returns
(experiment 2026-12-28-1647-susceptibility-diseases: 63 labels, 16 reported); the HPO
axis nearly unchanged (the HPO source switch moves 5 standard codes).

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin feat/dashboard-release && git checkout feat/dashboard-release && git pull --ff-only && make aou-run SLUG=usage-release && grep -E "^\[(usage|review|links|paths|bq)\]" $HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-29-1521-usage-release/summary.md
```

The `[usage] CDR:` line shows the published CDR label (with the CDR release date from
`cdm_source`, or without one). Then download from
`workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-29-1521-usage-release/`
with the Jupyter file browser: `dashboard_payloads.zip`, which holds exactly
`mondo_usage.json`, `hpo_usage.json` and `review.json` (counts at bin midpoints; no
names). **Not** `review.html`: it carries concept names and stays on the workbench (the
zip never includes it).

Before anything is committed (the repository is public, so a pushed payload is
published), on the laptop:

```bash
rm -rf ~/Downloads/usage-release && mkdir -p ~/Downloads/usage-release && unzip -q ~/Downloads/dashboard_payloads.zip -d ~/Downloads/usage-release && cd ~/Documents/projects/tislab/monarch/aou-on-mondo && .venv/bin/python scripts/check_dashboard_payloads.py ~/Downloads/usage-release --expect 3
```

Expected: three `safe:` lines, `checked 3 payloads`, no `FAIL:` line, exit 0. Then copy
the three files into `dashboard/`, run the check again on `dashboard/` with `--expect 3`,
and only then commit.

## Run log
- 2026-12-29, run 1 (commit 1f9bf6a): completed. `dashboard_payloads.zip` (2.5 MB; 17.6 +
  1.6 + 0.9 MB unzipped) downloaded; `check_dashboard_payloads.py --expect 3` passed;
  identity guards-v6, HPO xrefs from the mapping commons; no dataset id, no names. But
  the CDR label had no date: AoU CDR v9's `cdm_source` table leaves `cdm_release_date`
  empty. Not committed. Fixed: the label takes `cdm_source.source_release_date` next,
  then the run's own date ("All of Us CDR v9 (queried 2026-12-29)"). Run 2 rebuilds the
  payloads with it.
- 2026-12-29, run 2 (commit eb380bf): completed (the counting query came from BigQuery's
  cache: same SQL, 0 GB billed). Label "All of Us CDR v9 (queried 2026-12-29)" (AoU
  fills neither `cdm_release_date` nor `source_release_date`). Zip downloaded (2,457,476
  bytes, matching the run's line); `check_dashboard_payloads.py --expect 3` passed on the
  download and again on `dashboard/`; a headless render of the page shows the footer
  provenance and both axes. Payloads committed to `dashboard/`.

## Results
Run 2. Identity `aou_mondo=0.1.0|mondo=2026-06-02|hpo=monarch-mapping-commons@0707f87 (2026-12-22)|vocab=v5.0 30-AUG-24|guards=guards-v6|...`.

| | Mondo axis | HPO axis |
|---|--:|--:|
| mapped terms | 9,964 | 1,886 |
| used (≥1 person) | 5,415 (54.3%) | 1,367 |
| reported (>20) | 3,160 | 845 |
| used-small (≤20) | 2,255 | 522 |

- Rare-disease Mondo labels used: 2,655 of 6,387.
- Links: 53,122 (step 1 10,883; step 2 9,216; step 3 2,732; step 4 30,291); climb chains
  reconstructed for 30,222 of 30,291 (concept, term) pairs.
- Pooled persons: 747,029 in total; 436,504 with a coded condition; 430,593 on a mapped
  Mondo label; 394,764 on an HPO phenotype.
- Review queue: 897 flagged link rows (flag level: 300 declared, 18 excluded, 6 kept, 26
  pending; near: 437 declared, 110 pending).

Payload files: `mondo_usage.json` 17.6 MB, `hpo_usage.json` 1.6 MB, `review.json` 0.9 MB.

## Interpretation
The Mondo figures match experiment 2026-12-28-1647-susceptibility-diseases run 2 (used
5,415, reported 3,160), as they should: the same guards-v6 ladder on the same CDR. These
payloads replace the sample on https://oneilsh.github.io/aou-on-mondo/ once merged to the
default branch.
