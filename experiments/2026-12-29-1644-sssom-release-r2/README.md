---
status: done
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
- 2026-12-29, run 1 (commit 9d6b3af): completed. `sssom_release.zip` (5.3 MB, zip CRC
  ok) downloaded and unzipped; the workbench sums were not pasted, so the copy was checked
  by the zip CRC and against the previous release: the main, climb and exclusions files'
  data rows are byte-identical to `mapping-guards-v6-2026-12-29` (only `mapping_set_id`
  differs), and the HPO file's `hpo` rows are exactly that release's 2,732 rows. All four
  validate with sssom-py. Attached to release
  [`mapping-guards-v6-2026-12-29-r2`](https://github.com/oneilsh/aou-on-mondo/releases/tag/mapping-guards-v6-2026-12-29-r2)
  (tag at 9d6b3af); each file downloads from its `mapping_set_id` with the same sum. The
  first release's notes now point to it.

## Results

| file | rows | raw | sha256 |
|---|--:|--:|---|
| `aou_mondo.sssom.tsv` | 20,099 | 4.7 MB | `06e7294cb4ee1c3d25746725f5171fa16253de099a0404536cd3b894e6b4e4d2` |
| `aou_mondo_hpo.sssom.tsv` | 4,207 | 0.49 MB | `bf77e67b31c52131f79010a14ce77e61d3fd592358bb4dd47f52e50ed245de7e` |
| `aou_mondo_climb.sssom.tsv` | 169,239 | 36.4 MB | `266f07e2b253570dc996444ad05e60af1583f29abb22fb1cc5ddc004f0e445e8` |
| `aou_mondo_excluded.sssom.tsv` | 23 | 0.01 MB | `a1ebbeb17efb6a7aeaffb73f48aaa19c44c4a0b9941f815c712fcd1f0fd9f6fd` |

HPO file by `ladder_resolution`: 2,732 `hpo` rows; 1,475 `mondo` rows on 1,380 OHDSI
standard concepts, each of which has a `standard_exact` row in the main file.

## Interpretation
About a third of the OHDSI standard concepts with an HPO cross-reference (1,380) are
claimed by an exact Mondo label first; the previous HPO file left them out without saying
so. The file is now a fuller OMOP to HPO view, and the flag keeps the ladder's use of it
unambiguous.
