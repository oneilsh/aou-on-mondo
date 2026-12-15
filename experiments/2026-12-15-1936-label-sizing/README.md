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

Run 1 was a 10% trial (`sample_pct: 10`); run 2 is the full run (`sample_pct: 0`). From
run 2 the run also prints `[nodes]` lines: the ids and labels (no counts) of the nodes
that change between configs, and of the nodes supported only with climbed labels, at the
first threshold.

## Run log
- 2026-12-15, run 1 (commit 9a27ab1): 10% trial, completed in 66 s end to end (the `[bq]`
  cost line was not captured). 44,101 persons coded in the sample; figures below.
- 2026-12-15, run 2: full run, with the `[nodes]` lists.

## Results
**Run 1 (10% trial; thresholds 100 and 150 counted at 10 and 15).** Pooled figures and
counts of nodes.

| config | persons labelled | labels per labelled person (median) | climbed label share | nodes at T100 | exact-only | pooled climbed-only support share | nodes >50% / >90% climbed-only |
|---|--:|--:|--:|--:|--:|--:|--:|
| era | 43,610 | 27.5 (26) | 0.292 | 3,347 | 3,109 | 0.224 | 520 / 159 |
| era_hpo | 43,479 | 26.6 (24) | 0.264 | 3,336 | 3,109 | 0.205 | 478 / 149 |
| source_climb | 43,610 | 27.5 (26) | 0.292 | 3,339 | 3,096 | 0.223 | 523 / 160 |
| source_climb_hpo | 43,479 | 26.5 (24) | 0.264 | 3,327 | 3,096 | 0.204 | 481 / 149 |

| pair | persons whose labels differ | labels only first / only second | persons labelled only first | nodes T100 only first / only second |
|---|--:|--:|--:|--:|
| era vs era_hpo | 31,409 | 103,520 / 0 | 131 | 11 / 0 |
| era vs source_climb | 3,093 | 3,291 / 1,727 | 0 | 10 / 2 |
| era vs source_climb_hpo | 31,691 | 106,813 / 1,727 | 131 | 22 / 2 |

At T150 the node counts fall by about 10% in every config; the differences between
configs are about the same.

## Interpretation
Run 1 (trial; to confirm on run 2):
- **The HPO rung changes labels widely and the node set barely.** It removes about 8.6%
  of all labels (all climbed: exact labels are unchanged), touching 72% of labelled
  persons; 131 lose every label (0.3%), and 11 of 3,347 nodes fall below T100. Symptom
  codes were climbing into disorders for most patients, a few labels each.
- **Source-exact matters little in aggregate.** 7% of persons change labels, net fewer
  labels (3,291 removed, 1,727 added), 10 nodes out and 2 in. Which nodes those are
  decides whether to build labels from `condition_occurrence` (run 2's lists).
- **Climbed-only support is large.** About 22% of the pooled support of supported nodes
  comes from persons with only climbed codes at or below the node (20% with the HPO rung).
  238 nodes (7%) exist at T100 only because of climbed labels; 159 are over 90%
  climbed-only. Exact-only labels would remove those nodes, not refine them.
- The node count at T100 (3,347) is close to CHARMPheno 0175's 3,229 kept nodes, a sanity
  check on the approximation (whole record, whole CDR, 10% sample).
