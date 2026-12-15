---
status: done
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
- 2026-12-15, run 2 (commit aecf366): full run, 4.1 GB billed, 1.24 slot-hours, 29 s for
  the query, 78 s end to end. 436,504 persons coded.

## Results
**Run 2 (full CDR; thresholds 100 and 150).** Pooled figures and counts of nodes.

| config | persons labelled | labels per labelled person (median) | climbed label share | nodes at T100 | exact-only | pooled climbed-only support share | nodes >50% / >90% climbed-only |
|---|--:|--:|--:|--:|--:|--:|--:|
| era | 431,832 | 27.5 (26) | 0.291 | 3,319 | 3,073 | 0.223 | 531 / 150 |
| era_hpo | 430,591 | 26.6 (24) | 0.263 | 3,306 | 3,073 | 0.204 | 488 / 139 |
| source_climb | 431,832 | 27.5 (26) | 0.291 | 3,310 | 3,056 | 0.222 | 532 / 150 |
| source_climb_hpo | 430,591 | 26.6 (24) | 0.263 | 3,297 | 3,056 | 0.204 | 490 / 139 |

| pair | persons whose labels differ | labels only first / only second | persons labelled only first | nodes T100 only first / only second |
|---|--:|--:|--:|--:|
| era vs era_hpo | 309,491 | 1,024,457 / 0 | 1,241 | 13 / 0 |
| era vs source_climb | 30,547 | 32,729 / 17,169 | 0 | 11 / 2 |
| era vs source_climb_hpo | 312,435 | 1,057,141 / 17,169 | 1,241 | 24 / 2 |

Nodes at T100 that the HPO rung removes (13): chronic tic disorder, squamous papilloma,
skin papilloma, squamous cell skin papilloma, partial motor epilepsy, malignant
hyperthermia of anesthesia, muscular channelopathy, metabolic myopathy, abducens nerve
disorder, syndactyly, carcinoma of pharynx, fibrosis of bile duct, meconium ileus.

Nodes at T100 that source-exact removes (11): malignant mesothelioma, pleural cancer,
juvenile dermatitis herpetiformis, primary familial polycythemia due to EPO receptor
mutation, amyotrophic neuralgia, moyamoya disease 1, non-Langerhans cell histiocytosis,
limb-girdle muscular dystrophy, maculopapular cutaneous mastocytosis, acquired primary
ovarian failure, congenital muscular dystrophy. It adds 2: lymphocytic colitis,
dystrophies primarily involving the retinal pigment epithelium.

246 nodes are supported at T100 only with climbed labels (`era`); a sample of 40 by name
was reviewed in chat.

Run 1 (the 10% trial, thresholds counted at 10 and 15) agreed with run 2 to within a few
nodes on every figure.

## Interpretation
- **The HPO rung changes labels widely and the node set barely.** It removes 8.6% of all
  labels (1.02M; all climbed), touching 72% of labelled persons; 1,241 lose every label
  (0.3%); 13 nodes fall below T100. But several of the 13 are disorders, not symptom
  junk (malignant hyperthermia, metabolic myopathy, meconium ileus, syndactyly): HPO
  lists malformations and many diseases as phenotypes, so its xrefs claim SNOMED
  disorder codes too. Proposed instead: only SNOMED disorders (descendants of 'Disease',
  4274025) climb; findings attest no label (experiment 2026-12-15-2021-label-rules).
- **Source-exact removes over-specific labels.** Its 11 removed nodes share one pattern:
  the general ICD code is the `same_as` of the general term, but OMOP standardizes it to a
  SNOMED concept that Mondo lists as `same_as` of a subtype (I67.5 Moyamoya disease ->
  SNOMED 'moyamoya disease' = `same_as` of moyamoya disease 1; G71.0 muscular dystrophy
  -> limb-girdle and congenital MD; D75.0 familial polycythemia -> EPO-receptor
  polycythemia; L13.0, E28.3, G54.5 likewise). The standard path labels every such
  patient with the subtype. None of these SNOMED codes is shared with another term's
  `same_as`, so the collision checks miss it. Source-exact precedence (not a union)
  fixes it; a vocabulary-only rule (subtype capture) can fix it for `condition_era` too.
- **Climbed-only support is about 22%.** 246 nodes (7%) are supported only with climbed
  labels. Most are specific codes rolling up to their disease; a few rare congenital
  nodes are suspicious in an adult cohort (anencephaly, anencephaly 1, megalodactyly,
  arthrogryposis syndrome, luxation of globe) and belong in a name-level review.
- The node count at T100 (3,319) is close to CHARMPheno 0175's 3,229 kept nodes: the
  whole-CDR, whole-record approximation is a fair stand-in.
