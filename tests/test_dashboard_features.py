"""Issue #10 on the dashboard page, driven in headless Chrome by
tests/dashboard/features_harness.html against dashboard/index.html and the committed
release payloads, without review.json, as on the public site. Skipped without Chrome."""
import json

import pytest

from test_dashboard_search import CHROME, run_harness

pytestmark = pytest.mark.skipif(CHROME is None, reason="Chrome not installed")


@pytest.fixture(scope="module")
def r(tmp_path_factory):
    return run_harness(tmp_path_factory.mktemp("dash"), "features_harness.html",
                       ("index.html", "mondo_usage.json", "hpo_usage.json",
                        "flag_neighbourhood.json"))


def test_no_review_panel_without_review_json(r):
    assert r["review_btn_hidden"] is True
    assert r["flagged"] and r["drawer_has_queue_link"] is False


HOVER = "Explore the mapping neighborhood for detail on flagged sources"
KEY = ("Key: ≡ same-as · → via SNOMED · ↑ climbed. Numbers are diagnoses (participants with "
       "that code), each the middle of its 20-wide range: ≤20 = 1–20, 30 = 21–40, "
       "50 = 41–60, …")
REVIEW_STATES = ("declared", "pending", "kept", "excluded", "not reviewed yet")


def test_explore_control_sits_above_the_source_codes(r):
    e = r["explore"]
    assert e and e["text"] == "Explore mapping neighborhood"
    assert not e["sm"] and e["icon"], "the drawer's main action: full size, with its icon"
    assert e["row"].startswith("Source codes") and e["above"]
    assert r["explore_calls"] == [[r["flagged"]]]


def test_the_flag_is_an_icon_that_opens_the_neighbourhood(r):
    [head] = r["head_icon"]
    assert r["code_icons"]
    for icon in [head, *r["code_icons"]]:
        assert icon["text"] == "⚑" and icon["title"] == HOVER and icon["label"] == HOVER
        assert icon["colour"]
    assert head["opacity"] == 1
    assert r["near_opacity"] == 0.55
    want = [[r["flagged"], {"neighbourhood": True}]]
    assert r["head_icon_calls"] == want and r["code_icon_calls"] == want


def test_a_source_code_opens_the_explorer_not_a_dialog(r):
    assert r["code_calls"] == [[r["flagged"], {"code": r["code_id"]}]]
    assert r["no_dialogs"] is True


def test_the_source_code_key_is_one_short_line(r):
    assert r["key"] == KEY
    assert r["hpo_key"] == KEY.replace("↑ climbed", "↑ climbed · ◆ HPO")


def test_no_used_terms_and_no_shares_diagnoses_with(r):
    assert "Subtree roll-up" in r["rollup_text"] and "Used terms" not in r["rollup_text"]
    assert r["shares"] and "Shares diagnoses with" not in r["shares_text"]


def test_flag_words_are_short_and_carry_no_review_state(r):
    tail = "Mondo diseases filed elsewhere in Mondo."
    assert r["flag_words"] == {
        "flag": f"May be too broad: its SNOMED concept also covers 45 {tail}",
        "near": f"Possibly broad: its SNOMED concept also covers 5 {tail}"}
    assert not [w for w in REVIEW_STATES if w in r["drawer_text"].lower()]


def test_footer_names_the_sources_plainly_and_links_methods_and_files(r):
    t = r["footer_text"]
    for s in ("All of Us", "Mondo Disease Ontology", "Human Phenotype Ontology"):
        assert s in t
    assert "count space" not in t and "monarch-mapping-commons" not in t
    assert any("/releases" in h for h in r["footer_links"])
    assert any(h.rstrip("/").endswith("oneilsh/aou-on-mondo") for h in r["footer_links"])
    assert r["footer_methods"]


def test_methods_popup_opens_on_click_and_stays_inside_the_window(r):
    left, right, width = r["methods_rect"]
    assert r["methods_open"] and r["methods_visible"] and left >= 0 and right <= width


def test_methods_popup_points_to_the_mapping_explorer(r):
    assert "clicking a code opens the mapping explorer on it" in r["methods_text"]
    assert "mapping path" not in r["methods_text"]


def test_a_link_restores_the_search_expansions_selection_and_zoom(r):
    assert r["hash"].startswith("#v1=") and r["copy_btn"]
    assert all(r["link_same"].values()), {k: v for k, v in r["link_same"].items() if not v}
    assert r["drawer_open_after_link"]


def test_a_link_from_an_earlier_release_skips_missing_ids_with_a_notice(r):
    assert "earlier data release" in r["old_link_notice"]
    assert r["old_link_selected"] is None


def test_the_address_bar_follows_the_explorer(r):
    on = {"id": "MONDO:0000437", "nb": False, "ag": False, "sel": None}
    assert r["bar_open"] == on
    assert r["bar_nb"] == {**on, "nb": True}
    assert r["bar_ag"] == {**on, "nb": True, "ag": True}
    assert r["bar_sel"] == {**on, "nb": True, "ag": True, "sel": r["code_key"]}
    assert r["bar_closed"] is None


@pytest.mark.parametrize("which,key", [("code", "code_key"), ("band", "band_key")])
def test_a_link_reopens_the_explorer_on_the_selected_code(r, which, key):
    was, back = r[f"ex_{which}"], r[f"ex_{which}_back"]
    assert r[key] and was["sel"] == r[key] and was["drawn"]
    assert back == was
    assert back["open"] and back["nb"] and back["ag"] and "A source code as recorded" in back["card"]


def test_a_link_reselects_a_mondo_label_in_the_neighbourhood(r):
    assert r["mondo_key"] and r["ex_mondo"]["drawn"] and r["ex_mondo_back"] == r["ex_mondo"]


@pytest.mark.parametrize("which", ["late_label", "late_code"])
def test_a_link_restores_a_selection_behind_more_labels(r, which):
    was, back = r[f"ex_{which}"], r[f"ex_{which}_back"]
    assert r[which] and was["sel"] == r[which] and was["drawn"]
    assert back == was


def test_applying_a_link_without_the_explorer_closes_it(r):
    assert r["hash_closes"]


def test_a_link_reopens_the_neighbourhood_of_the_same_flagged_concept(r):
    assert r["ex_two"]["nb"] and r["ex_two_back"]["at"] == r["ex_two"]["at"]


def test_a_link_skips_an_explorer_label_or_box_that_is_not_there(r):
    assert r["gone_open"] is False and "not found" in r["gone_notice"]
    assert r["ex_nobox"]["open"] and r["ex_nobox"]["sel"] is None


def test_a_label_without_source_codes_offers_no_explorer(r):
    u = r["unused"]
    assert u["row"] and u["explore"] == 0 and u["button"] == 0, u


def test_a_flagged_label_without_source_codes_shows_a_flag_that_is_not_a_button(r):
    f = r["flagged_bare"]
    assert f["explore"] == 0 and f["button"] == 0, f
    assert f["flag"] == "⚑" and f["flagTag"] == "SPAN" and f["title"] == r["flagged_bare_words"]
