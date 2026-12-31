"""The dashboard's mapping explorer dialog, driven in headless Chrome by
tests/dashboard/explorer_harness.html against dashboard/index.html and the committed
release payloads. Skipped without Chrome."""
import pytest

from test_dashboard_search import CHROME, run_harness

pytestmark = pytest.mark.skipif(CHROME is None, reason="Chrome not installed")


@pytest.fixture(scope="module")
def r(tmp_path_factory):
    return run_harness(tmp_path_factory.mktemp("dash"), "explorer_harness.html",
                       ("index.html", "mondo_usage.json", "hpo_usage.json"))


def test_the_drawer_opens_a_modal_dialog_for_the_label(r):
    assert r["closed_at_start"] and r["opened"] and r["modal"]
    n = r["node"]
    for s in (n["label"], "MONDO:0000437", f"{n['diagnoses']} diagnoses",
              f"{n['codes']} source codes"):
        assert s in r["head"]


def test_the_dialog_closes_on_the_close_button_and_escape(r):
    assert r["x_closes"] and r["esc_closes"] and r["cancel_closes"]
    assert r["drawer_kept"] == "MONDO:0000437"


def test_the_toolbar(r):
    t = r["tools"]
    assert all(t.values()), t
    for i in ("ex-reset", "ex-rel", "ex-key-btn", "ex-zin", "ex-zout", "ex-fit"):
        assert t[i]["shown"] and not t[i]["disabled"], i
    for i in ("ex-all", "ex-custom"):
        assert t[i]["shown"] and not t[i]["disabled"], i
    assert t["ex-custom"]["text"] == "Hide custom concepts"
    assert t["ex-nb"]["text"] == "⚑ Flag neighborhood" and t["ex-nb"]["disabled"]
    assert t["ex-nb"]["shown"] and not t["ex-ag"]["shown"]
    assert t["ex-ag"]["text"] == "✓ Agreeing labels"
    assert r["plain"] == {"nb": False, "ag": False, "state": False}
    assert r["nb_open"] == {"ag": True, "state": True}


def test_the_state_object(r):
    assert r["state_keys"] == sorted(["id", "sel", "nb", "ag", "uAll", "aAll", "hideCustom",
                                      "rel", "expanded", "showAll", "vt"])


def test_a_label_opens_centred_at_a_readable_scale(r):
    assert 0.7 <= r["open_vt"]["k"] <= 1.1
    for off in (r["open_off"], r["n_off"], r["reset"]["off"]):
        assert all(abs(d) <= 10 for d in off), off
    assert r["reset"]["card"] is False


def test_wheel_zooms_around_the_pointer_and_drag_pans(r):
    w = r["wheel"]
    assert w["after"]["k"] > w["before"]["k"]
    assert all(abs(d) < 1 for d in w["drift"])
    assert r["drag"] == [pytest.approx(80, abs=0.2), pytest.approx(-40, abs=0.2), 0]
    assert r["toolbar_drag"] == [0, 0]
    assert r["zin"] == pytest.approx(1.3, abs=0.01) and r["zout"] == pytest.approx(1, abs=0.01)


def test_fit_brings_everything_back_into_the_frame(r):
    assert r["lost"] and r["fit_inside"] and r["fit_k"] <= 1.1


def test_the_card_shows_only_for_a_selection(r):
    assert r["card_hidden_at_open"] and r["card_on_select"] and r["sel"] == "label"
    assert r["drag_keeps_sel"] and r["empty_click_clears"] and r["card_x_clears"]


def test_escape_closes_the_key_then_the_selection_then_the_dialog(r):
    assert r["key_hidden_at_open"] and r["key_opens"]
    assert r["esc"] == [{"key": False, "card": True, "dialog": True},
                        {"key": False, "card": False, "dialog": True},
                        {"key": False, "card": False, "dialog": False}]
    assert r["key_expanded_after"] == "false"
    assert r["drawer_after_esc"] == "MONDO:0000437"
    assert r["reopened_clean"] == {"key": False, "card": False}


def test_the_key_and_the_dialog_text(r):
    k = r["key_text"]
    for s in ("Mondo same_as", "OMOP Maps to", "SNOMED Is a", "Mondo is_a",
              "OHDSI standard concept", "custom concept", "dashed box", "10* means 1 to 20",
              "neighborhood"):
        assert s in k, s
    text = r["text"].lower()
    assert "—" not in text and "neighbourhood" not in text and "local" not in text
    assert not [w for w in ("declared", "pending", "kept", "excluded", "not reviewed")
                if w in text]


def test_the_agreeing_marker_colour_follows_the_theme(r):
    assert r["ok"] == {"light": "#2e7d32", "dark": "#7fd07f"}


def test_a_narrow_short_window_keeps_dialog_toolbar_and_card_inside(r):
    assert r["narrow_outside"] == [] and r["narrow_overlap"] == []
    assert r["narrow_key_inside"]


# --- the provenance drawing (Task 5) ------------------------------------------------------

def ok(x):
    assert isinstance(x, dict) and "error" not in x, x
    return x


def test_opening_view_hides_nothing_larger_than_it_shows(r):
    o = ok(r["p_open"])
    for mid, k in (("MONDO:0000190", 7), ("MONDO:0000437", 11), ("MONDO:0005178", 31)):
        v = o[mid]
        assert v["shown"] == k, (mid, v)
        assert v["maxHidden"] is None or v["maxHidden"] <= v["minShown"], (mid, v)
    assert o["MONDO:0000190"]["more"] == 0 and o["MONDO:0000190"]["all"] == 7
    assert o["MONDO:0005178"]["more"] > 0


def test_edges_point_the_way_relations_are_stated(r):
    e = ok(r["p_edges"])
    assert e["n"] > 10 and e["bad"] == []
    assert {"Mondo same_as", "OMOP Maps to", "SNOMED Is a"} <= set(e["rels"])
    # SNOMED 230227009 is its own standard concept: a dashed Maps to
    assert e["self"] and all(x["rel"] == "OMOP Maps to" and x["dash"] for x in e["self"])
    assert e["mono"], "edge width follows diagnoses"
    # arrowheads grow with the width: 7 + 1.15 * width
    for w, length in e["heads"]:
        assert length == pytest.approx(7 + 1.15 * w, abs=0.15)


def test_relation_names_are_all_on_or_all_off(r):
    e = ok(r["p_edges"])
    assert e["rl_on"]["labelled"] == e["rl_on"]["edges"] == e["n"]
    assert all(t.split(" · ")[0] in ("Mondo same_as", "OMOP Maps to", "SNOMED Is a")
               for t in e["rl_on"]["texts"])
    # off: only a folded run still reads "Is a · n steps"
    import re
    assert all(re.fullmatch(r"Is a · (\d+ steps|steps not recorded)", t) for t in e["rl_off"]), e["rl_off"]


def test_a_straight_is_a_run_folds_to_one_edge_and_the_card_lists_every_step(r):
    f = ok(r["p_fold"])
    assert f["found"] and f["text"] == "SNOMED Is a · 2 steps"
    assert f["sel"] == f["k"]
    for code in ("SNOMED 300992002", f"SNOMED {f['mid']}", "SNOMED 85102008", "cerebellar ataxia"):
        assert code in f["card"], code
    assert f["chips"] == ["SNOMED Is a →", "SNOMED Is a →", "← Mondo same_as"]


def test_the_card_chain_for_a_climbed_code(r):
    c = ok(r["p_chain"])
    assert c["found"] and c["sel"].endswith("/s725296")
    assert c["hops"] == 4
    assert c["chips"] == ["OMOP Maps to →", "SNOMED Is a →", "← Mondo same_as"]
    assert "ICD10CM G11.10" in c["card"] and "—" not in c["card"]
    assert "step 4" in c["card"]


def test_hide_custom_concepts(r):
    c = ok(r["p_custom"])
    assert c["button"] == {"disabled": False, "text": "Hide custom concepts"}
    assert c["before"] > 0 and c["drawn"] == 0 and c["pressed"] == "true"
    assert "184 custom concepts hidden (2,760)" in c["head"]
    assert c["unbalanced"] == []
    assert c["rootCount"].endswith(f" · {c['count'] - 2760:,}")
    assert "hidden" not in c["head_after"] and c["drawn_after"] == c["before"]


def test_the_label_opens_centred(r):
    for mid, off in ok(r["p_centre"]).items():
        assert all(abs(d) <= 10 for d in off), (mid, off)
    for mid, v in ok(r["p_open"]).items():
        assert all(abs(d) <= 10 for d in v["off"]), (mid, v["off"])


def test_opening_with_a_code_selects_it(r):
    c = ok(r["p_code"])
    assert c["sel"].endswith("/s725296") and c["drawn"] and c["inView"]
    assert c["routeLit"] and c["someDim"]
    assert "ICD10CM G11.10" in c["card"]
    assert c["chips"] == ["OMOP Maps to →", "SNOMED Is a →", "← Mondo same_as"]


def test_an_hpo_phenotype_and_a_source_exact_label_draw_without_the_flag_switch(r):
    o = ok(r["p_rf3"])
    h, x = o["hpo"], o["exact"]
    assert h["boxes"] > 2 and h["src"] == h["codes"] and "hpo" in h["rootCls"]
    assert "HPO cross-reference" in h["rels"]
    assert "HPO cross-reference (via the SNOMED concept)" in h["card"]
    assert x["src"] == x["codes"] >= 2 and x["rels"] == ["Mondo same_as"]
    for v in (h, x):
        assert v["nb"] is False and v["flg"] == 0


def test_a_capped_payload_list_says_so_in_the_header(r):
    c = ok(r["p_rf4"])
    assert "503 source codes (400 in this view)" in c["capped"]
    assert f"{c['diag']} diagnoses" in c["capped"]
    assert "in this view" not in c["full"]


def test_the_flagged_concept_carries_its_flag_line_and_icd_names_show(r):
    f = ok(r["p_flagline"])
    assert f["text"] == ["⚑ 18 filed elsewhere · show"]
    assert f["opacity"] == ["1"] and f["fill"] == ["var(--flag-declared)"]
    assert "NIH name of G32.81" in f["icd"]
    assert {"anchor", "isa", "src"} <= set(f["std"])


def test_focus_survives_a_redraw_and_a_release_outside_ends_the_drag(r):
    assert ok(r["p_focus"]) == {"sel": "label", "focus": "label"}
    d = ok(r["p_dragend"])
    assert d["moved"] == 0 and d["panning"] is False


def test_opening_a_folded_box_keeps_it_in_place(r):
    k = ok(r["p_keep"])
    assert k["found"] is True and k["opened"]
    assert abs(k["dx"]) < 1 and abs(k["dy"]) < 1


def test_expand_all_and_reset_view(r):
    c = ok(r["p_reset"])
    assert c["n1"] > c["n0"] and c["n2"] == c["n0"] and not c["all"]["disabled"]


def test_a_climbed_code_without_recorded_steps_still_reaches_the_label(r):
    c = ok(r["p_nullpath"])
    assert c["top"] == c["count"]            # no diagnosis missing from the boxes
    assert c["unrec"] > 0 and c["unrecRel"] == ["SNOMED Is a"] and c["unrecDash"]
    assert c["unrecParent"] == ["label"]
    assert c["unrecText"] == ["SNOMED Is a · steps not recorded"]
    assert c["sel"] and c["sel"].endswith(f"/s{c['code']}") and c["drawn"] and c["inView"]
    assert "steps are not recorded" in c["card"]


def test_nih_name_lookups_are_queued(r):
    q = ok(r["p_nihq"])
    assert q["n"] > 6 and q["peak"] <= 6 and q["now"] == 0
