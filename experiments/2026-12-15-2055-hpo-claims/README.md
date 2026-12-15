---
status: done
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
- 2026-12-15, run 1 (commit e3d3ddd): completed in 37 s (ladders 35 s). No patient data
  read.

## Results
The HPO rung takes **1,072 codes** out of the climb (1,267 code-term pairs).

| climb level (SNOMED separation) | codes | pairs to a grouping term | pairs to a leaf term |
|--:|--:|--:|--:|
| 1 | 544 | 556 | 68 |
| 2 | 341 | 417 | 11 |
| 3 | 147 | 169 | 1 |
| 4 | 32 | 35 | 2 |
| 5-6 | 8 | 8 | 0 |

Per node (the 40 of label-rules), by name; SNOMED code -> the term it climbed to:
- **Phenotypes into categories** (cleanup): left/right bundle branch block, ventricular
  hypertrophy, fascicular blocks -> cardiac ventricle disorder (15 codes); splenomegaly,
  asplenia, accessory spleen, splenic cyst -> splenic disorder (7); leukocytosis,
  lymphocytosis, monocytosis -> leukocyte disorder; impacted cerumen, macrotia,
  prominent ear -> external ear disorder (7); retractile testis, hydrocele, testicular
  microlithiasis -> testicular disorder (6); flushing -> skin vascular disease;
  premature rupture of membranes -> disorder of extraembryonic membrane.
- **Wrong climbs the rung happens to stop:** solar lentigo -> squamous cell skin
  papilloma (5 papilloma nodes); primary open angle glaucoma -> residual stage of open
  angle glaucoma AND residual stage angle-closure glaucoma (6 glaucoma nodes); toxic
  uninodular goiter -> toxic multinodular goitre; biliary cirrhosis -> fibrosis of bile
  duct; radicular cyst -> odontogenic cyst (via periapical bone loss).
- **Genuine disease labels lost:** cystic fibrosis with meconium ileus -> meconium ileus;
  malignant hyperthermia caused by anesthetic -> malignant hyperthermia of anesthesia;
  syndactyly of toes/fingers -> syndactyly; abducens nerve palsy -> abducens nerve
  disorder; mitochondrial myopathy -> metabolic myopathy; epilepsia partialis continua ->
  partial motor epilepsy; acute bronchitis -> bronchitis; empyema of pleura -> empyema;
  angular cheilitis -> cheilitis; aphthous ulcer -> canker sore; congenital/bilateral
  sensorineural hearing loss -> sensorineural hearing loss disorder; IgA nephropathy ->
  proliferative glomerulonephritis; neurofibromatosis syndrome -> neurocutaneous
  syndrome.

## Interpretation
- **The immediate-parent refinement does not separate the groups.** Half the claimed codes
  (544) climb one level, and at level 1 the targets are grouping terms 556 times to 68
  leaf terms; the junk (bundle branch block -> cardiac ventricle disorder, splenomegaly
  -> splenic disorder) is level 1 too. Restricting to level 1 -> leaf terms keeps 68
  pairs, which mix genuine (malignant hyperthermia, meconium ileus) and wrong (solar
  lentigo -> papilloma, POAG -> residual-stage glaucoma) climbs. No one-sentence rule
  separates them; per the maintainer's criterion, keep the HPO rung as it is.
- **What the rung costs is smaller than the node list suggested.** Several "real-looking"
  losses were wrong labels that the rung stops: the papilloma nodes (solar lentigo), the
  glaucoma nodes (primary open angle glaucoma climbing to residual-stage and even
  angle-closure terms), toxic multinodular goitre (from uninodular). The genuine losses
  are about a dozen codes, each still a token in the model.
- **For the mapping paper:** common codes with no exact Mondo term (primary open angle
  glaucoma, IgA nephropathy, acute bronchitis, bundle branch blocks) are where the climb
  goes wrong; a missing or mis-targeted `same_as` there costs more than any rung choice.
  Worth a review list: high-use standard concepts that climb.

