# Hierarchy-test drop review (guards-v3 seed)

**Date:** 2026-12-14
**Source:** experiment
[2026-12-14-guards-one-at-a-time](../../experiments/2026-12-14-guards-one-at-a-time/README.md),
the guards-on guard log (CDR v9 vocabulary v5.0 30-AUG-24, Mondo 2026-06-02, guards-v1).
**Status:** awaiting maintainer decisions.

## Why

The hierarchy test is moving from dropping links to flagging them for review (plan agreed
2026-12-14; insight
[2026-12-14-hierarchy-test-measures-granularity-disagreement](../insights/2026-12-14-hierarchy-test-measures-granularity-disagreement.md)).
Before that switch, the links it drops today are reviewed. Otherwise the clear bad
captures (tularemia -> GI tract) would come back unreviewed, in this mapping and in
CHARMPheno's model labels.

The test dropped 49 ICD -> standard links. 25 were no-ops: the same term reaches the same
concept through its own SNOMED xref, so nothing changed. The 24 below changed the mapping.

## A new kind of curated entry

These are not wrong Mondo xrefs. In each case the ICD code is the term's own correct xref;
the fault is OMOP's 'Maps to' from that code, which lands on a broader concept.
`EXCLUDED_MONDO_XREFS` removes an xref from both exact steps, which would also lose the
correct source-exact match (ADR
[2026-12-14-the-ladder-is-a-vocabulary-only-table](../decisions/2026-12-14-the-ladder-is-a-vocabulary-only-table.md)
keeps those on purpose). So confirmed entries go in a second list,
**`EXCLUDED_MAPS_TO`**, keyed (mondo_id, source vocabulary, source code, standard
concept_id). It removes only the standard-exact link.

## The 24 links

My reading is by concept name, not expert review. **Drop** means the target is broader
than the disease; **Keep** means the target is the disease's own concept, which SNOMED
subdivides more finely than Mondo.

| # | Mondo term | ICD code | Standard target | Reading | Proposed |
|---|---|---|---|---|---|
| 1 | MONDO:0000704 lymphocytic colitis | K52.832 | 4272488 Colitis | subtype -> broad class | Drop |
| 2 | MONDO:0000733 cornea plana | Q13.4 | 4134614 Congenital structural abnormality of cornea | specific -> class | Drop |
| 3 | MONDO:0000819 anencephaly | Q00.0 | 377368 Anencephalus | equivalent | **Keep** |
| 4 | MONDO:0001258 vertebral artery occlusion | I65.0 | 255919 Finding of head and neck region | body-region context | Drop |
| 5 | MONDO:0001258 vertebral artery occlusion | I65.0 | 43022059 Disease of non-coronary systemic artery | broad class | Drop |
| 6 | MONDO:0001916 gastrointestinal tularemia | A21.3 | 4000610 Disorder of gastrointestinal tract | organ-system class | Drop |
| 7 | MONDO:0001924 dystrophies primarily involving the RPE | H35.54 | 380395 Retinal dystrophy | subset -> parent | Drop |
| 8 | MONDO:0002175 degeneration of macula and posterior pole | H35.3 | 42537727 Degeneration of posterior pole of eye | equivalent (ICD category) | **Keep** |
| 9 | MONDO:0002940 anal margin basal cell carcinoma | C44.510 | 4112752 Basal cell carcinoma of skin | site-specific -> general | Drop |
| 10 | MONDO:0002967 dermatophytosis of scalp or beard | B35.0 | 4042836 Disorder of head | body-region context | Drop |
| 11 | MONDO:0003634 proteinuria | R80 | 75650 Proteinuria | equivalent | **Keep** |
| 12 | MONDO:0005076 periodontitis | K05.4 | 134398 Periodontal disease | broader class (and K05.4 is "periodontosis": a loose xref) | Drop |
| 13 | MONDO:0005079 polyp | N84 | 4115107 Mass of female genital structure | the xref itself is loose (generic polyp -> female genital polyp) | Drop |
| 14 | MONDO:0008558 autoimmune thrombocytopenic purpura | D69.3 | 4103532 Immune thrombocytopenia | equivalent | **Keep** |
| 15 | MONDO:0015454 multiple carboxylase deficiency | D81.81 | 442575 Enzymopathy | broad class | Drop |
| 16 | MONDO:0016064 cleft palate | Q35 | 135923 Cleft palate | equivalent | **Keep** |
| 17 | MONDO:0017572 tick-borne encephalitis | A84 | 372547 Viral encephalitis | broad class | Drop |
| 18 | MONDO:0018381 osteochondrosis | M42 | 44782549 Disorder of vertebral column | broad class | Drop |
| 19 | MONDO:0018871 acute myelomonocytic leukemia M4 | C92.5 | 140352 Acute myeloid leukemia, disease | subtype -> parent | Drop |
| 20 | MONDO:0019817 congenital mitral valve insufficiency and/or stenosis | Q23 | 4322316 Congenital anomaly of heart valve | broader (all valves) | Drop |
| 21 | MONDO:0021002 syndactyly | Q70 | 4162283 Syndactyly | equivalent | **Keep** |
| 22 | MONDO:0024467 apocrine sweat gland disorder | L75 | 441655 Disorder of sweat gland | broader (eccrine too) | Drop |
| 23 | MONDO:0024665 indeterminate sex and/or pseudohermaphroditism | Q56 | 76797 Congenital malformation of genital organs | broad class | Drop |
| 24 | MONDO:7770003 cystic fibrosis-related diabetes | E13 | 201820 Diabetes mellitus | broad class (and E13 "other specified diabetes" is a loose xref) | Drop |

**Proposed:** 18 Drop (into `EXCLUDED_MAPS_TO`), 6 Keep (become ordinary links, still
flagged with their scores on the dashboard).

**Two loose Mondo xrefs to report upstream**, whatever is decided here: #12
(periodontitis = K05.4 periodontosis) and #24 (CF-related diabetes = E13).

## Decisions

(maintainer: confirm or override each row; then this becomes guards-v3)
