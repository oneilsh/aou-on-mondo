---
status: pending
created: 2026-12-15
---

# Experiment 2026-12-15 — mapping-stats

## Intent
Describe the release mapping with vocabulary-only figures, for the methods text and the
explainer page:
- the rule: rungs `source_climb_hpo`, guards-v4;
- the climb's universe: every OHDSI standard Condition concept;
- no patient data is read.

The figures (`build.mapping_stats`):
- Mondo human-disease and rare terms;
- Mondo cross-references matched in the vocabulary, by vocabulary;
- standard-exact links, and those that exist through only one vocabulary (which answers
  how much the MeSH cross-references contribute);
- codes and terms per rung;
- guard counts.

## Run
On the workbench (vocabulary only; a few minutes):

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/cool-goodall-6tpuld && git checkout claude/cool-goodall-6tpuld && git pull --ff-only && make aou-run SLUG=mapping-stats
```

The run prints `[stats]` lines and writes `guards_on/mapping_stats.json` with the ladder
tables. All of these are counts of terms, codes and links.

## Run log
<dated entries>

## Results
<counts of terms, codes and links>

## Interpretation
<what you concluded>
