"""A tiny synthetic Mondo + OMOP vocabulary that exercises every rung and guard.

No real patient data, and no real vocabulary content beyond a few public codes used as
labels. Concept ids are invented. The world:

  * peripartum cardiomyopathy (PPCM) and preeclampsia (PREE) each `same_as` an ICD code
    that Maps to the disorder AND to 'Finding related to pregnancy' (PREG, 444094), which
    SNOMED places above both disorders: the O90.3 case (multi-map guard).
  * thrombophilia due to thrombin defect `same_as` SNOMED 'Venous thrombosis' (VT): the
    curated exclusion.
  * tularemia `same_as` an ICD code that Maps to 'Disorder of GI tract' (GI), which
    subsumes the exact concepts of three unrelated GI diseases (hierarchy test, run at
    min_unrelated=3).
  * skin disorder > pyoderma, with a code tied at SNOMED distance 1 to both (tie
    reduction), and a hypomagnesemia code under skin disorder that HPO claims.
"""
import pandas as pd

from aou_mondo.ontology import mondo_from_frames

SNO = "http://identifiers.org/snomedct/"
ICD = "http://purl.bioontology.org/ontology/ICD10CM/"

ROOT = "MONDO:0700096"
PPCM, PREE, THR, TUL = "MONDO:0000010", "MONDO:0000011", "MONDO:0008559", "MONDO:0000020"
G1, G2, G3 = "MONDO:0000021", "MONDO:0000022", "MONDO:0000023"
SKIN, PYO = "MONDO:0000030", "MONDO:0000031"

# standard SNOMED Condition concepts: (concept_id, code, name)
C_PPCM, C_PREE, C_PREG, C_VT, C_THR = 1001, 1002, 444094, 7000, 3001
C_GI, C_G1, C_G2, C_G3 = 5000, 5001, 5002, 5003
C_SKIN, C_PYO = 6000, 6001
C_GEST, C_DVT, C_GI_OTHER, C_SKIN_TIE, C_HYPOMG = 8000, 8100, 8400, 8200, 8300
# ICD10CM source concepts
I_O903, I_O149, I_D6859, I_A213 = 9001, 9002, 9003, 9004


def mondo():
    rows = [
        (ROOT, "human disease", None, None),
        (PPCM, "peripartum cardiomyopathy", f"{ICD}O90.3|{SNO}s1001", "rare|orphanet_rare"),
        (PREE, "preeclampsia", f"{ICD}O14.9|{SNO}s1002", None),
        (THR, "thrombophilia due to thrombin defect", f"{SNO}111293003|{ICD}D68.59", "rare"),
        (TUL, "tularemia", f"{ICD}A21.3", None),
        (G1, "gi disease one", f"{SNO}s5001", None),
        (G2, "gi disease two", f"{SNO}s5002", None),
        (G3, "gi disease three", f"{SNO}s5003", None),
        (SKIN, "skin disorder", f"{SNO}s6000", None),
        (PYO, "pyoderma", f"{SNO}s6001", None),
    ]
    nodes = pd.DataFrame([(i, "biolink:Disease", n, s, sub) for i, n, s, sub in rows],
                         columns=["id", "category", "name", "same_as", "subsets"])
    sc = "biolink:subclass_of"
    edges = pd.DataFrame(
        [(t, ROOT, sc) for t in (PPCM, PREE, THR, TUL, G1, G2, G3, SKIN)]
        + [(PYO, SKIN, sc)], columns=["subject", "object", "predicate"])
    return mondo_from_frames(nodes, edges, version="synthetic")


def vocab_frames():
    std = [(C_PPCM, "s1001"), (C_PREE, "s1002"), (C_PREG, "s444094"),
           (C_VT, "111293003"), (C_THR, "s3001"), (C_GI, "s5000"), (C_G1, "s5001"),
           (C_G2, "s5002"), (C_G3, "s5003"), (C_SKIN, "s6000"), (C_PYO, "s6001"),
           (C_GEST, "s8000"), (C_DVT, "s8100"), (C_GI_OTHER, "s8400"),
           (C_SKIN_TIE, "s8200"), (C_HYPOMG, "190855004")]
    icd = [(I_O903, "O90.3"), (I_O149, "O14.9"), (I_D6859, "D68.59"), (I_A213, "A21.3")]
    concept = pd.DataFrame(
        [(c, f"concept {c}", "SNOMED", "Condition", code, "S") for c, code in std]
        + [(c, f"icd {code}", "ICD10CM", "Condition", code, None) for c, code in icd],
        columns=["concept_id", "concept_name", "vocabulary_id", "domain_id",
                 "concept_code", "standard_concept"])
    maps = [(c, c) for c, _ in std] + [
        (I_O903, C_PPCM), (I_O903, C_PREG), (I_O149, C_PREE), (I_O149, C_PREG),
        (I_D6859, C_THR), (I_A213, C_GI)]
    # SNOMED 'Is a' (child, parent), for the climb chains: the one-level pairs below
    isa = [(C_PPCM, C_PREG), (C_PREE, C_PREG), (C_GEST, C_PREG), (C_DVT, C_VT),
           (C_G1, C_GI), (C_G2, C_GI), (C_G3, C_GI), (C_GI_OTHER, C_GI), (C_PYO, C_SKIN),
           (C_SKIN_TIE, C_SKIN), (C_SKIN_TIE, C_PYO), (C_HYPOMG, C_SKIN)]
    cr = pd.DataFrame([(a, b, "Maps to") for a, b in maps]
                      + [(a, b, "Is a") for a, b in isa],
                      columns=["concept_id_1", "concept_id_2", "relationship_id"])
    anc = [(C_PREG, C_PPCM, 1), (C_PREG, C_PREE, 1), (C_PREG, C_GEST, 1),
           (C_VT, C_DVT, 1),
           (C_GI, C_G1, 1), (C_GI, C_G2, 1), (C_GI, C_G3, 1), (C_GI, C_GI_OTHER, 1),
           (C_SKIN, C_PYO, 1), (C_SKIN, C_SKIN_TIE, 1), (C_PYO, C_SKIN_TIE, 1),
           (C_SKIN, C_HYPOMG, 1)] + [(c, c, 0) for c, _ in std]
    ca = pd.DataFrame(anc, columns=["ancestor_concept_id", "descendant_concept_id",
                                    "min_levels_of_separation"])
    return concept, cr, ca


def vocab(**kw):
    from aou_mondo.vocab import FrameVocab
    return FrameVocab(*vocab_frames(), vocabulary_version="v-synthetic", **kw)


HPO_OBO = """format-version: 1.2
data-version: hp/releases/2026-06-23

[Term]
id: HP:0002917
name: Hypomagnesemia
xref: SNOMEDCT_US:190855004
xref: UMLS:C0151723

[Term]
id: HP:0000118
name: Phenotypic abnormality
"""

# The Monarch mapping commons' `hp-snomed-xref.sssom.tsv` format (its real header lines),
# with the one match HPO_OBO carries.
HPO_COMMONS_SSSOM = (
    "# curie_map:\n"
    "#   HP: http://purl.obolibrary.org/obo/HP_\n"
    "#   SCTID: http://purl.obolibrary.org/obo/SCTID_\n"
    "#   oboInOwl: http://www.geneontology.org/formats/oboInOwl#\n"
    "#   semapv: https://w3id.org/semapv/vocab/\n"
    "# mapping_set_id: http://w3id.org/sssom/commons/monarch/mappings/hp-snomed-xref.sssom.tsv\n"
    "# license: https://hpo.jax.org/app/license\n"
    "# publication_date: 2026-12-22\n"
    "subject_id\tsubject_label\tpredicate_id\tobject_id\tmapping_justification\tcomment\n"
    "HP:0002917\tHypomagnesemia\toboInOwl:hasDbXref\tSCTID:190855004\t"
    "semapv:UnspecifiedMatching\t\n")
