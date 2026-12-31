"""The SNOMED neighbourhood of each flagged concept (aou_mondo.flag_neighbourhood): the
labelled concepts beneath it, the concepts on the paths between, and the Is a edges among
them. Vocabulary structure only: ids, no names, no counts."""
from types import SimpleNamespace

import pandas as pd

import synthetic as W
from aou_mondo.build import Guards, build_mapping
from aou_mondo.flag_neighbourhood import dashboard_file, flag_neighbourhoods
from aou_mondo.ontology import mondo_from_frames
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


def _mondo_ids(x) -> set:
    """Every Mondo id anywhere in the file (keys and values), outside the label table."""
    if isinstance(x, dict):
        return set().union(*(_mondo_ids(k) | _mondo_ids(v) for k, v in x.items()
                             if k != "mondo"), set())
    if isinstance(x, list):
        return set().union(*(_mondo_ids(v) for v in x), set())
    return {x} if isinstance(x, str) and x.startswith("MONDO:") else set()


def _file(nb, mondo):
    """`dashboard_file`, checking that the label table holds exactly the file's Mondo ids."""
    out = dashboard_file(nb, mondo)
    assert set(out["mondo"]) == _mondo_ids(out)
    return out


def _tularemia_file():
    b = build_mapping(W.mondo(), W.vocab(), guards=Guards(hierarchy_min_unrelated=3))
    nb = flag_neighbourhoods(b, W.vocab())
    nb = {"identity": {**b.identity.as_dict(), "key": b.identity.key()}, **nb}
    return _file(nb, W.mondo())


def test_dashboard_file_groups_the_labels_behind_the_flag():
    out = _tularemia_file()
    assert out["concepts"][str(W.C_GI)] == "s5000"
    lab = out["flags"][str(W.C_GI)]["labels"][W.TUL]
    assert (lab["level"], lab["n"], lab["agree"]) == ("flag", 3, [])
    assert lab["top"] == W.ROOT
    (g,) = lab["groups"]
    assert (g["lca"], g["up"]) == (W.ROOT, 1)
    assert g["lpath"] == [W.TUL] and g["toppath"] == []
    assert {u["id"] for u in g["u"]} == {W.G1, W.G2, W.G3}
    for u in g["u"]:
        assert u["path"] == [u["id"]]
    assert out["mondo"][W.ROOT] == "human disease" and out["mondo"][W.TUL] == "tularemia"
    assert out["mondo"][W.G1] == "gi disease one"


def _mondo(names, is_a):
    nodes = pd.DataFrame([(i, "biolink:Disease", n, None, None) for i, n in names.items()],
                         columns=["id", "category", "name", "same_as", "subsets"])
    edges = pd.DataFrame([(c, p, "biolink:subclass_of") for c, p in is_a],
                         columns=["subject", "object", "predicate"])
    return mondo_from_frames(nodes, edges)


def _nb(link, labelled):
    """One flagged concept, 1, with the given labelled concepts beneath it."""
    nodes = [1] + [int(c) for c in labelled]
    return {"concepts": {str(c): ["SNOMED", f"s{c}"] for c in nodes},
            "edges": [[c, 1] for c in nodes[1:]],
            "flags": [{"concept": 1, "links": [link], "nodes": nodes, "labelled": labelled}]}


def test_dashboard_file_lists_agreeing_labels_with_their_path():
    mondo = _mondo({"MONDO:R": "root", "MONDO:L": "l", "MONDO:A": "a"},
                   [("MONDO:L", "MONDO:R"), ("MONDO:A", "MONDO:L")])
    out = _file(_nb(["MONDO:L", "near", 0], {"2": ["MONDO:A", "MONDO:L"]}), mondo)
    lab = out["flags"]["1"]["labels"]["MONDO:L"]
    assert lab["agree"] == [{"id": "MONDO:A", "path": ["MONDO:A"]}]
    assert out["mondo"] == {"MONDO:L": "l", "MONDO:A": "a"}
    assert lab["groups"] == [] and lab["top"] is None


def test_dashboard_file_connects_the_shared_ancestors_to_their_common_top():
    # root > top > (x > (l, u1), u2); u1's shared ancestor with l is x, u2's is top
    ids = {f"MONDO:{n}": n for n in ("root", "top", "x", "l", "u1", "u2")}
    mondo = _mondo(ids, [(f"MONDO:{c}", f"MONDO:{p}") for c, p in (
        ("top", "root"), ("x", "top"), ("l", "x"), ("u1", "x"), ("u2", "top"))])
    out = _file(_nb(["MONDO:l", "flag", 2], {"2": ["MONDO:u1"], "3": ["MONDO:u2"]}), mondo)
    lab = out["flags"]["1"]["labels"]["MONDO:l"]
    assert lab["top"] == "MONDO:top"
    got = {g["lca"]: (g["up"], g["lpath"], g["toppath"]) for g in lab["groups"]}
    assert got == {
        "MONDO:x": (1, ["MONDO:l"], ["MONDO:x"]),
        "MONDO:top": (2, ["MONDO:x", "MONDO:l"], [])}


def test_dashboard_file_has_no_names_and_carries_the_identity():
    out = _tularemia_file()
    assert "concept 5000" not in repr(out)
    assert out["identity"]["key"]
