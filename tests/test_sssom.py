"""The SSSOM export (aou_mondo/sssom.py; issue #2), on hand-built ladders and the synthetic
world (tests/synthetic.py)."""
import synthetic as W
from aou_mondo import sssom as S
from aou_mondo.ladder import CodeLadder, Rungs


def _ladder(climb_via, standard_exact, link_flags=None, climbed=None):
    climbed = climbed or {d: ["MONDO:1"] for d in climb_via}
    return CodeLadder(rungs=Rungs(), standard_exact=standard_exact, climbed=climbed,
                      climb_via=climb_via, link_flags=link_flags or {})


# --------------------------------------------------------------------------- #
# climb chains                                                                 #
# --------------------------------------------------------------------------- #
def test_two_step_chain():
    lad = _ladder({10: (2, [30])}, {30: {"MONDO:1"}})
    chains = S.climb_chains(lad, [(10, 20), (20, 30)])
    assert chains[(10, "MONDO:1")] == S.ClimbChain(30, 2, (10, 20, 30), False)


def test_diamond_is_ambiguous_and_takes_the_lowest_id():
    lad = _ladder({10: (2, [30])}, {30: {"MONDO:1"}})
    chains = S.climb_chains(lad, [(10, 22), (10, 21), (21, 30), (22, 30)])
    assert chains[(10, "MONDO:1")] == S.ClimbChain(30, 2, (10, 21, 30), True)


def test_edges_that_do_not_realise_the_distance_give_no_chain():
    lad = _ladder({10: (2, [30])}, {30: {"MONDO:1"}})
    chains = S.climb_chains(lad, [(10, 30)])
    assert chains[(10, "MONDO:1")] == S.ClimbChain(30, 2, None, False)


def test_the_anchor_is_the_highest_scoring_flagged_link():
    lad = _ladder({10: (1, [30, 31])}, {30: {"MONDO:1"}, 31: {"MONDO:1"}},
                  link_flags={(31, "MONDO:1"): (12, "flag", "pending")})
    chains = S.climb_chains(lad, [(10, 30), (10, 31)])
    assert chains[(10, "MONDO:1")] == S.ClimbChain(31, 1, (10, 31), False)


def test_the_anchor_carries_the_rows_mondo_label():
    lad = _ladder({10: (1, [30, 31])}, {30: {"MONDO:2"}, 31: {"MONDO:1"}},
                  climbed={10: ["MONDO:1", "MONDO:2"]})
    chains = S.climb_chains(lad, [(10, 30), (10, 31)])
    assert chains[(10, "MONDO:1")].anchor == 31
    assert chains[(10, "MONDO:2")].anchor == 30


def test_frame_vocab_export_isa_edges_and_concepts():
    v = W.vocab()
    e = v.export_isa_edges()
    assert (W.C_SKIN_TIE, W.C_PYO) in set(zip(e.concept_id_1, e.concept_id_2))
    assert set(e.columns) == {"concept_id_1", "concept_id_2"}
    c = v.export_concepts()
    assert set(c.concept_id) >= {W.C_PPCM, W.C_HYPOMG}
    assert W.I_O903 not in set(c.concept_id)
    assert list(c.columns) == ["concept_id", "vocabulary_id", "concept_code"]


def test_isa_edges_skip_deprecated_rows_and_keep_standard_snomed_outside_conditions():
    import pandas as pd
    from aou_mondo.vocab import FrameVocab
    concept, cr, ca = W.vocab_frames()
    concept = pd.concat([concept, pd.DataFrame(
        [(9900, "concept 9900", "SNOMED", "Observation", "s9900", "S"),
         (9901, "icdo 9901", "ICDO3", "Condition", "8000/3-C50.9", "S"),
         (9902, "nonstd 9902", "SNOMED", "Condition", "s9902", None)],
        columns=concept.columns)], ignore_index=True)
    cr = pd.concat([cr.assign(invalid_reason=None), pd.DataFrame(
        [(W.C_GEST, W.C_PPCM, "Is a", "D"), (W.C_DVT, 9900, "Is a", None),
         (9901, W.C_SKIN, "Is a", None), (9902, W.C_SKIN, "Is a", None)],
        columns=["concept_id_1", "concept_id_2", "relationship_id", "invalid_reason"])],
        ignore_index=True)
    v = FrameVocab(concept, cr, ca)
    e = set(zip(v.export_isa_edges().concept_id_1, v.export_isa_edges().concept_id_2))
    assert (W.C_GEST, W.C_PPCM) not in e          # deprecated: concept_ancestor ignores it
    assert (W.C_DVT, 9900) in e                   # a standard SNOMED Observation concept
    assert (9901, W.C_SKIN) in e                  # a standard ICD-O-3 condition up to SNOMED
    assert (9902, W.C_SKIN) not in e              # a non-standard concept
    assert {9900, 9901} <= set(v.export_concepts().concept_id)


# --------------------------------------------------------------------------- #
# the synthetic world's release build                                          #
# --------------------------------------------------------------------------- #
def _world():
    from aou_mondo.build import Guards, build_mapping
    from aou_mondo.hpo import parse_commons_sssom
    from aou_mondo.ladder import COUNT_SPACES
    hpo = parse_commons_sssom(W.HPO_COMMONS_SSSOM)
    b = build_mapping(W.mondo(), W.vocab(), guards=Guards(hierarchy_min_unrelated=3),
                      rungs=COUNT_SPACES["source_climb_hpo"], hpo_sssom=hpo)
    c = W.vocab_frames()[0]
    identities = {int(i): (v, k) for i, v, k in
                  zip(c.concept_id, c.vocabulary_id, c.concept_code)}
    icd_names = {int(i): n for i, v, n in zip(c.concept_id, c.vocabulary_id,
                                              c.concept_name) if v in ("ICD10CM", "ICD9CM")}
    hpo_labels = dict(zip(hpo.subject_id, hpo.subject_label))
    return b, identities, icd_names, W.mondo().label_of, hpo_labels


def row(df, rung, subject, obj):
    hit = df[(df.aou_rung == rung) & (df.subject_id == subject) & (df.object_id == obj)]
    assert len(hit) == 1, (rung, subject, obj, len(hit))
    return hit.iloc[0]


def _main_rows():
    b, ident, icd, labels, _ = _world()
    return S.mapping_rows(b, ident, icd, labels, "2026-06-02")


def test_main_rows_have_exactly_the_sssom_columns():
    assert list(_main_rows().columns) == S.ROW_COLUMNS


def test_icd_source_exact_row_has_its_label():
    r = row(_main_rows(), "source_exact", "ICD10CM:A21.3", W.TUL)
    assert (r.predicate_id, r.subject_label, r.mapping_justification) == \
        ("skos:exactMatch", "icd A21.3", "semapv:UnspecifiedMatching")
    assert r.mapping_chain == "MONDO:0000020 same_as ICD10CM:A21.3"
    assert r.mapping_provider == \
        "http://purl.obolibrary.org/obo/mondo/releases/2026-06-02/mondo.owl"
    assert r.omop_concept_id == str(W.I_A213) and r.object_label == "tularemia"


def test_maps_to_only_link_is_a_close_match_with_its_chain_and_flag():
    r = row(_main_rows(), "standard_exact", "SCTID:s5000", W.TUL)
    assert (r.predicate_id, r.mapping_justification) == \
        ("skos:closeMatch", "semapv:MappingChaining")
    assert r.mapping_chain == "MONDO:0000020 same_as ICD10CM:A21.3 >Maps to> SCTID:s5000"
    assert (r.hierarchy_flag, r.link_review) == ("flag", "pending")
    assert r.subject_label == "" and r.mapping_provider == ""


def test_a_pair_reached_directly_and_through_maps_to_is_exact_and_lists_both_routes():
    r = row(_main_rows(), "standard_exact", "SCTID:s1001", W.PPCM)
    assert r.predicate_id == "skos:exactMatch"
    assert r.mapping_chain == ("MONDO:0000010 same_as ICD10CM:O90.3 >Maps to> SCTID:s1001"
                               " | MONDO:0000010 same_as SCTID:s1001")
    assert r.mapping_provider.endswith("/mondo.owl")


def test_a_standard_snomed_same_as_code_appears_once_per_rung():
    rows = _main_rows()
    assert row(rows, "source_exact", "SCTID:s1001", W.PPCM).predicate_id == "skos:exactMatch"
    assert row(rows, "standard_exact", "SCTID:s1001", W.PPCM).predicate_id == \
        "skos:exactMatch"


def test_unknown_vocabulary_falls_back_to_omop_curie():
    assert S.curie(42, {42: ("OMOP Extension", "OMOP123")}) == "OMOP:42"
    assert S.curie(43, {}) == "OMOP:43"
    assert S.curie(7, {7: ("SNOMED", "123")}) == "SCTID:123"


def test_no_snomed_text_in_rows():
    names = {n for n in W.vocab_frames()[0].concept_name if n.startswith("concept ")}
    assert not names & set(_main_rows().to_numpy().ravel())


# --------------------------------------------------------------------------- #
# HPO, climb and exclusions files                                              #
# --------------------------------------------------------------------------- #
import aou_mondo.guards as G  # noqa: E402


def test_hpo_row():
    b, ident, _, _, hpo_labels = _world()
    r = row(S.hpo_rows(b, ident, hpo_labels), "hpo_exact", "SCTID:190855004", "HP:0002917")
    assert (r.predicate_id, r.object_label, r.mapping_justification, r.mapping_chain) == \
        ("oboInOwl:hasDbXref", "Hypomagnesemia", "semapv:UnspecifiedMatching", "")
    assert r.omop_concept_id == str(W.C_HYPOMG)


def _climb():
    b, ident, _, labels, _ = _world()
    return S.climb_rows(b, ident, S.climb_chains(b.ladder, W.vocab().export_isa_edges()
                                                 .itertuples(index=False, name=None)),
                        labels)


def test_climb_row_carries_the_chain_and_the_anchor_flag():
    r = row(_climb(), "climb", "SCTID:s8400", W.TUL)   # GI-other climbs to the flagged GI link
    assert (r.predicate_id, r.mapping_justification) == \
        ("skos:broadMatch", "semapv:MappingChaining")
    assert (r.climb_distance, r.chain_ambiguous) == ("1", "false")
    assert r.mapping_chain == "SCTID:s8400 >is_a> SCTID:s5000 >standard_exact> MONDO:0000020"
    assert (r.hierarchy_flag, r.link_review) == ("flag", "pending")


def test_climb_tie_reduced_to_the_more_specific_label():
    r = row(_climb(), "climb", "SCTID:s8200", W.PYO)
    assert r.mapping_chain == "SCTID:s8200 >is_a> SCTID:s6001 >standard_exact> MONDO:0000031"
    assert set(_climb().object_id) == {W.TUL, W.PYO}


def test_hpo_claimed_code_does_not_climb():
    assert "SCTID:190855004" not in set(_climb().subject_id)


def test_climb_row_without_a_realised_chain_is_still_written():
    b, ident, _, labels, _ = _world()
    rows = S.climb_rows(b, ident, S.climb_chains(b.ladder, []), labels)
    r = row(rows, "climb", "SCTID:s8400", W.TUL)
    assert (r.mapping_chain, r.climb_distance) == ("", "1")


def test_excluded_xref_row():
    _, ident, _, labels, _ = _world()
    rows, survivors = S.excluded_rows(ident, labels, set())
    r = row(rows, "", "SCTID:111293003", W.THR)        # aou_rung is empty on exclusions
    assert (r.predicate_id, r.predicate_modifier, r.mapping_justification) == \
        ("skos:exactMatch", "Not", "semapv:ManualMappingCuration")
    assert r.comment == G.EXCLUSION_REASONS[(W.THR, "SNOMED", "111293003")]
    assert r.mapping_chain == "MONDO:0008559 same_as SCTID:111293003"
    assert len(rows) == len(G.EXCLUDED_MONDO_XREFS) + len(G.EXCLUDED_MAPS_TO)
    assert survivors == []


def test_excluded_maps_to_row_is_a_negated_close_match_on_the_standard_concept():
    key = ("MONDO:0000020", "ICD10CM", "A21.3", W.C_GI)
    _, ident, _, labels, _ = _world()
    rows, _ = S.excluded_rows(ident, labels, set(), xrefs=frozenset(),
                              maps_to=frozenset({key}), reasons={key: "test reason"})
    r = row(rows, "", "SCTID:s5000", W.TUL)
    assert (r.predicate_id, r.predicate_modifier, r.comment) == \
        ("skos:closeMatch", "Not", "test reason")
    assert r.mapping_chain == "MONDO:0000020 same_as ICD10CM:A21.3 >Maps to> SCTID:s5000"


def test_excluded_maps_to_that_survives_another_way_gets_no_row():
    key = ("MONDO:0000010", "ICD10CM", "O90.3", W.C_PPCM)
    _, ident, _, labels, _ = _world()
    rows, survivors = S.excluded_rows(ident, labels, {(W.C_PPCM, W.PPCM)},
                                      xrefs=frozenset(), maps_to=frozenset({key}),
                                      reasons={key: "test"})
    assert rows.empty and survivors == [key]


# --------------------------------------------------------------------------- #
# metadata, writer, export                                                     #
# --------------------------------------------------------------------------- #
import pytest  # noqa: E402
import yaml  # noqa: E402

from aou_mondo.hpo import read_sssom_tsv  # noqa: E402


def exported(release_tag="t"):
    b, ident, icd, labels, hpo_labels = _world()
    files, report = S.export_sssom(
        b, ident, icd, W.vocab().export_isa_edges().itertuples(index=False, name=None),
        labels, hpo_labels, mondo_version="2026-06-02", release_tag=release_tag,
        mapping_date="2026-12-28")
    return b, files, report


def yaml_header(path):
    return yaml.safe_load("\n".join(line[2:] for line in path.read_text().splitlines()
                                    if line.startswith("# ")))


def test_export_gives_the_four_files_in_order_and_a_report():
    _, files, report = exported()
    assert [f.name for f in files] == ["aou_mondo", "aou_mondo_hpo", "aou_mondo_climb",
                                       "aou_mondo_excluded"]
    assert report["chains"] == 2 and report["ambiguous"] == 0 and report["unrealised"] == 0
    assert report["excluded_survivors"] == []


def test_written_file_round_trips(tmp_path):
    b, files, _ = exported()
    p = S.write_sssom(files[0], tmp_path)
    assert p.name == "aou_mondo.sssom.tsv"
    back = read_sssom_tsv(p)
    assert len(back) == len(files[0].rows)
    h = yaml_header(p)
    assert h["mapping_set_version"] == b.identity.key()
    assert h["mapping_set_id"] == \
        "https://github.com/oneilsh/aou-on-mondo/releases/download/t/aou_mondo.sssom.tsv"
    assert h["mapping_date"] == "2026-12-28"
    assert "license" not in h
    assert set(h["curie_map"]) >= {"SCTID", "ICD10CM", "MONDO", "skos", "semapv"}
    assert "HP" not in h["curie_map"]
    slots = {d["slot_name"]: d for d in h["extension_definitions"]}
    assert set(slots) == {"aou_rung", "omop_concept_id", "mapping_chain",
                          "hierarchy_flag", "link_review"}
    assert slots["aou_rung"]["property"] == \
        "https://github.com/oneilsh/aou-on-mondo/blob/HEAD/docs/sssom.md#aou_rung"
    assert "climb_distance" not in back.columns and "predicate_modifier" not in back.columns


def test_hpo_file_carries_the_hpo_licence_and_statement(tmp_path):
    _, files, _ = exported()
    h = yaml_header(S.write_sssom(files[1], tmp_path))
    assert h["license"] == "https://hpo.jax.org/app/license"
    assert "2026-09-01" in h["mapping_set_description"]
    assert "cannot be rerun" in h["mapping_set_description"]
    assert "monarch-mapping-commons@0707f87" in h["mapping_set_description"]


def test_header_survives_awkward_text(tmp_path):
    _, files, _ = exported()
    f = S.SssomFile("x", {"mapping_set_id": "https://e/x",
                          "mapping_set_description": 'a: "b" # c'},
                    files[0].rows.head(1).assign(object_label="tab\there\nand"))
    p = S.write_sssom(f, tmp_path)
    assert yaml_header(p)["mapping_set_description"] == 'a: "b" # c'
    assert read_sssom_tsv(p).object_label[0] == "tab here and"


def test_files_validate_with_sssom_py(tmp_path):
    pytest.importorskip("sssom")
    from sssom.parsers import parse_sssom_table
    _, files, _ = exported()
    for f in files:
        msdf = parse_sssom_table(S.write_sssom(f, tmp_path))
        assert len(msdf.df) == len(f.rows), f.name


def test_every_file_states_its_scope(tmp_path):
    b, files, _ = exported()
    for f in files:
        d = yaml_header(S.write_sssom(f, tmp_path))["mapping_set_description"]
        assert f"OMOP vocabulary release {b.identity.omop_vocabulary_version}" in d, f.name
        assert "not limited to codes used in All of Us records" in d, f.name


def test_nebraska_lexicon_codes_are_sctids():
    assert S.curie(5, {5: ("Nebraska Lexicon", "29480001000004107")}) == \
        "SCTID:29480001000004107"


def test_a_subject_outside_the_prefixed_vocabularies_carries_its_omop_code():
    b, ident, _, labels, _ = _world()
    ident = {**ident, W.C_GI_OTHER: ("ICDO3", "8140/3-C50.9")}
    rows = S.climb_rows(b, ident, S.climb_chains(b.ladder, W.vocab().export_isa_edges()
                                                 .itertuples(index=False, name=None)),
                        labels)
    r = row(rows, "climb", f"OMOP:{W.C_GI_OTHER}", W.TUL)
    assert (r.omop_concept_id, r.omop_concept_code) == (str(W.C_GI_OTHER), "8140/3-C50.9")
    assert r.mapping_chain.startswith(f"OMOP:{W.C_GI_OTHER} >is_a> SCTID:s5000")
    other = row(rows, "climb", "SCTID:s8200", W.PYO)
    assert other.omop_concept_code == ""          # a prefixed subject carries its code already


# --------------------------------------------------------------------------- #
# the HPO file lists every standard concept with an HPO xref (issue #14)       #
# --------------------------------------------------------------------------- #
def _world_hpo_on_a_mondo_code():
    """The synthetic world with a second HPO xref, on SCTID s5001: a code the exact
    Mondo rung claims ('gi disease one'), so the ladder never uses its HPO match."""
    from aou_mondo.build import Guards, build_mapping
    from aou_mondo.hpo import parse_commons_sssom
    from aou_mondo.ladder import COUNT_SPACES
    text = W.HPO_COMMONS_SSSOM + ("HP:0002014\tDiarrhea\toboInOwl:hasDbXref\tSCTID:s5001\t"
                                  "semapv:UnspecifiedMatching\t\n")
    hpo = parse_commons_sssom(text)
    b = build_mapping(W.mondo(), W.vocab(), guards=Guards(hierarchy_min_unrelated=3),
                      rungs=COUNT_SPACES["source_climb_hpo"], hpo_sssom=hpo)
    _, ident, _, _, _ = _world()
    return b, ident, dict(zip(hpo.subject_id, hpo.subject_label))


def test_the_build_keeps_every_standard_concept_with_an_hpo_xref():
    b, _, _ = _world_hpo_on_a_mondo_code()
    assert b.hpo_xrefs == {W.C_HYPOMG: {"HP:0002917"}, W.C_G1: {"HP:0002014"}}
    assert set(b.ladder.hpo_exact) == {W.C_HYPOMG}          # the ladder's HPO step


def test_hpo_rows_flag_which_way_the_ladder_resolves_each_concept():
    b, ident, labels = _world_hpo_on_a_mondo_code()
    rows = S.hpo_rows(b, ident, labels)
    assert row(rows, "hpo_exact", "SCTID:190855004", "HP:0002917").ladder_resolution == "hpo"
    r = row(rows, "hpo_exact", "SCTID:s5001", "HP:0002014")
    assert (r.ladder_resolution, r.predicate_id) == ("mondo", "oboInOwl:hasDbXref")


def test_hpo_file_declares_ladder_resolution(tmp_path):
    b, ident, labels = _world_hpo_on_a_mondo_code()
    c = W.vocab_frames()[0]
    files, _ = S.export_sssom(b, ident, {}, [], W.mondo().label_of, labels,
                              mondo_version="2026-06-02", mapping_date="2026-12-29")
    h = yaml_header(S.write_sssom(files[1], tmp_path))
    assert "ladder_resolution" in {d["slot_name"] for d in h["extension_definitions"]}
    assert "ladder_resolution" in h["mapping_set_description"]
