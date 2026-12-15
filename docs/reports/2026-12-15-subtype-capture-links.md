# 2026-12-15 — The subtype-capture guard's links (guards-v4)

**Rule** (`guards.subtype_capture_rows`, on by default since guards-v4). A standard-exact
link (t, s) is dropped when both hold:
- every row of t reaching s is t's SNOMED `same_as`;
- a strict Mondo ancestor of t has its own ICD or MeSH code that OMOP maps to the same s.

s is then the general concept, and the ancestor keeps it through its own row.

**Found by:** experiment `2026-12-15-1936-label-sizing`. Source-exact labelling removed
11 subtype nodes that the standard path had been filling with general codes; moyamoya
disease's ICD I67.5 labelled every patient with the genetic subtype "moyamoya disease 1".

**Sized by:** experiment `2026-12-15-2021-label-rules`, CDR v9 vocabulary (v5.0
30-AUG-24), Mondo 2026-06-02. 27 links. The rule needs the vocabulary only, so labels
built from `condition_era`, which has no source concept, get it too.

## The 27 links (subtype -> the ancestor that keeps the concept; OMOP standard concept)

| subtype (loses the link) | ancestor (keeps it) | concept |
|---|---|--:|
| residual stage of open angle glaucoma | open-angle glaucoma | 441284 |
| secondary hypertension | hypertensive disorder | 319826 |
| chronic pulmonary heart disease | cor pulmonale | 4195892 |
| monoclonal paraproteinemia disease | monoclonal gammopathy | 4002359 |
| Treacher-Collins syndrome | mandibulofacial dysostosis | 4304838 |
| acute myocarditis | myocarditis | 312653 |
| malignant pleural mesothelioma | pleural mesothelioma | 4111917 |
| human African trypanosomiasis | trypanosomiasis | 438344 |
| viral encephalitis | encephalitis | 372547 |
| malignant mesothelioma | mesothelioma | 4033891 |
| juvenile dermatitis herpetiformis | dermatitis herpetiformis | 140487 |
| primary familial polycythemia due to EPO receptor mutation | familial polycythemia | 433741 |
| hypercholesterolemia, familial, 1 | familial hypercholesterolemia | 4134862 |
| southeast Asian ovalocytosis | hereditary elliptocytosis | 22288 |
| spondyloepiphyseal dysplasia congenita | spondyloepiphyseal dysplasia | 4150456 |
| anencephaly 1 | anencephaly | 377368 |
| citrullinemia type I | citrullinemia | 4162980 |
| moyamoya disease 1 | Moyamoya disease | 378774 |
| periodontitis, chronic, adult | chronic periodontitis | 138790 |
| autoimmune lymphoproliferative syndrome type 1 | autoimmune lymphoproliferative syndrome | 45765493 |
| complex regional pain syndrome type 1 | complex regional pain syndrome | 4134577 |
| metabolic syndrome X | abdominal obesity-metabolic syndrome | 436940 |
| avascular necrosis | osteonecrosis | 4287786 |
| inherited epidermolysis bullosa | epidermolysis bullosa | 4246290 |
| maculopapular cutaneous mastocytosis | cutaneous mastocytosis | 4246283 |
| monosomy X | Turner syndrome | 46271763 |
| adult acute respiratory distress syndrome | acute respiratory distress syndrome | 4195694 |

## Reading

- **Most are the intended pattern.** Mondo hangs a general SNOMED concept on a specific
  (often genetic) subtype, while the general term owns the general ICD code. Examples:
  moyamoya 1, EPO-receptor polycythemia, familial hypercholesterolemia 1, citrullinemia
  type I, ALPS type 1, anencephaly 1, juvenile dermatitis herpetiformis, SED congenita.
- **A minority run the other way.** Mondo hangs a specific ICD code on the general term
  (ICD I40 is acute myocarditis, but it is `same_as` of "myocarditis"; likewise secondary
  hypertension, viral encephalitis, adult ARDS). The guard then moves the specific
  term's own concept up to the general term.
- The guard cannot tell the two directions apart, but its error only loses
  specificity: the label moves to the parent, which the Mondo closure counts anyway. It
  never adds a wrong, more specific disease, which is the safe direction for a
  rare-disease label space.
- Where the specific direction is wanted back, the remedy is curated data (a future
  keep-list, a guard-version bump), not a change to the rule.
- **For Mondo upstream:** the loose xrefs behind both directions are curation issues
  worth reporting. A general SNOMED concept as `same_as` of a subtype, or a specific ICD
  code as `same_as` of a general term.
