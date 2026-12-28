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
