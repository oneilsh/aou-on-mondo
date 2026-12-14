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
