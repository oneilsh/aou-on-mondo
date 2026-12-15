---
status: pending
created: 2026-12-15
---

# Experiment 2026-12-15 — hpo-claims

## Intent
The HPO rung removes about 1.02M climbed labels (experiment 2026-12-15-1936-label-sizing).
Of the 40 nodes losing the largest share of support, some are grouping categories that
phenotype codes were climbing into (splenic disorder, leukocyte disorder, glaucoma nodes)
and some are specific diseases that lose real-looking support (syndactyly, meconium ileus,
malignant hyperthermia, papillomas). This run lists, from the vocabulary alone, which
codes the HPO rung claims for each of those nodes, and how far each climbed.

The hypothesis to test: the disease-like claims climb one SNOMED level (the Mondo term's
concept is the code's immediate parent: "syndactyly of fingers" under "syndactyly"), while
the phenotype-into-category climbs are longer or land on grouping terms. If so, one
general refinement ("an HPO-listed code still labels a disease whose concept is its
immediate SNOMED parent") recovers the disease nodes. If not, or if the rule would be
hard to state, keep the HPO rung as it is and accept the loss.

## Run
On the workbench (vocabulary only; about 2 minutes):

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/label-sizing && git checkout claude/label-sizing && git pull --ff-only && make aou-run SLUG=hpo-claims
```

Outputs in `$RUNS_ROOT/2026-12-15-2055-hpo-claims/`: `hpo_claims.tsv` (every claimed code with names: SNOMED
text, workbench only) and `hpo_claims_summary.json` (counts of codes by climb level and
target kind). Printed: the summary and `[claim]` lines per node.

## Run log
<dated entries>

## Results
<counts of codes; no patient data is read>

## Interpretation
<what you concluded>
