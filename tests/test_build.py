"""The guarded build end to end, on the synthetic world (tests/synthetic.py).

Each guard is checked by what it changes: with guards off the three documented failure
modes appear (every pregnancy code climbs to peripartum CM, every DVT code to
thrombophilia, tularemia captures GI-tract codes); with each guard on, its failure goes
away and nothing else moves."""
import pytest

import synthetic as W
from aou_mondo.build import GUARDS_OFF, Guards, build_mapping
from aou_mondo.hpo import xrefs_to_sssom
from aou_mondo.ladder import COUNT_SPACES, Rungs

ON = Guards(hierarchy_min_unrelated=3)      # the synthetic GI capture has 3 unrelated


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


def test_hierarchy_test_removes_the_tularemia_gi_capture():
    b = _build(Guards(excluded_xrefs=False, hierarchy=True, multimap=False,
                      hierarchy_min_unrelated=3))
    assert _std(b, W.C_GI) is None and _std(b, W.C_GI_OTHER) is None
    assert _std(b, W.C_G1) == ("standard_exact", (W.G1,))
    # the ICD code itself is still tularemia's own xref: source-exact keeps it
    assert b.ladder.resolve(W.I_A213, W.C_GI).targets == (W.TUL,)
    assert b.report["n_hierarchy_dropped"] == 1
    # at the default threshold (10) the synthetic capture is kept and reported as near
    b10 = _build(Guards(excluded_xrefs=False, hierarchy=True, multimap=False))
    assert _std(b10, W.C_GI) == ("standard_exact", (W.TUL,))
    assert b10.report["n_hierarchy_near_kept"] == 1


def test_all_guards_on_and_the_climb_ties():
    b = _build()
    assert _std(b, W.C_SKIN_TIE) == ("climbed", (W.PYO,))         # nested tie reduced
    assert _std(b, W.C_HYPOMG) == ("climbed", (W.SKIN,))
    assert b.ladder.climb_via[W.C_SKIN_TIE] == (1, [W.C_SKIN, W.C_PYO])
    assert set(b.guard_log["guard"]) == {"excluded_xrefs", "hierarchy", "multimap"}
    assert b.identity.guards == ("excluded_xrefs", "hierarchy@3", "multimap")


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
    assert "guards=guards-v2" in i.key() and "hpo=none" in i.key()
    src, std = b.ladder.tables()
    assert len(src) == 0 and set(std["step"]) == {2, 4}


def test_compare_ladders_counts_what_the_guards_moved():
    from aou_mondo.ladder import compare_ladders
    d = compare_ladders(_build(GUARDS_OFF).ladder, _build().ladder)
    # lost: PREG, GEST (multi-map), VT, DVT (exclusion), GI, GI_OTHER (hierarchy)
    assert d["lost"] == 6 and d["gained"] == 0 and d["retargeted"] == 0
    assert set(d["changed"]) == {W.C_PREG, W.C_GEST, W.C_VT, W.C_DVT, W.C_GI,
                                 W.C_GI_OTHER}
