---
status: done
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
- 2026-12-29, run 1 (commit 8e49084): completed on a plain Jupyter VM. The four gzipped
  files (5.2 MB in all) were downloaded through the Jupyter file browser, unzipped and
  checked against the sha256 sums printed on the workbench (all four match), validated
  with sssom-py (all four pass), and attached to the GitHub release
  [`mapping-guards-v6-2026-12-29`](https://github.com/oneilsh/aou-on-mondo/releases/tag/mapping-guards-v6-2026-12-29)
  (tag at 8e49084). Each file downloads from its `mapping_set_id` with the same sum.

## Results
Identity `aou_mondo=0.1.0|mondo=2026-06-02|hpo=monarch-mapping-commons@0707f87 (2026-12-22)|vocab=v5.0 30-AUG-24|guards=guards-v6|rungs=source_exact,standard_exact,hpo_exact,climb`.

| file | rows | raw | gzipped | sha256 |
|---|--:|--:|--:|---|
| `aou_mondo.sssom.tsv` | 20,099 | 4.7 MB | 0.67 MB | `b33546369f896e1f2fa13e32b59ab93f76221250031ecafc5ca2e7d189e8f9da` |
| `aou_mondo_hpo.sssom.tsv` | 2,732 | 0.31 MB | 0.06 MB | `a130ecea52a2e11bb8edfc355f18383be90a71871afc63912f3415ad2650ea9a` |
| `aou_mondo_climb.sssom.tsv` | 169,239 | 36.4 MB | 4.5 MB | `49b8a6e1f2d96ae1c67a78aa37574bf9fcb84de466df56d9f0e516b3b9037fbe` |
| `aou_mondo_excluded.sssom.tsv` | 23 | 0.01 MB | 0.003 MB | `fafd76790df6776c5a5732f43dd360206ef178745f391b91041ec6ae0343c562` |

Subjects: the main file has 18,150 `SCTID:` and 1,949 `ICD10CM:` rows (only the
ICD-10-CM rows carry a label); the climb file 85,419 `SCTID:` and 83,820 `OMOP:` rows.
Row counts match experiment 2026-12-28-2057-sssom-export run 3, as expected.

## Interpretation
The first release of the mapping as SSSOM. Later releases follow the same route: a run
with `release_tag` set, a checked copy, a release tagged per identity key.
