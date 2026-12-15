---
status: pending
created: 2026-12-15
---

# Experiment 2026-12-15 — label-sizing

## Intent
CHARMPheno's DAG-gated model (the clinical paper) takes each document's Mondo labels from
a code map. Before switching it to this repository's ladder, size what the label rule's
choices do to the labels and to the node set the model prunes on. Four configs
(`aou_mondo.labels`), each also read exact-only (climbed labels dropped):

| config | rungs | what it stands for |
|---|---|---|
| `era` | standard-exact, climb | the model today (`condition_era`: no source concept) |
| `era_hpo` | + HPO-exact | HPO-claimed symptom codes stop climbing to disorders |
| `source_climb` | + source-exact | an ICD code that is a term's own xref labels that term |
| `source_climb_hpo` | both | |

Questions:
1. **HPO rung:** how many labels and labelled persons does it remove, and how many nodes
   fall below the support threshold?
2. **Source-exact:** how many labels change when a term's own ICD codes label it directly
   (needs the source concept: `condition_occurrence`, which the model's corpus does not
   use today)?
3. **Climbed-only support:** what share of each supported node's support comes from
   persons whose only evidence at or below the node is climbed codes, and how many nodes
   are supported only because of them?

If the HPO rung removes few nodes, adopt it for the labels. If many broad nodes are
mostly climbed-only, consider exact-only labels (climbed codes stay tokens). If
source-exact moves labels for many persons, build the model's labels from
`condition_occurrence`.

**Approximations:** whole record per person on the whole CDR, not CHARMPheno's 365-day
label window and training split (0175: 296,311 documents); support thresholds 100 and 150
stand in for minDocsPerNode 100. Guards-v3, climb universe = codes in
`condition_occurrence`.

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/label-sizing && git checkout claude/label-sizing && git pull --ff-only && make aou-run SLUG=label-sizing
```

Outputs in `$RUNS_ROOT/2026-12-15-1936-label-sizing/`:
- `label_sizing_summary.json`: pooled figures and counts of nodes, person counts floored.
  Safe to copy into the repository.
- `label_sizing_nodes.tsv`: per-node support per config. Workbench only; do not commit.

The run prints `[labels]` lines per config and per config pair.

Run 1 is a 10% trial (`sample_pct: 10`); if its cost is reasonable, set `sample_pct: 0`
for run 2.

## Run log
<dated entries: launches, failures and their fixes, with commits>

## Results
<aggregate figures only (counts of nodes; person figures floored)>

## Interpretation
<what you concluded>
