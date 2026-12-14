# Hierarchy-test drop review (guards-v3 seed)

**Date:** 2026-12-14
**Source:** experiment
[2026-12-14-guards-one-at-a-time](../../experiments/2026-12-14-guards-one-at-a-time/README.md),
the guards-on guard log (CDR v9 vocabulary v5.0 30-AUG-24, Mondo 2026-06-02, guards-v1).
**Status:** decided 2026-12-14 (maintainer): 18 dropped, 6 kept, as proposed. Implemented
as guards-v3 (ADR
[2026-12-14-hierarchy-test-flags-not-drops](../decisions/2026-12-14-hierarchy-test-flags-not-drops.md)).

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

Every row is the standard-exact step ("direct via OMOP Maps to"): Mondo term
-(Mondo `same_as`)-> ICD10CM code -(OMOP 'Maps to')-> SNOMED standard concept. Only that
last link is at issue; the ICD code's direct (source-exact) match to the term is unaffected.
ICD-10-CM names are from the NLM Clinical Tables service; names marked * are category or
non-billable codes that service does not list, given as their ICD-10-CM tabular titles.

My reading is by concept name, not expert review. **Drop** means the target is broader
than the disease; **Keep** means the target is the disease's own concept, which SNOMED
subdivides more finely than Mondo.

| # | Mondo term | ICD10CM code (name) | SNOMED standard target (OMOP concept id) | Reading | Proposed |
|---|---|---|---|---|---|
| 1 | MONDO:0000704 lymphocytic colitis | K52.832 (Lymphocytic colitis) | 4272488 Colitis | subtype -> broad class | Drop |
| 2 | MONDO:0000733 cornea plana | Q13.4 (Other congenital corneal malformations) | 4134614 Congenital structural abnormality of cornea | specific -> class | Drop |
| 3 | MONDO:0000819 anencephaly | Q00.0 (Anencephaly) | 377368 Anencephalus | equivalent | **Keep** |
| 4 | MONDO:0001258 vertebral artery occlusion | I65.0 (Occlusion and stenosis of vertebral artery*) | 255919 Finding of head and neck region | body-region context | Drop |
| 5 | MONDO:0001258 vertebral artery occlusion | I65.0 (Occlusion and stenosis of vertebral artery*) | 43022059 Disease of non-coronary systemic artery | broad class | Drop |
| 6 | MONDO:0001916 gastrointestinal tularemia | A21.3 (Gastrointestinal tularemia) | 4000610 Disorder of gastrointestinal tract | organ-system class | Drop |
| 7 | MONDO:0001924 dystrophies primarily involving the RPE | H35.54 (Dystrophies primarily involving the retinal pigment epithelium) | 380395 Retinal dystrophy | subset -> parent | Drop |
| 8 | MONDO:0002175 degeneration of macula and posterior pole | H35.3 (Degeneration of macula and posterior pole*) | 42537727 Degeneration of posterior pole of eye | equivalent (ICD category) | **Keep** |
| 9 | MONDO:0002940 anal margin basal cell carcinoma | C44.510 (Basal cell carcinoma of anal skin) | 4112752 Basal cell carcinoma of skin | site-specific -> general | Drop |
| 10 | MONDO:0002967 dermatophytosis of scalp or beard | B35.0 (Tinea barbae and tinea capitis) | 4042836 Disorder of head | body-region context | Drop |
| 11 | MONDO:0003634 proteinuria | R80 (Proteinuria*) | 75650 Proteinuria | equivalent | **Keep** |
| 12 | MONDO:0005076 periodontitis | K05.4 (Periodontosis) | 134398 Periodontal disease | broader class (and K05.4 is "periodontosis": a loose xref) | Drop |
| 13 | MONDO:0005079 polyp | N84 (Polyp of female genital tract*) | 4115107 Mass of female genital structure | the xref itself is loose (generic polyp -> female genital polyp) | Drop |
| 14 | MONDO:0008558 autoimmune thrombocytopenic purpura | D69.3 (Immune thrombocytopenic purpura) | 4103532 Immune thrombocytopenia | equivalent | **Keep** |
| 15 | MONDO:0015454 multiple carboxylase deficiency | D81.81 (Biotin-dependent carboxylase deficiency*) | 442575 Enzymopathy | broad class | Drop |
| 16 | MONDO:0016064 cleft palate | Q35 (Cleft palate*) | 135923 Cleft palate | equivalent | **Keep** |
| 17 | MONDO:0017572 tick-borne encephalitis | A84 (Tick-borne viral encephalitis*) | 372547 Viral encephalitis | broad class | Drop |
| 18 | MONDO:0018381 osteochondrosis | M42 (Spinal osteochondrosis*) | 44782549 Disorder of vertebral column | broad class | Drop |
| 19 | MONDO:0018871 acute myelomonocytic leukemia M4 | C92.5 (Acute myelomonocytic leukemia*) | 140352 Acute myeloid leukemia, disease | subtype -> parent | Drop |
| 20 | MONDO:0019817 congenital mitral valve insufficiency and/or stenosis | Q23 (Congenital malformations of aortic and mitral valves*) | 4322316 Congenital anomaly of heart valve | broader (all valves) | Drop |
| 21 | MONDO:0021002 syndactyly | Q70 (Syndactyly*) | 4162283 Syndactyly | equivalent | **Keep** |
| 22 | MONDO:0024467 apocrine sweat gland disorder | L75 (Disorders of apocrine sweat glands*) | 441655 Disorder of sweat gland | broader (eccrine too) | Drop |
| 23 | MONDO:0024665 indeterminate sex and/or pseudohermaphroditism | Q56 (Indeterminate sex and pseudohermaphroditism*) | 76797 Congenital malformation of genital organs | broad class | Drop |
| 24 | MONDO:7770003 cystic fibrosis-related diabetes | E13 (Other specified diabetes mellitus*) | 201820 Diabetes mellitus | broad class (and E13 "other specified diabetes" is a loose xref) | Drop |

**Proposed:** 18 Drop (into `EXCLUDED_MAPS_TO`), 6 Keep (become ordinary links, still
flagged with their scores on the dashboard).

**Two loose Mondo xrefs to report upstream**, whatever is decided here: #12
(periodontitis = K05.4 periodontosis) and #24 (CF-related diabetes = E13).

## Decisions

**2026-12-14, maintainer:** the proposal is accepted as it stands: the 18 rows marked Drop
and the 6 marked Keep. The maintainer reviewed the table with ICD-10-CM names, source
vocabulary and mapping path, and approved it ("Go ahead"). The review was by concept
name, not by an expert curator.

Where each decision lives:

- **The 18 Drop rows** are `aou_mondo.guards.EXCLUDED_MAPS_TO`, one commented entry each
  (Mondo term, ICD-10-CM name, standard target, reason). The build removes only the
  standard-exact link, so each ICD code still matches its own Mondo term directly
  (source-exact). Each dropped row is logged as guard `excluded_maps_to`.
- **The 6 Keep rows** are `aou_mondo.guards.REVIEWED_KEEP_MAPS_TO`. They are ordinary
  links again and change no mapping; the flag stays visible with review state `kept`.
- **The 25 no-op drops** (SNOMED twin) need no decision. Their links stay, reached
  through the term's own SNOMED xref, and are listed in `flags.tsv` with
  `snomed_twin = True`.
- **The hierarchy test** now only flags (guards-v3). Any link it flags from here on that is
  in neither list shows as `pending` until someone reviews it.

Upstream follow-up (open): report the three loose Mondo xrefs (periodontitis K05.4,
polyp N84, cystic fibrosis-related diabetes E13) to Mondo.

Check on the workbench: experiment
[2026-12-14-guards-v3-check](../../experiments/2026-12-14-guards-v3-check/README.md).
