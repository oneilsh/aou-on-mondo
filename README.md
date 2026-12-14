# aou-on-mondo

A regenerable, versioned, Mondo-anchored mapping of All of Us EHR conditions to Mondo
disease terms, with per-code provenance and guards for documented failure modes, plus a
counts-only dashboard of Mondo usage in AoU. Supports the Mondo-in-All-of-Us mapping paper.

Status: the mapping core is ported (`aou_mondo`); the dashboard is not yet. See
[`docs/reports/2026-12-14-mapping-paper-handoff.md`](docs/reports/2026-12-14-mapping-paper-handoff.md)
for the plan and [`AGENTS.md`](AGENTS.md) for conventions.

No patient-level data lives in this repository. All published counts respect the AoU
disclosure floor (cells under 20 are not shown).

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
