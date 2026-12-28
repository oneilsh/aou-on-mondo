"""The three guards as pure functions (from charmpheno:claude/dismech-ribbon
tests/scripts/test_dismech_ribbon.py, exps 0136 and 0137)."""
import pandas as pd

from aou_mondo.guards import (EXCLUDED_MONDO_XREFS, drop_ancestor_multimap_targets,
                              drop_excluded_xrefs, overbroad_exact_rows)


def test_multimap_guard_drops_the_broad_target_and_keeps_the_disorder():
    O903, PPCM, PREG = 45576878, 4037495, 444094
    J45, ASTHMA = 1, 317009
    X, A, B = 2, 10, 20                       # incomparable targets: both kept
    src = {O903: {PPCM, PREG}, J45: {ASTHMA}, X: {A, B}}
    kept, dropped = drop_ancestor_multimap_targets(src, [(PREG, PPCM), (99, A)])
    assert kept == {O903: {PPCM}, J45: {ASTHMA}, X: {A, B}}
    assert dropped == [(O903, PREG)]


def test_multimap_guard_fan_in_drops_a_context_concept_shared_by_unrelated_terms():
    """444094 is the exact concept of peripartum CM AND preeclampsia (unrelated in
    Mondo): dropped even when SNOMED does not place it above the disorder. A concept
    shared by NESTED terms is kept, and a 1:1 map is never touched."""
    O903, PPCM, PREG, O14, PREE = 1, 4037495, 444094, 2, 439393
    PCM, PRE, HYP = "MONDO:0018920", "MONDO:0005081", "MONDO:0001134"
    padj = {PRE: [HYP], PCM: []}
    src = {O903: {PPCM, PREG}, O14: {PREE, PREG}, 3: {PREG}}
    terms = {PPCM: {PCM}, PREG: {PCM, PRE}, PREE: {PRE}}
    kept, _ = drop_ancestor_multimap_targets(src, [], terms_of_target=terms,
                                             parent_adj=padj)
    assert kept[O903] == {PPCM} and kept[O14] == {PREE}
    assert kept[3] == {PREG}                                     # 1:1 map untouched
    kept2, _ = drop_ancestor_multimap_targets(
        {O14: {PREE, PREG}}, [], terms_of_target={PREG: {PRE, HYP}, PREE: {PRE}},
        parent_adj=padj)
    assert kept2[O14] == {PREE, PREG}


def test_hierarchy_test_drops_overbroad_targets_and_spares_consistent_ones():
    """An ICD target that SNOMED puts above >= min_unrelated Mondo terms Mondo does not
    put under the disease is over-broad (tularemia <- 'Disorder of GI tract'); a target
    whose subsumed terms are Mondo descendants is kept (DCM over peripartum and
    familial DCM); SNOMED same_as rows are never dropped."""
    TUL, CROHN, DIVERT, GERD = "MONDO:1", "MONDO:2", "MONDO:3", "MONDO:4"
    DCM, PPCM, FDCM, ALC = "MONDO:10", "MONDO:11", "MONDO:12", "MONDO:13"
    GI, DCM_C = 500, 600
    padj = {PPCM: [DCM], FDCM: [DCM]}
    rows = [(TUL, "ICD10CM", 1, GI), (TUL, "SNOMED", 2, GI), (DCM, "ICD10CM", 3, DCM_C)]
    subsumed = {GI: {CROHN, DIVERT, GERD}, DCM_C: {PPCM, FDCM, ALC}}
    r = overbroad_exact_rows(rows, subsumed, padj, min_unrelated=3)
    assert r.dropped == [(TUL, "ICD10CM", 1, GI)]
    assert (DCM, "ICD10CM", 3, DCM_C) in r.kept          # 1 unrelated (ALC) < 3
    assert r.near_counts == {(TUL, GI): 3}
    r10 = overbroad_exact_rows(rows, subsumed, padj)     # the default, 10
    assert r10.dropped == [] and r10.near_counts == {(TUL, GI): 3}


def test_curated_xref_exclusion_and_snomed_suspects():
    assert ("MONDO:0008559", "SNOMED", "111293003") in EXCLUDED_MONDO_XREFS
    assert ("MONDO:0005754", "SNOMED", "352818000") in EXCLUDED_MONDO_XREFS
    assert ("MONDO:0007399", "SNOMED", "57219006") in EXCLUDED_MONDO_XREFS
    assert ("MONDO:0007681", "SNOMED", "267369002") in EXCLUDED_MONDO_XREFS
    df = pd.DataFrame({"mondo_id": ["MONDO:0008559", "MONDO:0008559", "MONDO:0002305"],
                       "vocabulary_id": ["SNOMED", "ICD10CM", "SNOMED"],
                       "concept_code": ["111293003", "D68.59", "234467004"]})
    kept, n = drop_excluded_xrefs(df)
    assert n == 1 and list(kept["concept_code"]) == ["D68.59", "234467004"]
    rows = [("MONDO:9", "SNOMED", 1, 777)]
    r = overbroad_exact_rows(rows, {777: {f"MONDO:{i}" for i in range(20, 32)}}, {})
    assert r.dropped == [] and r.kept == rows
    assert r.snomed_suspects == {("MONDO:9", 777): 12}


def test_curated_maps_to_lists_are_well_formed_and_disjoint():
    from aou_mondo.guards import EXCLUDED_MAPS_TO, REVIEWED_KEEP_MAPS_TO
    assert len(EXCLUDED_MAPS_TO) == 19 and len(REVIEWED_KEEP_MAPS_TO) == 6
    assert not EXCLUDED_MAPS_TO & REVIEWED_KEEP_MAPS_TO
    # a SNOMED xref is curated in EXCLUDED_MONDO_XREFS, unless its code is non-standard
    # and OMOP maps it on (a 'Maps to' hop, like an ICD code's): one such entry
    snomed_hops = {("MONDO:0023154", "SNOMED", "715432009", 377252)}
    for m, v, c, t in EXCLUDED_MAPS_TO | REVIEWED_KEEP_MAPS_TO:
        assert m.startswith("MONDO:") and isinstance(t, int)
        assert v == "ICD10CM" or (m, v, c, t) in snomed_hops
    # the motivating case: gastrointestinal tularemia -> Disorder of GI tract
    assert ("MONDO:0001916", "ICD10CM", "A21.3", 4000610) in EXCLUDED_MAPS_TO


def test_drop_excluded_maps_to_and_link_review():
    from aou_mondo.guards import drop_excluded_maps_to, link_review
    df = pd.DataFrame({"mondo_id": ["M:1", "M:1", "M:2"],
                       "vocabulary_id": ["ICD10CM", "SNOMED", "ICD10CM"],
                       "concept_code": ["A1", "s1", "B2"],
                       "standard_concept_id": [10, 10, 20]})
    bad = {("M:1", "ICD10CM", "A1", 10)}
    kept, dropped = drop_excluded_maps_to(df, bad)
    assert list(dropped["concept_code"]) == ["A1"] and len(kept) == 2
    assert link_review("M:1", "ICD10CM", "A1", 10, excluded=bad, kept=set()) == "excluded"
    assert link_review("M:1", "SNOMED", "s1", 10, excluded=bad, kept=set()) == "declared"
    assert link_review("M:2", "ICD10CM", "B2", 20, excluded=bad,
                       kept={("M:2", "ICD10CM", "B2", 20)}) == "kept"
    assert link_review("M:2", "ICD10CM", "B2", 21, excluded=bad, kept=set()) == "pending"


def test_link_review_curated_lists_win_over_declared():
    from aou_mondo.guards import link_review
    assert link_review("MONDO:0023154", "SNOMED", "715432009", 377252) == "excluded"
    assert link_review("MONDO:0018975", "SNOMED", "92824003", 377252) == "declared"
    assert link_review("MONDO:0001916", "ICD10CM", "A21.3", 4000610) == "excluded"
    assert link_review("MONDO:X", "ICD10CM", "Z99", 1) == "pending"


import aou_mondo.guards as G  # noqa: E402


def test_every_curated_exclusion_has_one_reason():
    keys = set(G.EXCLUDED_MONDO_XREFS) | set(G.EXCLUDED_MAPS_TO)
    assert set(G.EXCLUSION_REASONS) == keys
    for k, r in G.EXCLUSION_REASONS.items():
        assert r and "\t" not in r and "\n" not in r and len(r) <= 200, k
