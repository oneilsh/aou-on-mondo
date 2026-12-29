---
status: pending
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
<dated entries: launches, failures and their fixes, with commits>

## Results
<aggregate figures only (counts of terms and codes; patient figures under the egress floor)>

## Interpretation
<what you concluded>
