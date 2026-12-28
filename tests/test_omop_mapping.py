"""The mondo2omop port (from charmpheno:claude/dismech-ribbon
charmpheno/tests/test_mondo_omop_mapping.py; synthetic frames)."""
import pandas as pd

from aou_mondo.omop_mapping import build_mondo_to_omop, source_xrefs


def _nodes():
    return pd.DataFrame(
        [
            ("MONDO:0700096", "biolink:Disease", "human disease", None, None),
            ("MONDO:0042489", "biolink:Disease", "disease susceptibility", None, None),
            ("MONDO:AAA", "biolink:Disease", "test disease A",
             "http://identifiers.org/snomedct/12345", "rare|orphanet_rare"),
            ("MONDO:OBS", "biolink:Disease", "obsolete test disease",
             "http://identifiers.org/snomedct/12345", None),
            ("MONDO:SUS", "biolink:Disease", "susceptibility child",
             "http://identifiers.org/snomedct/12345", None),
            ("MONDO:NOTDIS", "biolink:PhenotypicFeature", "not a disease",
             "http://identifiers.org/snomedct/12345", None),
        ],
        columns=["id", "category", "name", "same_as", "subsets"],
    )


def _edges():
    sc = "biolink:subclass_of"
    return pd.DataFrame(
        [("MONDO:AAA", "MONDO:0700096", sc), ("MONDO:0042489", "MONDO:0700096", sc),
         ("MONDO:SUS", "MONDO:0042489", sc), ("MONDO:OBS", "MONDO:0700096", sc)],
        columns=["subject", "object", "predicate"])


def _concept():
    return pd.DataFrame(
        [(111, "snomed source A", "SNOMED", "Condition", "12345", None),
         (999, "Standard Condition A", "SNOMED", "Condition", "99", "S")],
        columns=["concept_id", "concept_name", "vocabulary_id", "domain_id",
                 "concept_code", "standard_concept"])


def _concept_relationship():
    return pd.DataFrame([(111, 999, "Maps to"), (999, 111, "Mapped from")],
                        columns=["concept_id_1", "concept_id_2", "relationship_id"])


def _build(**kw):
    return build_mondo_to_omop(mondo_edges_df=_edges(), mondo_nodes_df=_nodes(),
                               concept_df=_concept(),
                               concept_relationship_df=_concept_relationship(), **kw)


def test_maps_disease_to_standard_condition_with_rare_flags():
    out = _build()
    assert list(out["mondo_id"]) == ["MONDO:AAA"]
    row = out.iloc[0]
    assert row["standard_concept_id"] == 999
    assert row["standard_domain_id"] == "Condition"
    assert row["rare"] == 1 and row["orphanet_rare"] == 1
    assert row["nord_rare"] == 0


def test_obsolete_susceptibility_and_nondisease_are_excluded():
    got = set(_build()["mondo_id"])
    assert not got & {"MONDO:OBS", "MONDO:SUS", "MONDO:NOTDIS"}


def test_restrict_mondo_ids_prefilters():
    assert len(_build(restrict_mondo_ids={"MONDO:ZZZ"})) == 0


def test_source_xrefs_parse_all_three_vocabularies():
    nodes = _nodes().copy()
    nodes.loc[2, "same_as"] = ("http://identifiers.org/snomedct/12345|"
                               "http://identifiers.org/mesh/D000001|"
                               "http://purl.bioontology.org/ontology/ICD10CM/A00.1|"
                               "http://example.org/other/1")
    x = source_xrefs(mondo_edges_df=_edges(), mondo_nodes_df=nodes)
    assert sorted(zip(x["vocabulary_id"], x["concept_code"])) == [
        ("ICD10CM", "A00.1"), ("MeSH", "D000001"), ("SNOMED", "12345")]


# --- guards-v6: Mondo labels that are diseases as well as susceptibilities ------------
# Mondo 2026-06-02 classes 'hereditary neoplastic syndrome' under hereditary disease AND
# under inherited disease susceptibility; the mondo2omop filter dropped its whole subtree
# (NF1, tuberous sclerosis, MEN1, Lynch, Li-Fraumeni). Two layouts of the susceptibility
# root: top-level (as in 2026-06-02) and under human disease (as in older releases).

from aou_mondo.graph import descendants_avoiding  # noqa: E402
from aou_mondo.omop_mapping import (DISEASE_SUSCEPTIBILITY, HUMAN_DISEASE,  # noqa: E402
                                    INJURY, disease_child_adjacency, disease_nodes)


def _layout_nodes():
    rows = [
        (HUMAN_DISEASE, "human disease"), (DISEASE_SUSCEPTIBILITY, "disease susceptibility"),
        (INJURY, "injury"), ("MONDO:HER", "hereditary disease"),
        ("MONDO:HNS", "hereditary neoplastic syndrome"), ("MONDO:NF1", "neurofibromatosis 1"),
        ("MONDO:LOCUS", "migraine, susceptibility to, 1"),
        ("MONDO:SCI", "spinal cord injury"), ("MONDO:AAA", "test disease A"),
    ]
    return pd.DataFrame([(i, "biolink:Disease", n, None, None) for i, n in rows],
                        columns=["id", "category", "name", "same_as", "subsets"])


def _layout_edges(susceptibility_under_human_disease: bool):
    e = [("MONDO:AAA", HUMAN_DISEASE), ("MONDO:HER", HUMAN_DISEASE),
         ("MONDO:HNS", "MONDO:HER"), ("MONDO:HNS", DISEASE_SUSCEPTIBILITY),
         ("MONDO:NF1", "MONDO:HNS"), ("MONDO:LOCUS", DISEASE_SUSCEPTIBILITY),
         ("MONDO:SCI", HUMAN_DISEASE), ("MONDO:SCI", INJURY)]
    if susceptibility_under_human_disease:
        e.append((DISEASE_SUSCEPTIBILITY, HUMAN_DISEASE))
    return pd.DataFrame([(s, o, "biolink:subclass_of") for s, o in e],
                        columns=["subject", "object", "predicate"])


def _kept(under_hd: bool, **kw) -> set:
    nodes = _layout_nodes()
    adj = disease_child_adjacency(_layout_edges(under_hd), nodes)
    return set(disease_nodes(nodes, adj, **kw)["id"])


def test_descendants_avoiding_does_not_enter_avoided_nodes():
    adj = {"r": ["a", "s"], "s": ["b", "c"], "a": ["c"]}
    assert descendants_avoiding(adj, "r", avoid={"s"}) == {"a", "c"}
    assert descendants_avoiding(adj, "r", avoid=set()) == {"a", "s", "b", "c"}


def test_label_that_is_disease_and_susceptibility_is_kept():
    for under_hd in (False, True):
        kept = _kept(under_hd)
        assert {"MONDO:HNS", "MONDO:NF1", "MONDO:AAA", "MONDO:HER"} <= kept, under_hd


def test_susceptibility_only_label_stays_out_in_both_layouts():
    for under_hd in (False, True):
        kept = _kept(under_hd)
        assert "MONDO:LOCUS" not in kept and DISEASE_SUSCEPTIBILITY not in kept, under_hd


def test_injury_is_still_dropped_even_with_another_disease_parent():
    for under_hd in (False, True):
        assert "MONDO:SCI" not in _kept(under_hd)


def test_mondo2omop_filter_still_available():
    for under_hd in (False, True):
        kept = _kept(under_hd, susceptibility_diseases=False)
        assert not kept & {"MONDO:HNS", "MONDO:NF1", "MONDO:LOCUS", "MONDO:SCI"}, under_hd
        assert {"MONDO:AAA", "MONDO:HER"} <= kept


def test_switch_reaches_source_xrefs_and_the_mapping():
    nodes = _layout_nodes()
    nodes.loc[nodes["id"] == "MONDO:NF1", "same_as"] = "http://identifiers.org/snomedct/12345"
    edges = _layout_edges(False)
    on = source_xrefs(mondo_edges_df=edges, mondo_nodes_df=nodes)
    off = source_xrefs(mondo_edges_df=edges, mondo_nodes_df=nodes, susceptibility_diseases=False)
    assert list(on["mondo_id"]) == ["MONDO:NF1"] and off.empty
    m_on = build_mondo_to_omop(mondo_edges_df=edges, mondo_nodes_df=nodes, concept_df=_concept(),
                               concept_relationship_df=_concept_relationship())
    m_off = build_mondo_to_omop(mondo_edges_df=edges, mondo_nodes_df=nodes,
                                concept_df=_concept(),
                                concept_relationship_df=_concept_relationship(),
                                susceptibility_diseases=False)
    assert list(m_on["mondo_id"]) == ["MONDO:NF1"] and m_off.empty
