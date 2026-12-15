"""The two general label rules (label sizing): the subtype-capture guard and the
disorder-only climb, on the synthetic world extended with

  * a general term with its own ICD code (moyamoya disease, I67.5) whose 'Maps to' target,
    the general SNOMED concept, is Mondo's `same_as` of a subtype (moyamoya disease 1);
  * SNOMED 'Disease' (4274025) above every disorder concept, and not above the
    hypomagnesemia code (a clinical finding).

Concept ids are invented."""
import pandas as pd

import synthetic as W
from aou_mondo import guards as G
from aou_mondo.build import Guards, build_mapping
from aou_mondo.ladder import COUNT_SPACES, SNOMED_DISEASE
from aou_mondo.ontology import mondo_from_frames

MOYA, MOYA1 = "MONDO:0016820", "MONDO:0009649"
C_MOYA, I_I675 = 7100, 9010
DISORDERS = (W.C_PPCM, W.C_PREE, W.C_VT, W.C_THR, W.C_GI, W.C_G1, W.C_G2, W.C_G3,
             W.C_SKIN, W.C_PYO, W.C_GEST, W.C_DVT, W.C_GI_OTHER, W.C_SKIN_TIE, C_MOYA)


def mondo():
    base = W.mondo()
    nodes = pd.concat([base.nodes_df, pd.DataFrame(
        [(MOYA, "biolink:Disease", "moyamoya disease", f"{W.ICD}I67.5", None),
         (MOYA1, "biolink:Disease", "moyamoya disease 1", f"{W.SNO}s69116000", "rare")],
        columns=["id", "category", "name", "same_as", "subsets"])], ignore_index=True)
    sc = "biolink:subclass_of"
    edges = pd.concat([base.edges_df, pd.DataFrame(
        [(MOYA, W.ROOT, sc), (MOYA1, MOYA, sc)],
        columns=["subject", "object", "predicate"])], ignore_index=True)
    return mondo_from_frames(nodes[["id", "category", "name", "same_as", "subsets"]],
                             edges[["subject", "object", "predicate"]], version="synthetic")


def vocab():
    from aou_mondo.vocab import FrameVocab
    concept, cr, ca = W.vocab_frames()
    concept = pd.concat([concept, pd.DataFrame(
        [(C_MOYA, "moyamoya disease", "SNOMED", "Condition", "s69116000", "S"),
         (I_I675, "icd I67.5", "ICD10CM", "Condition", "I67.5", None),
         (SNOMED_DISEASE, "Disease", "SNOMED", "Condition", "64572001", "S")],
        columns=concept.columns)], ignore_index=True)
    cr = pd.concat([cr, pd.DataFrame(
        [(C_MOYA, C_MOYA, "Maps to"), (I_I675, C_MOYA, "Maps to")], columns=cr.columns)],
        ignore_index=True)
    ca = pd.concat([ca, pd.DataFrame(
        [(SNOMED_DISEASE, c, 2) for c in DISORDERS] + [(C_MOYA, C_MOYA, 0)],
        columns=ca.columns)], ignore_index=True)
    return FrameVocab(concept, cr, ca, vocabulary_version="v-synthetic")


def test_subtype_capture_rows_pure():
    adj = {MOYA1: [MOYA], MOYA: []}
    rows = [(MOYA1, "SNOMED", 7100, 7100), (MOYA, "ICD10CM", 9010, 7100),
            ("MONDO:X", "SNOMED", 1, 1)]
    kept, dropped, captured = G.subtype_capture_rows(rows, adj)
    assert captured == {(MOYA1, 7100): MOYA}
    assert dropped == [(MOYA1, "SNOMED", 7100, 7100)] and len(kept) == 2
    # a subtype that also has its OWN non-SNOMED code to the concept keeps the link
    rows2 = rows + [(MOYA1, "ICD10CM", 9011, 7100)]
    assert G.subtype_capture_rows(rows2, adj)[2] == {}
    # an ICD code of an unrelated (non-ancestor) term is not evidence of capture
    assert G.subtype_capture_rows(rows, {MOYA1: [], MOYA: []})[2] == {}


def test_subtype_capture_guard_moves_the_general_concept_to_the_ancestor():
    off = build_mapping(mondo(), vocab(), rungs=COUNT_SPACES["era"],
                        guards=Guards(subtype_capture=False, most_specific=False))
    on = build_mapping(mondo(), vocab(), rungs=COUNT_SPACES["era"])
    assert off.ladder.standard_exact[C_MOYA] == {MOYA, MOYA1}
    assert on.ladder.standard_exact[C_MOYA] == {MOYA}
    assert on.report["n_subtype_capture_links"] == 1
    assert "subtype_capture" in on.identity.guards
    assert "subtype_capture" not in off.identity.guards
    log = on.guard_log[on.guard_log["guard"] == "subtype_capture"]
    assert set(log["mondo_id"]) == {MOYA1}
    # guards-v4: on by default
    assert Guards().subtype_capture is True
    # without subtype capture, guards-v5 still keeps one term per code: the subtype, the
    # more specific of the two (subtype capture runs first and moves it to the parent)
    v5 = build_mapping(mondo(), vocab(), rungs=COUNT_SPACES["era"],
                       guards=Guards(subtype_capture=False))
    assert v5.ladder.standard_exact[C_MOYA] == {MOYA1}
    log5 = v5.guard_log[v5.guard_log["guard"] == "most_specific"]
    assert set(log5["mondo_id"]) == {MOYA} and v5.report["n_most_specific_standard_codes"] == 1
    assert on.report["n_most_specific_standard_codes"] == 0


def test_nested_term_pairs_pure():
    adj = {"M:a": ["M:p"], "M:p": ["M:r"], "M:r": [], "M:b": ["M:r"]}
    pairs = [(1, "M:a"), (1, "M:p"), (1, "M:r"), (2, "M:a"), (2, "M:b"), (3, "M:p")]
    d = G.nested_term_pairs(pairs, adj)
    assert d == {(1, "M:p"): "M:a", (1, "M:r"): "M:a"}       # 2: unrelated, kept; 3: alone


def test_disorder_only_climb_keeps_findings_from_climbing():
    plain = build_mapping(mondo(), vocab(), rungs=COUNT_SPACES["era"])
    dis = build_mapping(mondo(), vocab(), rungs=COUNT_SPACES["era_disorders"])
    assert W.C_HYPOMG in plain.ladder.climbed          # a finding, climbs by default
    assert W.C_HYPOMG not in dis.ladder.climbed        # not under Disease: no label
    assert W.C_SKIN_TIE in dis.ladder.climbed          # a disorder still climbs
    assert dis.report["n_climb_findings_dropped"] >= 1
    assert "climb_disorders_only" in dis.identity.rungs
    assert dis.ladder.resolve(None, W.C_HYPOMG) is None
