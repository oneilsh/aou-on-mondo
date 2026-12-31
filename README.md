# aou-on-mondo

A regenerable, versioned, Mondo-anchored mapping of All of Us EHR conditions to Mondo
disease terms, with per-code provenance and guards for documented failure modes, plus a
counts-only dashboard of Mondo usage in AoU. Supports the Mondo-in-All-of-Us mapping paper.

**Dashboard** ([`dashboard/`](dashboard/)): a static, counts-only page of Mondo labels and
HPO phenotypes used in All of Us, published to GitHub Pages. "Explore mapping
neighborhood" shows, for one of them, each source code that reaches it, every mapping step
with its diagnoses, and, for a flagged link, where SNOMED and Mondo disagree. See
[`dashboard/README.md`](dashboard/README.md).

Status: the mapping core (`aou_mondo`) and the dashboard are ported. See
[`docs/reports/2026-12-14-mapping-paper-handoff.md`](docs/reports/2026-12-14-mapping-paper-handoff.md)
for the plan and [`AGENTS.md`](AGENTS.md) for conventions.

No patient-level data lives in this repository. All published counts respect the AoU
disclosure floor (cells under 20 are not shown).

## The mapping as SSSOM

`scripts/build_mapping.py --sssom` writes the release mapping as four
[SSSOM](https://mapping-commons.github.io/sssom/) files: exact links to Mondo labels,
HPO-step links, climbed links (with the SNOMED path of each climb) and the curated
exclusions. [`docs/sssom.md`](docs/sssom.md) explains the rows and every column.
`python scripts/sssom_sample.py` writes the same files for the synthetic test world, to
read the format locally. Released files: GitHub release
[`mapping-guards-v6-2026-12-29-r2`](https://github.com/oneilsh/aou-on-mondo/releases/tag/mapping-guards-v6-2026-12-29-r2)
(guards-v6, Mondo 2026-06-02, OMOP vocabulary v5.0 30-AUG-24).

**HPO:** the HPO step's SNOMED cross-references were removed from HPO on 2026-09-01
(obophenotype/human-phenotype-ontology#11730). We read them from the Monarch mapping
commons file `hp-snomed-xref.sssom.tsv`, pinned at commit `0707f87`; **the HPO step cannot
be rerun on a current HPO release**. The HPO hierarchy is HPO 2026-06-23.

**Attribution:** Mondo (CC BY 4.0); HPO (cite Köhler et al., Nucleic Acids Res 2014,
and give the version; https://hpo.jax.org/app/license); the OMOP vocabularies (OHDSI).

## Quick start

```bash
pip install -e ".[test]"   # pandas + pytest; add bigquery off the AoU workbench
make test                   # synthetic fixtures, no BigQuery or Spark
make aou-run SLUG=guards-one-at-a-time   # on the workbench: runs experiments/<date>-<slug>/
```

```python
from aou_mondo.build import build_mapping
from aou_mondo.ladder import COUNT_SPACES
from aou_mondo.ontology import load_mondo
from aou_mondo.vocab import BigQueryVocab

b = build_mapping(load_mondo(), BigQueryVocab(), rungs=COUNT_SPACES["source_climb"])
b.ladder.resolve(source_concept_id, standard_concept_id)   # -> step, via, axis, targets
source_table, standard_table = b.ladder.tables()           # the vocabulary-only mapping
```
