---
status: pending
created: 2026-12-29
---

# Experiment 2026-12-29 — sssom-release-r2

## Intent
Rebuild the SSSOM files for release `mapping-guards-v6-2026-12-29-r2` (issue #14), which
supersedes `mapping-guards-v6-2026-12-29` (experiment
[2026-12-29-1434-sssom-release](../2026-12-29-1434-sssom-release/README.md)). The mapping
is unchanged (same identity, same guard version). Only the HPO file changes: it now lists
every OHDSI standard concept with an HPO cross-reference, with `ladder_resolution` = `hpo`
(the ladder's HPO step) or `mondo` (an exact Mondo label claims the concept first).

Expected: the main, climb and exclusions files have the same rows as the first release
(only `mapping_set_id` and `mapping_date` differ). The HPO file keeps its 2,732 `hpo`
rows and gains the `mondo` rows: the `[sssom] aou_mondo_hpo by ladder_resolution` line
counts them.

## Run
On the workbench, the build, the ids, the counts, each file's sha256, then one zip of the
four files to download (vocabulary only; about 5 MB):

```bash
cd ~/repos/aou-on-mondo && git fetch origin feat/hpo-full && git checkout feat/hpo-full && git pull --ff-only && make aou-run SLUG=sssom-release-r2 && grep -h "^\[sssom\]" $HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-29-1644-sssom-release-r2/summary.md && cd $HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-29-1644-sssom-release-r2/guards_on/sssom && grep -h -m1 "^# mapping_set_id" *.sssom.tsv && sha256sum *.sssom.tsv && rm -f sssom_release.zip && python3 -c "import zipfile,glob; z=zipfile.ZipFile('sssom_release.zip','w',zipfile.ZIP_DEFLATED); [z.write(f) for f in sorted(glob.glob('*.sssom.tsv'))]; z.close()" && ls -l sssom_release.zip
```

Then download `sssom_release.zip` from
`workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs/2026-12-29-1644-sssom-release-r2/guards_on/sssom/`
with the Jupyter file browser. Locally: unzip, check the sha256 sums, validate with
sssom-py, attach the four `.sssom.tsv` files to the release.

## Run log
<dated entries: launches, failures and their fixes, with commits>

## Results
<row counts, sizes, sha256 of each released file>

## Interpretation
<what you concluded>
