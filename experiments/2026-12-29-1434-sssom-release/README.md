---
status: pending
created: 2026-12-29
---

# Experiment 2026-12-29 — sssom-release

## Intent
Build the SSSOM files for the first GitHub release of the mapping (issue #2), tagged
`mapping-guards-v6-2026-12-29`, so each file's `mapping_set_id` is its release address
(`https://github.com/oneilsh/aou-on-mondo/releases/download/mapping-guards-v6-2026-12-29/<file>.sssom.tsv`).
Same configuration as experiment
[2026-12-28-2057-sssom-export](../2026-12-28-2057-sssom-export/README.md) run 3, which the
maintainer read on the workbench, plus the release tag; the HPO comparison is not rerun.
Expected: the same row counts and chain counts as that run (`mapping_date` and
`mapping_set_id` change, nothing else).

## Run
On the workbench, the build, then each file's sha256 (to check the copy) and a gzipped
copy to download (vocabulary only; about 4.8 MB in all):

```bash
cd ~/repos/aou-on-mondo && git fetch origin release/sssom-guards-v6 && git checkout release/sssom-guards-v6 && git pull --ff-only && make aou-run SLUG=sssom-release && cd $HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-29-1434-sssom-release/guards_on/sssom && grep -h -m1 "^# mapping_set_id" *.sssom.tsv && sha256sum *.sssom.tsv && gzip -kf *.sssom.tsv && ls -l *.gz
```

The four `.sssom.tsv.gz` files are then downloaded through the Jupyter file browser,
unzipped and checked against the sha256 sums, and the `.sssom.tsv` files attached to the
release.

## Run log
<dated entries: launches, failures and their fixes, with commits>

## Results
<row counts, sizes, sha256 of each released file>

## Interpretation
<what you concluded>
