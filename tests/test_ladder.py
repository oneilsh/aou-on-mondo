"""The ladder's pure pieces (from charmpheno:main analysis/cloud/tests/test_mondo_usage.py
and charmpheno:claude/dismech-ribbon charmpheno/tests/test_mondo_native_dag.py), plus the
switchable precedence."""
from aou_mondo.graph import parent_adjacency
from aou_mondo.ladder import (COUNT_SPACES, CodeLadder, Rungs,
                              nearest_mapped_standard_ancestors, reduce_tie_map,
                              resolve_code_terms)

_A, _B, _C, _D, _E = (f"MONDO:000000{i}" for i in range(1, 6))
PA = parent_adjacency({_A: [_B, _C], _B: [_D], _C: [_D, _E]})


def test_nearest_mapped_standard_ancestors_picks_min_distance():
    assert nearest_mapped_standard_ancestors([(100, 10, 1), (100, 20, 2)]) == {100: [10]}


def test_nearest_mapped_standard_ancestors_keeps_ties():
    edges = [(100, 10, 2), (100, 20, 2), (100, 30, 3)]
    assert nearest_mapped_standard_ancestors(edges) == {100: [10, 20]}


def test_nearest_mapped_standard_ancestors_excludes_distance_zero_and_empty():
    assert nearest_mapped_standard_ancestors([(100, 100, 0)]) == {}
    assert nearest_mapped_standard_ancestors([]) == {}
    assert nearest_mapped_standard_ancestors(
        [(1, 5, 1), (2, 6, 4), (2, 7, 4)]) == {1: [5], 2: [6, 7]}


def test_reduce_tie_map_keeps_most_specific():
    parents = {"carbuncle": ["pyoderma"], "pyoderma": ["skin"], "skin": [],
               "hereditary": [], "endocrine": []}
    pairs = [(1, "carbuncle"), (1, "pyoderma"), (1, "skin"),
             (2, "hereditary"), (2, "endocrine"), (3, "skin")]
    out = reduce_tie_map(pairs, parents)
    assert out[1] == ["carbuncle"]
    assert out[2] == ["endocrine", "hereditary"]
    assert out[3] == ["skin"]


def test_resolve_code_terms_prefers_exact_and_never_climbs_past_it():
    out = resolve_code_terms([(11, _D)], [(11, _A), (22, _C)], PA)
    assert out == {11: [_D], 22: [_C]}


def test_resolve_code_terms_reduces_nested_ties_and_keeps_orthogonal_ones():
    assert resolve_code_terms([], [(7, _D), (7, _C), (7, _A)], PA)[7] == [_D]
    assert resolve_code_terms([], [(7, _B), (7, _E)], PA)[7] == [_B, _E]
    assert resolve_code_terms([(11, _D), (11, _E)], [], PA)[11] == [_D, _E]


def _ladder(rungs):
    return CodeLadder(rungs=rungs, source_exact={901: {_B}},
                      standard_exact={11: {_D}}, hpo_exact={33: {"HP:1"}},
                      climbed={22: [_C], 33: [_A]}, climb_via={22: (1, [11])})


def test_precedence_first_hit_wins():
    lad = _ladder(COUNT_SPACES["source_climb_hpo"])
    assert lad.resolve(901, 11).via == "source_exact"       # source beats standard
    assert lad.resolve(902, 11).targets == (_D,)
    assert lad.resolve(None, 33).axis == "hpo"              # HPO claims before climb
    assert lad.resolve(None, 22) == (4, "climbed", "mondo", (_C,))
    assert lad.resolve(None, 99) is None


def test_count_spaces_are_rung_settings():
    assert _ladder(COUNT_SPACES["source"]).resolve(None, 11) is None
    assert _ladder(COUNT_SPACES["standard"]).resolve(901, 11).via == "standard_exact"
    era = _ladder(COUNT_SPACES["era"])
    assert era.resolve(901, 22).via == "climbed"            # no source rung
    assert _ladder(COUNT_SPACES["source_climb"]).resolve(None, 33).targets == (_A,)


def test_an_exact_code_never_climbs_with_rung_two_off():
    lad = _ladder(Rungs(source_exact=True, standard_exact=False, climb=True))
    assert lad.resolve(None, 11) is None


def test_tables_emit_only_rungs_switched_on():
    src, std = _ladder(COUNT_SPACES["era"]).tables()
    assert len(src) == 0
    assert set(std["via"]) == {"standard_exact", "climbed"}
    row = std[std["standard_concept_id"] == 22].iloc[0]
    assert row["climb_level"] == 1 and row["climb_ancestor_ids"] == "11"
