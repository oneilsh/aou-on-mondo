"""The SNOMED neighbourhood of each flagged concept (aou_mondo.flag_neighbourhood): the
labelled concepts beneath it, the concepts on the paths between, and the Is a edges among
them. Vocabulary structure only: ids, no names, no counts."""
from types import SimpleNamespace

import pandas as pd

import synthetic as W
from aou_mondo.build import Guards, build_mapping
from aou_mondo.flag_neighbourhood import flag_neighbourhoods
from aou_mondo.vocab import FrameVocab


def test_frame_vocab_ancestors_of_and_isa_edges():
    v = W.vocab()
    anc = v.ancestors_of([W.C_G1, W.C_PYO])
    assert set(zip(anc["ancestor_concept_id"], anc["descendant_concept_id"])) == {
        (W.C_GI, W.C_G1), (W.C_SKIN, W.C_PYO)}
    e = v.isa_edges([W.C_GI, W.C_G1, W.C_G2, W.C_SKIN])
    assert set(zip(e["concept_id_1"], e["concept_id_2"])) == {(W.C_G1, W.C_GI), (W.C_G2, W.C_GI)}


def test_the_tularemia_flag_carries_the_gi_diseases_beneath_its_concept():
    b = build_mapping(W.mondo(), W.vocab(), guards=Guards(hierarchy_min_unrelated=3))
    nb = flag_neighbourhoods(b, W.vocab())
    f = next(x for x in nb["flags"] if x["concept"] == W.C_GI)
    assert set(f["nodes"]) == {W.C_GI, W.C_G1, W.C_G2, W.C_G3}
    assert f["labelled"] == {str(W.C_G1): [W.G1], str(W.C_G2): [W.G2], str(W.C_G3): [W.G3]}
    assert [W.TUL, "flag", 3] in f["links"]
    assert {(W.C_G1, W.C_GI), (W.C_G2, W.C_GI), (W.C_G3, W.C_GI)} <= {tuple(e) for e in nb["edges"]}
    assert nb["concepts"][str(W.C_GI)] == ["SNOMED", "s5000"]
    # structure only: no names anywhere
    assert "concept 5000" not in repr(nb)


def _nested():
    """t > mid > c1 (labelled), t > c2 (labelled), and t > other (not on any path)."""
    T, MID, C1, C2, OTHER, UP = 1, 2, 3, 4, 5, 6
    concept = pd.DataFrame(
        [(c, f"name {c}", "SNOMED", "Condition", f"s{c}", "S") for c in (T, MID, C1, C2, OTHER, UP)],
        columns=["concept_id", "concept_name", "vocabulary_id", "domain_id", "concept_code",
                 "standard_concept"])
    isa = [(MID, T), (C1, MID), (C2, T), (OTHER, T), (T, UP)]
    cr = pd.DataFrame([(a, b, "Is a") for a, b in isa],
                      columns=["concept_id_1", "concept_id_2", "relationship_id"])
    ca = pd.DataFrame([(T, MID, 1), (T, C1, 2), (MID, C1, 1), (T, C2, 1), (T, OTHER, 1),
                       (UP, T, 1), (UP, MID, 2), (UP, C1, 3), (UP, C2, 2), (UP, OTHER, 2)],
                      columns=["ancestor_concept_id", "descendant_concept_id",
                               "min_levels_of_separation"])
    v = FrameVocab(concept, cr, ca)
    mapping = pd.DataFrame({"mondo_id": ["MONDO:L", "MONDO:A", "MONDO:B", "MONDO:U"],
                            "standard_concept_id": [T, C1, C2, UP]})
    flags = pd.DataFrame({"mondo_id": ["MONDO:L"], "standard_concept_id": [T],
                          "level": ["flag"], "n_unrelated": [2]})
    return SimpleNamespace(mapping=mapping, flags=flags), v, (T, MID, C1, C2, OTHER, UP)


def test_the_concepts_between_are_kept_and_nothing_outside_the_paths():
    b, v, (T, MID, C1, C2, OTHER, UP) = _nested()
    nb = flag_neighbourhoods(b, v)
    f = nb["flags"][0]
    assert set(f["nodes"]) == {T, MID, C1, C2}           # not OTHER (no label), not UP (above)
    assert f["labelled"] == {str(C1): ["MONDO:A"], str(C2): ["MONDO:B"]}
    assert {tuple(e) for e in nb["edges"]} == {(MID, T), (C1, MID), (C2, T)}
    assert set(nb["concepts"]) == {str(x) for x in (T, MID, C1, C2)}
