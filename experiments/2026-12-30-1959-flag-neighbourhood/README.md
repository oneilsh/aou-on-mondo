---
status: pending
created: 2026-12-30
---

# Experiment 2026-12-30 — flag-neighbourhood

## Intent
The provenance view's flag view draws Mondo and SNOMED side by side. The Mondo side comes
from the pinned Mondo release; the SNOMED side needs the vocabulary. This run writes, for
every flagged OHDSI standard concept (levels `flag` and `near`), the concepts beneath it
that a Mondo label maps to (with those labels), every SNOMED concept on the paths between,
and the `Is a` edges among them (`aou_mondo/flag_neighbourhood.py`), and logs how large
that is. Ids only: no concept names, no counts.

Question: is it small enough to ship with the dashboard? If the gzipped file is around a
megabyte or two, it can sit beside the payloads and load when a flag view opens. If it is
much larger, the next step is to trim it (flag level only, or only the paths to the labels
Mondo files elsewhere). A side interest: where SNOMED's structure sits below a Mondo label,
this shows the more specific SNOMED concepts Mondo has no links to.

## Run
On the workbench (a plain VM is enough: BigQuery and pandas), the build, the size line,
and the file's size:

```bash
cd ~/repos/aou-on-mondo && git fetch origin feat/provenance-view && git checkout feat/provenance-view && git pull --ff-only && make aou-run SLUG=flag-neighbourhood && grep -h "^\[neighbourhood\]" $HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-30-1959-flag-neighbourhood/summary.md && ls -l $HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-30-1959-flag-neighbourhood/guards_on/flag_neighbourhood.json.gz
```

Then download `flag_neighbourhood.json.gz` from
`workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-30-1959-flag-neighbourhood/guards_on/`
with the Jupyter file browser.

## Run log

## Results

## Interpretation
