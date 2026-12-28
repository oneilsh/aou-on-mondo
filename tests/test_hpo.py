"""HPO parsing (from charmpheno:main analysis/cloud/tests/test_mondo_usage.py) and SSSOM."""
import pandas as pd
import pytest

from aou_mondo import hpo as h

XREF_OBO = """format-version: 1.2

[Term]
id: HP:0002917
name: Hypomagnesemia
def: "A decreased magnesium level." []
xref: SNOMEDCT_US:190855004
xref: UMLS:C0151723 {source="MONDO"}
xref: ICD-10:E83.42 ! Disorders of magnesium metabolism

[Term]
id: HP:0000001
name: All
xref: UMLS:C0444868

[Typedef]
id: part_of
xref: SNOMEDCT_US:9999999
"""


def test_parse_hpo_dag():
    obo = """format-version: 1.2

[Term]
id: HP:0000118
name: Phenotypic abnormality

[Term]
id: HP:0002917
name: Hypomagnesemia
is_a: HP:0004363 ! Abnormal circulating metabolite concentration
is_a: HP:0012418 ! Hypomagnesemia parent two

[Term]
id: HP:9999999
name: obsolete thing
is_a: HP:0000118 ! Phenotypic abnormality
is_obsolete: true

[Typedef]
id: part_of
"""
    labels, parents = h.parse_hpo_dag(obo)
    assert labels["HP:0002917"] == "Hypomagnesemia"
    assert sorted(parents["HP:0002917"]) == ["HP:0004363", "HP:0012418"]
    assert parents.get("HP:0000118", []) == []
    assert "HP:9999999" not in labels and "HP:9999999" not in parents


def test_normalize_xref_vocab():
    assert h.normalize_xref_vocab("SNOMEDCT_US") == "SNOMED"
    assert h.normalize_xref_vocab("snomedct_us") == "SNOMED"
    assert h.normalize_xref_vocab("ICD-10") == "ICD10CM"
    assert h.normalize_xref_vocab("ICD9CM") == "ICD9CM"
    assert h.normalize_xref_vocab("UMLS") == "UMLS"
    assert h.normalize_xref_vocab("ORPHA") is None


def test_parse_hpo_xrefs():
    rows = h.parse_hpo_xrefs(XREF_OBO)
    assert ("HP:0002917", "Hypomagnesemia", "SNOMED", "190855004") in rows
    assert ("HP:0002917", "Hypomagnesemia", "ICD10CM", "E83.42") in rows
    assert ("HP:0002917", "Hypomagnesemia", "UMLS", "C0151723") in rows
    assert not any(r[3] == "9999999" for r in rows)          # Typedef xref ignored
    assert ("HP:0000001", "All", "UMLS", "C0444868") in rows


def test_hpo_data_version():
    obo = "format-version: 1.2\ndata-version: hp/releases/2026-06-23\n\n[Term]\nid: HP:1\n"
    assert h.hpo_data_version(obo) == "hp/releases/2026-06-23"
    assert h.hpo_data_version("format-version: 1.2\n") is None


def test_xrefs_to_sssom_and_back():
    obo = "data-version: hp/releases/2026-06-23\n" + XREF_OBO
    s = h.xrefs_to_sssom(obo)
    assert list(s.columns) == h.SSSOM_COLUMNS
    assert list(s["object_id"]) == ["SNOMEDCT:190855004"]
    assert h.sssom_version(s) == "hp/releases/2026-06-23"
    assert h.hpo_by_code(s) == {"190855004": {"HP:0002917"}}


def test_xrefs_to_sssom_refuses_a_release_without_snomed_xrefs():
    with pytest.raises(ValueError, match="0 SNOMED xrefs"):
        h.xrefs_to_sssom("[Term]\nid: HP:1\nname: x\nxref: UMLS:C1\n")


def test_hpo_by_code_reads_either_direction_filters_predicates_and_first_only():
    s = pd.DataFrame({
        "subject_id": ["HP:1", "SNOMEDCT:42", "HP:3", "HP:4"],
        "predicate_id": ["skos:exactMatch", "skos:exactMatch", "skos:broadMatch",
                         "skos:exactMatch"],
        "object_id": ["SNOMEDCT:42", "HP:2", "SNOMEDCT:42", "ICD10CM:A00"]})
    assert h.hpo_by_code(s) == {"42": {"HP:1", "HP:2"}}
    assert h.hpo_by_code(s, first_only=True) == {"42": {"HP:1"}}
    assert h.hpo_by_code(s, predicates=None)["42"] == {"HP:1", "HP:2", "HP:3"}
    assert h.hpo_by_code(s, vocabulary="ICD10CM") == {"A00": {"HP:4"}}


# --------------------------------------------------------------------------- #
# The mapping commons file (issue #2)                                          #
# --------------------------------------------------------------------------- #
import synthetic as W  # noqa: E402

COMMONS_VERSION = "monarch-mapping-commons@0707f87 (2026-12-22)"


def test_parse_commons_sssom_reads_the_pinned_format():
    df = h.parse_commons_sssom(W.HPO_COMMONS_SSSOM)
    assert set(df["mapping_set_version"]) == {COMMONS_VERSION}
    assert h.hpo_by_code(df) == {"190855004": {"HP:0002917"}}
    assert h.sssom_version(df) == COMMONS_VERSION


def test_parse_commons_sssom_refuses_a_file_without_snomed_rows():
    text = W.HPO_COMMONS_SSSOM.replace("SCTID:190855004", "UMLS:C0151723")
    with pytest.raises(ValueError, match="SNOMED"):
        h.parse_commons_sssom(text)


def test_load_hpo_snomed_sssom_refuses_a_cached_file_with_the_wrong_checksum(tmp_path):
    (tmp_path / "0707f87_hp-snomed-xref.sssom.tsv").write_text(W.HPO_COMMONS_SSSOM)
    with pytest.raises(ValueError, match="sha256") as e:
        h.load_hpo_snomed_sssom(tmp_path)
    assert "0707f87_hp-snomed-xref.sssom.tsv" in str(e.value)
    assert h.COMMONS_PIN["sha256"] in str(e.value)


def test_hpo_snomed_sssom_switches_source(monkeypatch):
    monkeypatch.setattr(h, "load_hpo_obo", lambda *a, **k: W.HPO_OBO)
    monkeypatch.setattr(h, "load_hpo_snomed_sssom",
                        lambda *a, **k: h.parse_commons_sssom(W.HPO_COMMONS_SSSOM))
    assert h.sssom_version(h.hpo_snomed_sssom("obo")) == "hp/releases/2026-06-23"
    assert h.sssom_version(h.hpo_snomed_sssom()) == COMMONS_VERSION
    with pytest.raises(ValueError):
        h.hpo_snomed_sssom("curated")
