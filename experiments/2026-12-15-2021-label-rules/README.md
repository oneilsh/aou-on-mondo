---
status: pending
created: 2026-12-15
---

# Experiment 2026-12-15 — label-rules

## Intent
Follow-up to [2026-12-15-1936-label-sizing](../2026-12-15-1936-label-sizing/README.md).
Size two general rules for the labels of CHARMPheno's DAG-gated model, rules that are
one sentence each in the methods and replace case-by-case curation for the worst
failures:

1. **Disorder-only climb** (`Rungs.climb_disorders_only`): a standard concept climbs to a
   Mondo term only if it descends from SNOMED 'Disease' (4274025). Clinical findings
   (symptoms, signs, abnormal results) attest no disease label by climbing. In OMOP's
   SNOMED, `concept_class_id` is 'Clinical Finding' for disorders and findings alike, so
   descent from Disease is the separator (as in CHARMPheno's anchor selection,
   `charmpheno:claude/hybrid-domain-reliability-review-ckn2bq:analysis/cloud/anchor_hierarchy_cloud.py`).
   It replaces the HPO rung as the label filter: the HPO rung also claimed disorder codes
   (malignant hyperthermia, metabolic myopathy, meconium ileus, syndactyly), and it
   depends on HPO's frozen 2026-06-23 xrefs.
2. **Subtype capture** (`Guards.subtype_capture`, `guards.subtype_capture_rows`): a
   standard-exact link (t, s) that comes only from t's SNOMED `same_as` is dropped when a
   strict Mondo ancestor of t has its own ICD or MeSH code mapping to s. s is then the
   general concept, and the general term keeps it. This is the moyamoya pattern the
   previous run found (moyamoya disease 1, limb-girdle and congenital MD, EPO-receptor
   polycythemia), fixed from the vocabulary alone, so `condition_era` users get it too.

Both are off by default: the release mapping and its guard version do not move.

| config | rungs | guards |
|---|---|---|
| `era` | standard-exact, climb | guards-v3 |
| `source_climb_hpo` | source-exact, standard-exact, HPO-exact, climb | guards-v3 |
| `source_climb_disorders` | source-exact, standard-exact, climb (disorders only) | guards-v3 |
| `source_climb_disorders_subtype` | the same | guards-v3 + subtype capture |

What would settle it: if the disorder-only climb removes most of the climbed labels the
HPO rung removed while keeping the disorder nodes the HPO rung lost, it becomes the
label filter. If subtype capture removes the subtype nodes that source-exact removed (and
few others), it goes into the next guard version for review.

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin claude/label-sizing && git checkout claude/label-sizing && git pull --ff-only && make aou-run SLUG=label-rules
```

Outputs in `$RUNS_ROOT/2026-12-15-2021-label-rules/` as in the previous experiment. The
run also prints `[subtype]` lines (each captured subtype and the ancestor it returns
the concept to, by Mondo name) and `n_climb_findings_dropped` (concepts that no longer
climb).

## Run log
- 2026-12-15, run 1 (commit af70b05): completed. 4.1 GB billed, 1.59 slot-hours, 22 s for
  the query, 96 s end to end (4 ladders built in 65 s). 436,504 persons coded.

## Results
Run 1, full CDR. Pooled figures and counts of nodes.

| config | persons labelled | labels per labelled person (median) | climbed label share | nodes at T100 | exact-only | pooled climbed-only support share |
|---|--:|--:|--:|--:|--:|--:|
| era | 431,832 | 27.5 (26) | 0.291 | 3,319 | 3,073 | 0.223 |
| source_climb_hpo | 430,591 | 26.6 (24) | 0.263 | 3,297 | 3,056 | 0.204 |
| source_climb_disorders | 431,829 | 27.5 (26) | 0.291 | 3,308 | 3,056 | 0.222 |
| source_climb_disorders_subtype | 431,829 | 27.5 (26) | 0.292 | 3,301 | 3,052 | 0.222 |

| pair | persons whose labels differ | labels only first / only second | nodes T100 only first / only second |
|---|--:|--:|--:|
| era vs source_climb_hpo | 312,435 | 1,057,141 / 17,169 | 24 / 2 |
| era vs source_climb_disorders | 38,683 | 42,297 / 17,169 | 13 / 2 |
| era vs source_climb_disorders_subtype | 68,902 | 82,391 / 30,791 | 20 / 2 |
| source_climb_disorders vs …_subtype | 36,358 | 40,108 / 13,636 | 7 / 0 |

- **Disorder-only climb:** 123 standard concepts stop climbing. Against `source_climb`
  (experiment 2026-12-15-1936-label-sizing) it removes about 9.5k more labels and one node
  at T100 (retrograde amnesia). It does not reproduce the HPO rung's 1.02M.
- **Subtype capture:** 27 links. By Mondo name (subtype -> the ancestor that keeps the
  concept): residual stage of open angle glaucoma -> open-angle glaucoma; secondary
  hypertension -> hypertensive disorder; chronic pulmonary heart disease -> cor pulmonale;
  monoclonal paraproteinemia disease -> monoclonal gammopathy; Treacher-Collins syndrome
  -> mandibulofacial dysostosis; acute myocarditis -> myocarditis; malignant pleural
  mesothelioma -> pleural mesothelioma; human African trypanosomiasis -> trypanosomiasis;
  viral encephalitis -> encephalitis; malignant mesothelioma -> mesothelioma; juvenile
  dermatitis herpetiformis -> dermatitis herpetiformis; primary familial polycythemia
  due to EPO receptor mutation -> familial polycythemia; hypercholesterolemia, familial,
  1 -> familial hypercholesterolemia; southeast Asian ovalocytosis -> hereditary
  elliptocytosis; spondyloepiphyseal dysplasia congenita -> spondyloepiphyseal dysplasia;
  anencephaly 1 -> anencephaly; citrullinemia type I -> citrullinemia; moyamoya disease
  1 -> Moyamoya disease; periodontitis, chronic, adult -> chronic periodontitis;
  autoimmune lymphoproliferative syndrome type 1 -> ALPS; complex regional pain
  syndrome type 1 -> CRPS; metabolic syndrome X -> abdominal obesity-metabolic
  syndrome; avascular necrosis -> osteonecrosis; inherited epidermolysis bullosa ->
  epidermolysis bullosa; maculopapular cutaneous mastocytosis -> cutaneous
  mastocytosis; monosomy X -> Turner syndrome; adult acute respiratory distress syndrome
  -> acute respiratory distress syndrome.
- Nodes at T100 that subtype capture removes on top of source-exact + disorder-only
  climb (7): residual stage of open angle glaucoma, monoclonal paraproteinemia disease,
  acute myocarditis, anencephaly 1, periodontitis chronic adult, multiple congenital
  anomalies/dysmorphic syndrome-intellectual disability, adult acute respiratory
  distress syndrome.

## Interpretation
- **Disorder-only climb is nearly a no-op, and the hypothesis behind it was wrong.** Few
  findings climb at all: a code climbs only to a mapped SNOMED ancestor (a Mondo term's
  exact concept), and findings rarely sit under one. So the HPO rung's 1.02M labels were
  mostly SNOMED *disorders* that HPO also lists as phenotypes (SNOMED files many
  abnormalities, hypokalemia-like, as disorders). Descent from Disease does not separate
  what the HPO rung removes. Which Mondo nodes absorbed those labels is the next
  question (per-node drop ranking, names only).
- **Subtype capture does what it was built for, and is conservative when it is wrong.**
  Most of the 27 are the intended pattern (moyamoya 1, EPO-receptor polycythemia, FH
  type 1, citrullinemia type I, ALPS type 1, anencephaly 1, juvenile DH, SED congenita).
  A minority run the other way: Mondo hangs a specific ICD code on the general term
  (I40 is acute myocarditis; secondary hypertension, viral encephalitis, adult ARDS),
  and the rule moves the specific term's own concept up to the general one. The rule
  cannot tell the two directions apart, but its error only loses specificity (a label
  moves to the parent, which the closure counts anyway); it never adds a wrong, more
  specific disease. For a rare-disease label space that is the safe direction. 27 links
  is few enough to list in a supplement.
- **What the HPO rung's 1.02M labels were landing on** (from the 1936-label-sizing node
  table; the 40 nodes at T100 losing the largest share of support, names only). Two
  groups:
  - *grouping categories acting as sinks for phenotype codes:* cardiac ventricle
    disorder, skin vascular disease, splenic disorder, leukocyte disorder, visual pathway
    disorder, external ear disorder, carotid artery disorder, testicular disorder,
    neurocutaneous syndrome, disorder of extraembryonic membrane, papillary epithelial
    neoplasm, sensorineural hearing loss disorder; and glaucoma nodes (open-angle,
    angle-closure, primary and residual stages), likely fed by ocular hypertension and
    glaucoma-suspect codes. Removing these labels is the cleanup the rung is for.
  - *specific diseases that lose real-looking support:* meconium ileus, the papillomas,
    partial motor epilepsy, abducens nerve disorder, canker sore, fibrosis of bile duct,
    metabolic myopathy, syndactyly, malignant hyperthermia of anesthesia, toxic
    multinodular goitre, cheilitis, proliferative glomerulonephritis, seasonal allergic
    rhinitis, bronchitis, tracheobronchitis, empyema, hypotrichosis. Here HPO's xrefs
    claim codes that are as much the disease as a phenotype.
  Which codes feed each node decides between them; that needs a vocabulary-only list
  (HPO-claimed codes and the term each climbed to), no patient counts.

