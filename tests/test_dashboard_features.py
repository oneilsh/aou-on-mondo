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
                       ("index.html", "mondo_usage.json", "hpo_usage.json"))


def test_no_review_panel_without_review_json(r):
    assert r["review_btn_hidden"] is True
    assert r["flagged"] and r["drawer_has_queue_link"] is False


def test_flags_are_explained_in_plain_language(r):
    w = r["flag_words"]
    d = w["flag_declared"]
    assert d.startswith("May be too broad") and "45" in d and "filed elsewhere in Mondo" in d
    assert "Mondo itself lists" in d and " own " not in d and "unrelated" not in d
    assert all(len(x) < 140 for x in w.values()), w
    assert "Reviewed and kept" in w["flag_kept"]
    assert w["near_pending"].startswith("Possibly broad") and "Not reviewed yet" in w["near_pending"]
    assert "May be too broad" in r["drawer_flag_text"] or "Possibly broad" in r["drawer_flag_text"]


def test_hovering_a_flag_opens_the_explainer_with_figures_and_its_count(r):
    h = r["help_hover"]
    assert h and h["visible"] and h["svgs"] == 2
    assert f"Here, {h['n']} " in h["text"]
    assert "dilated cardiomyopathy" in h["text"] and "tularemia" in h["text"]
    assert r["help_after_leave"] is True


def test_clicking_a_flag_pins_the_explainer_inside_a_narrow_window(r):
    c = r["help_click"]
    assert c["visible"] and c["left"] >= 0 and c["right"] <= c["w"]
    assert c["top"] >= 0 and c["bottom"] <= c["h"]
    assert r["help_after_esc"] is True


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


def test_a_link_restores_the_search_expansions_selection_and_zoom(r):
    assert r["hash"].startswith("#v1=") and r["copy_btn"]
    assert all(r["link_same"].values()), {k: v for k, v in r["link_same"].items() if not v}
    assert r["drawer_open_after_link"]


def test_a_link_from_an_earlier_release_skips_missing_ids_with_a_notice(r):
    assert "earlier data release" in r["old_link_notice"]
    assert r["old_link_selected"] is None
