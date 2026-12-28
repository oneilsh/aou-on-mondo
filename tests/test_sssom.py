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


def test_frame_vocab_condition_isa_edges_and_concepts():
    v = W.vocab()
    e = v.condition_isa_edges()
    assert (W.C_SKIN_TIE, W.C_PYO) in set(zip(e.concept_id_1, e.concept_id_2))
    assert set(e.columns) == {"concept_id_1", "concept_id_2"}
    c = v.standard_condition_concepts()
    assert set(c.concept_id) >= {W.C_PPCM, W.C_HYPOMG}
    assert W.I_O903 not in set(c.concept_id)
    assert list(c.columns) == ["concept_id", "vocabulary_id", "concept_code"]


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
