"""The guarded build end to end, on the synthetic world (tests/synthetic.py).

Each guard is checked by what it changes: with guards off the three documented failure
modes appear (every pregnancy code climbs to peripartum CM, every DVT code to
thrombophilia, tularemia captures GI-tract codes); with each guard on, its failure goes
away and nothing else moves. Since guards-v3 the hierarchy test only flags the
tularemia capture; it goes away when the link is curated into `excluded_maps_to`."""
import pytest

import synthetic as W
from aou_mondo.build import GUARDS_OFF, Guards, build_mapping
from aou_mondo.hpo import xrefs_to_sssom
from aou_mondo.ladder import COUNT_SPACES, Rungs

ON = Guards(hierarchy_min_unrelated=3)      # the synthetic GI capture has 3 unrelated
TUL_GI = (W.TUL, "ICD10CM", "A21.3", W.C_GI)  # the tularemia -> GI-tract 'Maps to' link


def _build(guards=ON, rungs=Rungs(), **kw):
    return build_mapping(W.mondo(), W.vocab(), guards=guards, rungs=rungs, **kw)


def _std(b, cid):
    r = b.ladder.resolve(None, cid)
    return r and (r.via, r.targets)


def test_guards_off_reproduces_the_three_failure_modes():
    b = _build(GUARDS_OFF)
    assert _std(b, W.C_GEST) == ("climbed", (W.PPCM, W.PREE))     # O90.3 case
    assert _std(b, W.C_DVT) == ("climbed", (W.THR,))              # thrombophilia case
    assert _std(b, W.C_GI_OTHER) == ("climbed", (W.TUL,))         # tularemia case
    assert _std(b, W.C_PREG) == ("standard_exact", (W.PPCM, W.PREE))
    assert len(b.guard_log) == 0


def test_multimap_guard_removes_the_pregnancy_context_target():
    b = _build(Guards(excluded_xrefs=False, hierarchy=False, multimap=True))
    assert _std(b, W.C_PREG) is None and _std(b, W.C_GEST) is None
    assert _std(b, W.C_PPCM) == ("standard_exact", (W.PPCM,))     # the disorder stays
    assert _std(b, W.C_DVT) == ("climbed", (W.THR,))              # others untouched
    log = b.guard_log
    assert set(log["guard"]) == {"multimap"}
    assert set(log["standard_concept_id"]) == {W.C_PREG}
    assert set(log["source_concept_code"]) == {"O90.3", "O14.9"}


def test_exclusion_removes_venous_thrombosis_from_both_exact_rungs():
    b = _build(Guards(excluded_xrefs=True, hierarchy=False, multimap=False))
    assert _std(b, W.C_DVT) is None and _std(b, W.C_VT) is None
    assert b.ladder.resolve(W.C_VT, W.C_VT) is None               # no source-exact either
    assert b.ladder.resolve(W.I_D6859, W.C_THR).targets == (W.THR,)   # ICD xref kept
    assert b.report["n_xref_excluded"] == 1


ONLY_HIER = dict(excluded_xrefs=False, excluded_maps_to=False, multimap=False)


def test_hierarchy_drop_mode_removes_the_tularemia_gi_capture():
    """The guards-v1/v2 behavior, kept for comparison."""
    b = _build(Guards(**ONLY_HIER, hierarchy_mode="drop", hierarchy_min_unrelated=3))
    assert _std(b, W.C_GI) is None and _std(b, W.C_GI_OTHER) is None
    assert _std(b, W.C_G1) == ("standard_exact", (W.G1,))
    # the ICD code itself is still tularemia's own xref: source-exact keeps it
    assert b.ladder.resolve(W.I_A213, W.C_GI).targets == (W.TUL,)
    assert b.report["n_hierarchy_dropped"] == 1
    assert set(b.guard_log["guard"]) == {"hierarchy"}
    # at the default threshold (10) the synthetic capture is kept and reported as near
    b10 = _build(Guards(**ONLY_HIER, hierarchy_mode="drop"))
    assert _std(b10, W.C_GI) == ("standard_exact", (W.TUL,))
    assert b10.report["n_hierarchy_near_kept"] == 1


def test_hierarchy_flag_mode_keeps_the_link_and_flags_it():
    b = _build(Guards(**ONLY_HIER, hierarchy_min_unrelated=3))
    assert _std(b, W.C_GI) == ("standard_exact", (W.TUL,))
    assert _std(b, W.C_GI_OTHER) == ("climbed", (W.TUL,))
    assert len(b.guard_log) == 0 and b.report["n_hierarchy_dropped"] == 0
    f = b.flags
    assert len(f) == 1
    r = f.iloc[0]
    assert (r.mondo_id, r.source_concept_code, r.standard_concept_id) == (
        W.TUL, "A21.3", W.C_GI)
    assert (r.n_unrelated, r.level, r.review, bool(r.snomed_twin)) == (
        3, "flag", "pending", False)
    assert r.mondo_label == "tularemia" and r.standard_concept_name == "concept 5000"
    # the terms behind the score: n_unrelated of them, with their labels
    assert len(r.unrelated_terms.split()) == 3
    assert len(r.unrelated_labels.split(" | ")) == 3
    assert r.source_concept_name is not None
    # the flag rides on the ladder rows: the exact link, and the code climbing through it
    _src, std = b.ladder.tables()
    flagged = std[std["flag_level"].notna()].set_index("standard_concept_id")
    assert set(flagged.index) == {W.C_GI, W.C_GI_OTHER}
    assert flagged.loc[W.C_GI_OTHER, "flag_review"] == "pending"
    assert flagged.loc[W.C_GI_OTHER, "flag_n_unrelated"] == 3
    assert b.report["flagged_links_in_release_by_review"] == {"pending": 1}
    # below the threshold the row is still listed, as "near"
    b10 = _build(Guards(**ONLY_HIER))
    assert list(b10.flags["level"]) == ["near"]
    assert b10.report["n_flagged_links_in_release"] == 0


def test_curated_maps_to_exclusion_drops_only_the_standard_link():
    g = Guards(excluded_xrefs=False, multimap=False, hierarchy_min_unrelated=3)
    b = _build(g, excluded_maps_to={TUL_GI})
    assert _std(b, W.C_GI) is None and _std(b, W.C_GI_OTHER) is None
    assert b.ladder.resolve(W.I_A213, W.C_GI).targets == (W.TUL,)   # xref stays
    log = b.guard_log
    assert list(log["guard"]) == ["excluded_maps_to"]
    assert list(log["source_concept_code"]) == ["A21.3"]
    assert b.report["n_maps_to_excluded"] == 1
    # the score is computed before the exclusion, so the review is visible
    assert list(b.flags["review"]) == ["excluded"]
    assert b.ladder.link_flags == {}
    # the curated keep list marks a flag as reviewed, and changes nothing else
    k = _build(g, reviewed_keep_maps_to={TUL_GI}, excluded_maps_to=set())
    assert list(k.flags["review"]) == ["kept"]
    assert _std(k, W.C_GI) == ("standard_exact", (W.TUL,))


def test_hierarchy_modes_are_checked():
    with pytest.raises(ValueError):
        Guards(hierarchy_mode="maybe")


def test_all_guards_on_and_the_climb_ties():
    b = _build()
    assert _std(b, W.C_SKIN_TIE) == ("climbed", (W.PYO,))         # nested tie reduced
    assert _std(b, W.C_HYPOMG) == ("climbed", (W.SKIN,))
    assert b.ladder.climb_via[W.C_SKIN_TIE] == (1, [W.C_SKIN, W.C_PYO])
    assert set(b.guard_log["guard"]) == {"excluded_xrefs", "multimap"}
    assert b.identity.guards == ("excluded_xrefs", "hierarchy-flag@3", "excluded_maps_to",
                                 "multimap", "subtype_capture", "most_specific",
                                 "susceptibility_diseases")
    assert Guards().names() == ("excluded_xrefs", "hierarchy-flag", "excluded_maps_to",
                                "multimap", "subtype_capture", "most_specific",
                                "susceptibility_diseases")
    assert Guards(hierarchy_mode="drop", excluded_maps_to=False,
                  subtype_capture=False, most_specific=False,
                  susceptibility_diseases=False).names() == (
        "excluded_xrefs", "hierarchy-drop", "multimap")
    # guards off still keeps the guards-v6 disease filter: it sets which Mondo labels the
    # mapping may reach, it is not a drop
    assert GUARDS_OFF.names() == ("susceptibility_diseases",)


def test_source_exact_claims_a_decomposed_icd_record():
    b = _build(GUARDS_OFF)
    # an O90.3 record whose Maps to decomposition landed on the pregnancy finding
    assert b.ladder.resolve(W.I_O903, W.C_PREG).targets == (W.PPCM,)


def test_hpo_rung_claims_a_code_before_the_climb():
    sssom = xrefs_to_sssom(W.HPO_OBO)
    b = _build(rungs=COUNT_SPACES["source_climb_hpo"], hpo_sssom=sssom)
    r = b.ladder.resolve(None, W.C_HYPOMG)
    assert (r.via, r.axis, r.targets) == ("hpo_exact", "hpo", ("HP:0002917",))
    assert W.C_HYPOMG not in b.ladder.climbed
    assert b.identity.hpo_source_version == "hp/releases/2026-06-23"
    with pytest.raises(ValueError):
        _build(rungs=COUNT_SPACES["source_climb_hpo"])


def test_climb_universe_restricts_the_table_but_not_any_resolution():
    full = _build()
    used = _build(climb_universe=[W.C_SKIN_TIE])
    assert set(used.ladder.climbed) == {W.C_SKIN_TIE}
    assert used.ladder.climbed[W.C_SKIN_TIE] == full.ladder.climbed[W.C_SKIN_TIE]
    b = build_mapping(W.mondo(), W.vocab(used_concepts={"condition_era": [W.C_HYPOMG]}),
                      guards=ON, climb_universe="condition_era")
    assert set(b.ladder.climbed) == {W.C_HYPOMG}


def test_identity_records_versions_and_switches():
    b = _build(rungs=COUNT_SPACES["era"])
    i = b.identity
    assert (i.mondo_version, i.omop_vocabulary_version) == ("synthetic", "v-synthetic")
    assert i.rungs == ("standard_exact", "climb")
    assert "guards=guards-v6" in i.key() and "hpo=none" in i.key()
    src, std = b.ladder.tables()
    assert len(src) == 0 and set(std["step"]) == {2, 4}


def test_compare_ladders_counts_what_the_guards_moved():
    from aou_mondo.ladder import compare_ladders
    off = _build(GUARDS_OFF).ladder
    d = compare_ladders(off, _build().ladder)
    # lost: PREG, GEST (multi-map), VT, DVT (exclusion); GI only flagged
    assert d["lost"] == 4 and d["gained"] == 0 and d["retargeted"] == 0
    assert set(d["changed"]) == {W.C_PREG, W.C_GEST, W.C_VT, W.C_DVT}
    # with the GI link curated out, guards-v3 equals the guards-v2 behavior
    v3 = _build(excluded_maps_to={TUL_GI}).ladder
    v2 = _build(Guards(excluded_maps_to=False, hierarchy_mode="drop",
                       hierarchy_min_unrelated=3)).ladder
    d = compare_ladders(off, v3)
    assert d["lost"] == 6 and set(d["changed"]) == {W.C_PREG, W.C_GEST, W.C_VT, W.C_DVT,
                                                    W.C_GI, W.C_GI_OTHER}
    assert compare_ladders(v2, v3)["unchanged"] == len(
        set(v2.standard_exact) | set(v2.climbed))


def test_mapping_stats_counts_terms_and_codes():
    from aou_mondo.build import mapping_stats
    b = _build(GUARDS_OFF)
    st = mapping_stats(b, W.mondo())
    assert st["source_codes_rung1"] == len(b.ladder.source_exact)
    assert st["terms_reached_any"] >= st["terms_reached_rung1"]
    assert st["terms_reached_any"] <= st["mondo_human_disease_terms"]
    assert st["xrefs_matched_in_vocabulary_by_vocab"]["ICD10CM"] >= 1
    assert st["mondo_rare_terms"] >= 1          # PPCM and the thrombophilia are rare
    assert all(isinstance(v, (int, str, dict)) for v in st.values())


def test_mapping_stats_counts_codes_that_reach_several_terms():
    from aou_mondo.build import mapping_stats
    b = _build(GUARDS_OFF)
    st = mapping_stats(b, W.mondo())
    m4 = st["multi_term_rung4_climb"]
    assert m4["codes"] == len(b.ladder.climbed)
    assert m4["to_2plus_unrelated_terms"] <= m4["to_2plus_terms"] <= m4["codes"]
    # the tie reduction keeps only the most specific term: no climbed code keeps a
    # term together with its ancestor, so every multi-term climb is unrelated
    assert m4["to_2plus_terms"] == m4["to_2plus_unrelated_terms"]


def test_susceptibility_switch_reaches_both_exact_steps(monkeypatch):
    """guards-v6: `Guards.susceptibility_diseases` sets the disease filter of the
    source-exact xrefs and of the mondo2omop rows alike."""
    import aou_mondo.build as B
    seen = []
    real_sx, real_m = B.source_xrefs, B.build_mondo_to_omop

    def sx(**kw):
        seen.append(("source_xrefs", kw["susceptibility_diseases"]))
        return real_sx(**kw)

    def bm(**kw):
        seen.append(("mondo2omop", kw["susceptibility_diseases"]))
        return real_m(**kw)
    monkeypatch.setattr(B, "source_xrefs", sx)
    monkeypatch.setattr(B, "build_mondo_to_omop", bm)
    _build()
    _build(Guards(susceptibility_diseases=False))
    assert seen == [("source_xrefs", True), ("mondo2omop", True),
                    ("source_xrefs", False), ("mondo2omop", False)]
