"""The review queue (`aou_mondo.review`): term flags, link attribution, impact from
published cells, and the tripwire. Synthetic inputs only."""
import pandas as pd
import pytest

from aou_mondo import review as R

FLAGS = pd.DataFrame(
    [("MONDO:1", "one", "ICD10CM", 11, "A1", 500, 12, "flag", False, "pending"),
     ("MONDO:1", "one", "SNOMED", 12, "S1", 501, 4, "near", True, "declared"),
     ("MONDO:2", "two", "ICD10CM", 13, "B2", 600, 15, "flag", False, "excluded"),
     ("MONDO:2", "two", "ICD10CM", 14, "B3", 600, 15, "flag", False, "kept")],
    columns=R.REVIEW_COLUMNS)


class Lad:
    def __init__(self, standard_exact, climb_via, link_flags=None):
        self.standard_exact, self.climb_via = standard_exact, climb_via
        self.link_flags = link_flags or {}


def _cells(rows):
    return pd.DataFrame(rows, columns=["axis", "target", "origin", "step", "n", "std"])


def test_term_flags_take_the_top_score_level_and_most_urgent_review():
    tf = R.term_flags(FLAGS)
    assert tf["MONDO:1"] == {"n": 12, "level": "flag", "review": "pending"}
    assert tf["MONDO:2"] == {"n": 15, "level": "flag", "review": "kept"}


def test_link_of_exact_and_climbed():
    scores = {(500, "MONDO:1"): 12, (501, "MONDO:1"): 4}
    via = {900: (1, [501, 500]), 901: (2, [777])}
    assert R.link_of(500, "MONDO:1", 2, via, scores) == (500, "MONDO:1")
    assert R.link_of(502, "MONDO:1", 2, via, scores) is None
    assert R.link_of(900, "MONDO:1", 4, via, scores) == (500, "MONDO:1")   # top score
    assert R.link_of(901, "MONDO:1", 4, via, scores) is None
    assert R.link_of(None, "MONDO:1", 4, via, scores) is None


def test_review_payload_impact_from_release_and_from_guards_off():
    rel = Lad({500: {"MONDO:1"}, 501: {"MONDO:1"}}, {900: (1, [500])})
    off = Lad({500: {"MONDO:1"}, 501: {"MONDO:1"}, 600: {"MONDO:2"}}, {900: (1, [500])})
    rel_cells = _cells([("mondo", "MONDO:1", 11, 2, 25, 500),      # 30 published
                        ("mondo", "MONDO:1", 77, 4, 3, 900),       # 10
                        ("hpo", "HP:1", 78, 3, 99, 900)])          # other axis: ignored
    off_cells = _cells([("mondo", "MONDO:2", 13, 2, 45, 600)])     # 50
    rv = R.review_payload(FLAGS, meta={}, release=(rel_cells, rel),
                          unguarded=(off_cells, off))
    by = {(r["source_concept_code"]): r for r in rv["rows"]}
    assert by["A1"]["impact"] == {"codes": 2, "codes_exact": 1, "codes_climbed": 1,
                                  "diagnoses": 40}
    assert by["A1"]["in_release"] and by["A1"]["impact_from"] == "aou_mondo"
    assert by["S1"]["impact"]["codes"] == 0
    # 600 is excluded from the release: its impact comes from guards off
    assert not by["B2"]["in_release"] and by["B2"]["impact_from"] == "aou_mondo_guards_off"
    assert by["B2"]["impact"]["diagnoses"] == 50
    assert rv["rows"][0]["source_concept_code"] in ("B2", "B3")    # impact x score first
    R.assert_review_safe(rv)
    no_off = R.review_payload(FLAGS, meta={}, release=(rel_cells, rel))
    assert {r["source_concept_code"]: r["impact"] for r in no_off["rows"]}["B2"] is None


def test_review_tripwire_rejects_a_raw_count():
    ok = {"rows": [{"impact": {"codes": 2, "codes_exact": 2, "codes_climbed": 0,
                               "diagnoses": 40}}]}
    R.assert_review_safe(ok)
    for bad in ({"codes": 2, "codes_exact": 2, "codes_climbed": 0, "diagnoses": 37},
                {"codes": 2, "codes_exact": 2, "codes_climbed": 0, "diagnoses": 10},
                {"codes": 1, "diagnoses": 10, "persons": 3}):
        with pytest.raises(AssertionError):
            R.assert_review_safe({"rows": [{"impact": bad}]})


def test_review_rows_carry_no_concept_names():
    rv = R.review_payload(FLAGS.assign(standard_concept_name="licensed text"), meta={})
    assert all("standard_concept_name" not in r for r in rv["rows"])


def test_rows_list_the_terms_behind_their_score():
    f = FLAGS.assign(unrelated_terms=["MONDO:7 MONDO:8", "", None, "MONDO:9"],
                     unrelated_labels=["seven | eight", "", None, "nine"])
    by = {r["source_concept_code"]: r for r in R.review_payload(f, meta={})["rows"]}
    assert by["A1"]["unrelated"] == [["MONDO:7", "seven"], ["MONDO:8", "eight"]]
    assert by["S1"]["unrelated"] == [] and by["B2"]["unrelated"] == []
    assert by["B3"]["unrelated"] == [["MONDO:9", "nine"]]


def test_concept_names_join_only_the_local_copy():
    f = FLAGS.assign(standard_concept_name="licensed", source_concept_name="src name")
    rv = R.review_payload(f, meta={})
    local = R.with_concept_names(rv, f)
    assert local["meta"]["local_only"] and "local_only" not in rv["meta"]
    assert all(r["standard_concept_name"] == "licensed" and
               r["source_concept_name"] == "src name" for r in local["rows"])
    assert all("standard_concept_name" not in r for r in rv["rows"])


def test_rows_outside_the_release_name_the_guard_that_removed_them():
    rel = Lad({500: {"MONDO:1"}, 501: {"MONDO:1"}}, {})
    log = pd.DataFrame([("multimap", "MONDO:2", 14, 600), ("excluded_maps_to", "MONDO:2", 13, 600),
                        ("excluded_xrefs", "MONDO:9", None, None)],
                       columns=["guard", "mondo_id", "source_concept_id", "standard_concept_id"])
    rv = R.review_payload(FLAGS, meta={}, release=(_cells([]), rel), guard_log=log)
    by = {r["source_concept_code"]: r for r in rv["rows"]}
    assert by["B3"]["removed_by"] == ["multimap"]
    assert by["B2"]["removed_by"] == ["excluded_maps_to"]
    assert "removed_by" not in by["A1"]


def test_rows_carry_their_links_own_state():
    rel = Lad({500: {"MONDO:1"}}, {}, link_flags={(500, "MONDO:1"): (12, "flag", "declared")})
    rv = R.review_payload(FLAGS, meta={}, release=(_cells([]), rel))
    by = {r["source_concept_code"]: r for r in rv["rows"]}
    assert (by["A1"]["review"], by["A1"]["link_review"]) == ("pending", "declared")
    assert by["B2"]["link_review"] is None
