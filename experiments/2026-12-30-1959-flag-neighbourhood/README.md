---
status: done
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
- 2026-12-30, run 1 (commit f71b798): completed on a plain VM. The run log's
  `[neighbourhood]` line was not pasted; `flag_neighbourhood.json.gz` was downloaded and
  measured locally (figures below). Its identity is release r2's
  (`guards=guards-v6`, `vocab=v5.0 30-AUG-24`, Mondo 2026-06-02).

## Results
Vocabulary structure only (ids; no names, no patient figures).

| | |
|---|---|
| gzipped / raw | 934,679 / 3,531,990 bytes |
| flagged concepts (levels `flag` and `near`) | 766 |
| SNOMED concepts, all flags | 14,263 |
| `Is a` edges among them | 31,426 |
| concepts per flag: median / 90th percentile / largest | 24 / 220 / 3,987 |
| labelled concepts per flag: median / largest | 17 / 2,628 |

The two mock-up examples: osteoarthritis's flagged concept (SNOMED 396275006) has 36
concepts, 20 labelled; restricted to the paths to the 19 Mondo labels behind the flag, 36
concepts and 45 edges. Cerebellar ataxia's (SNOMED 85102008) has 82, 80 labelled; for its
18 labels, 20 concepts and 19 edges.

## Interpretation
Small enough to ship: under a megabyte gzipped, beside the dashboard payloads, loaded when
a flag is opened. The largest flags (a few thousand concepts) need the view to fold, which
it does already. In the mock-ups the SNOMED side shows real structure: osteoarthritis's
flagged labels reach SNOMED 396275006 through intermediate concepts, while cerebellar
ataxia's sit almost all directly beneath SNOMED 85102008. The file also lists, for each
flagged concept, labelled concepts Mondo does file under the label, which the view can
show as agreement.

Shipped (2026-12-30): the export now ships as `dashboard/flag_neighbourhood.json`, 1.7 MB
gzipped (9.4 MB raw) with the Mondo side added. That file is built locally by
`scripts/flag_neighbourhood_payload.py` from this export and the pinned Mondo release.
