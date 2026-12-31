"""The dashboard's mapping explorer dialog, driven in headless Chrome by
tests/dashboard/explorer_harness.html against dashboard/index.html and the committed
release payloads. Skipped without Chrome."""
import json

import pytest

from test_dashboard_search import CHROME, run_harness

pytestmark = pytest.mark.skipif(CHROME is None, reason="Chrome not installed")


@pytest.fixture(scope="module")
def r(tmp_path_factory):
    return run_harness(tmp_path_factory.mktemp("dash"), "explorer_harness.html",
                       ("index.html", "mondo_usage.json", "hpo_usage.json",
                        "flag_neighbourhood.json"))


# Review Focus 2: the same harness, served without flag_neighbourhood.json, and with a file
# from another identity (the "_harness" key tells the harness to run only the variant checks)
@pytest.fixture(scope="module")
def missing(tmp_path_factory):
    return run_harness(tmp_path_factory.mktemp("dash"), "explorer_harness.html",
                       ("index.html", "mondo_usage.json", "hpo_usage.json"))


@pytest.fixture(scope="module")
def wrong(tmp_path_factory):
    d = tmp_path_factory.mktemp("dash")
    (d / "flag_neighbourhood.json").write_text(json.dumps(
        {"_harness": "wrong identity", "identity": {"key": "aou_mondo=0.0.0|another mapping"},
         "concepts": {}, "edges": [], "mondo": {}, "flags": {}}))
    return run_harness(d, "explorer_harness.html",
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
    assert t["ex-custom"]["text"] == "Collapse custom concepts"
    assert t["ex-nb"]["text"] == "⚑ Flag neighborhood" and not t["ex-nb"]["disabled"]
    assert t["ex-nb"]["shown"] and not t["ex-ag"]["shown"]
    assert t["ex-ag"]["text"] == "✓ Agreeing labels"
    assert r["plain"] == {"nb": False, "ag": False, "state": False}
    assert r["nb_open"] == {"ag": True, "state": True}


def test_the_state_object(r):
    assert r["state_keys"] == sorted(["id", "sel", "nb", "ag", "uAll", "aAll", "collapseCustom",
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
              "OHDSI standard concept", "custom concept", "dashed box", "≤20 means 1 to 20",
              "mostly ids of 2,000,000,000 and above",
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
    # SNOMED 230227009 is its own standard concept: a plain Maps to (dashes mean no diagnoses)
    assert e["self"] and all(x["rel"] == "OMOP Maps to" and not x["dash"] for x in e["self"])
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
    # the folded edge's hover card lists every step
    for code in ("SNOMED 300992002", f"SNOMED {f['mid']}", "SNOMED 85102008"):
        assert code in f["tip"], code


def test_the_card_chain_for_a_climbed_code(r):
    c = ok(r["p_chain"])
    assert c["found"] and c["sel"].endswith("/s725296")
    # the pinned card: beside its box, inside the stage, with the step and a link out
    assert c["beside"] and c["inStage"] and c["athena"]
    assert "ICD10CM G11.10" in c["card"] and "—" not in c["card"]
    assert "step 4" in c["card"]


def test_collapse_custom_concepts(r):
    c = ok(r["p_custom"])
    assert c["button"] == {"disabled": False, "text": "Collapse custom concepts"}
    assert c["before"] > 0 and c["beforeMax"] > 1, "some box is reached by several custom concepts"
    assert c["pressed"] == "true" and c["afterMax"] == 1 and c["bundles"] > 0 and c["drawn"] < c["before"]
    assert c["unbalanced"] == []
    assert c["allHeld"] and c["collapseHeld"], "Expand all and Collapse keep the label where it is"
    assert c["rootCount"] == c["rootBefore"], "collapsing changes no count"
    assert "hidden" not in c["head"] and c["drawn_after"] == c["before"]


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
    assert c["unrec"] > 0 and c["unrecRel"] == ["SNOMED Is a"] and c["unrecDash"]   # dotted
    assert c["unrecParent"] == ["label"]
    assert c["unrecText"] == ["SNOMED Is a · steps not recorded"]
    assert c["sel"] and c["sel"].endswith(f"/s{c['code']}") and c["drawn"] and c["inView"]
    assert "steps are not recorded" in c["card"]


def test_nih_name_lookups_are_queued(r):
    q = ok(r["p_nihq"])
    assert q["n"] > 6 and q["peak"] <= 6 and q["now"] == 0


# --- the flag neighbourhood (Task 6) ------------------------------------------------------

def test_the_neighbourhood_is_folded_by_default_and_fetched_on_first_open(r):
    f = ok(r["n_fold"])
    assert f["nb"] is False and f["g"] == 0 and f["lab"] == 0 and not f["ag"]
    assert f["fetched"] is False
    assert f["nbDisabled"] is False
    assert f["hflag"] == "⚑ 19 filed elsewhere · show"
    assert f["line"] == ["⚑ 19 filed elsewhere · show"]


def test_the_switch_draws_band_labels_and_mondo_side_and_zooms_to_them(r):
    o = ok(r["n_open"])
    assert o["pressed"] == "true" and o["nb"] is True and o["ag"]
    assert o["g"] > 0 and o["mondo"] > 0
    # 19 labels behind the flag: the largest 8 and the rest folded
    assert o["u"] == 8 and o["stubs"] == ["+ 11 more labels behind the flag · show"]
    assert o["a"] == 0
    assert o["line"] == ["⚑ 19 filed elsewhere · hide"]


def test_the_toolbar_switch_keeps_the_view(r):
    h = ok(r["n_open"])["held"]
    assert h["k1"] == h["k0"] and abs(h["dx"]) <= 1 and abs(h["dy"]) <= 1, h


def test_opening_the_neighbourhood_with_the_dialog_zooms_readably_top_aligned_on_the_flagged_concept(r):
    o = ok(r["n_open"])
    assert o["k"] >= 0.6
    assert o["anchorIn"] and 0 <= o["anchorTop"] <= 80, o["anchorTop"]


def test_ghost_is_a_edges_are_faint_and_carry_no_count(r):
    g = ok(r["n_open"])["ghost"]
    assert g
    import re
    for e in g:
        assert e["rel"] == "SNOMED Is a" and e["f"] is None
        assert e["op"] < 0.8 and e["w"] <= 1.5
        assert not re.search(r"\d diagnoses", e["title"]), e["title"]


def test_the_label_keeps_its_central_box_in_its_mondo_position(r):
    o = ok(r["n_open"])
    root = o["root"]
    assert "label" in root["cls"].split()
    assert root["rootX"] is not None and root["x"] == root["rootX"] >= root["col"]
    assert root["hdr"] == 0                       # no column headers: the hover card names the role
    assert o["rootIsA"] >= 1                      # Mondo is_a from the label to its parent
    assert root["x"] > o["bandX"]


def test_labels_behind_the_flag_carry_the_flag_glyph_and_an_orange_stripe(r):
    o = ok(r["n_open"])
    assert o["uStripe"] == ["var(--flag-declared)"] and o["uGlyph"] == ["⚑"]


def test_flows_into_other_labels_concepts_carry_their_diagnoses(r):
    x = ok(r["n_flow"])
    assert x["label"] == "spondylosis" and x["drawn"]
    assert x["sum"] > 0
    assert x["edgeF"] == x["sum"] and x["boxF"] == x["sum"]
    assert x["edgeW"] > 1.5


def test_a_band_codes_card_ends_at_its_own_label(r):
    x = ok(r["n_flow"])
    assert x["codeLinks"] == [x["sp"]]
    assert "spondylosis" in x["codeCard"] and "not to osteoarthritis" in x["codeCard"]
    assert "label" not in x["lit"] and f"nbl/{x['sp']}" in x["lit"]


def test_a_label_card_gives_the_diagnoses_by_routes_not_drawn(r):
    x = ok(r["n_flow"])
    assert x["notDrawn"] > 0
    assert f"{x['notDrawn']:,} diagnoses reach it by routes not drawn here" in x["labCard"]
    assert "—" not in x["labCard"]


def test_agreeing_labels_only_with_their_switch_left_of_the_label(r):
    a = ok(r["n_agree"])
    assert a["before"] == 0 and a["agShown"]
    assert a["after"] == 1 and a["pressed"] == "true" and a["left"]
    assert a["stripe"] == ["var(--ok)"] and a["glyph"] == ["✓"]
    assert a["isaInto"] == 1 and a["isaColour"] == ["var(--axis-mondo)"]
    assert a["off"] == 0


def test_more_than_12_labels_fold_to_8_for_each_kind(r):
    m = ok(r["n_many"])
    assert m["u"] == 8 and m["stubs"] == ["+ 10 more labels behind the flag · show"]
    assert m["a"] == 8
    assert m["stubsAg"] == ["+ 10 more labels behind the flag · show",
                            "+ 54 more agreeing labels · show"]
    assert m["uAll"] == 18 and m["allState"] is True
    assert m["stubsAfter"] == ["+ 54 more agreeing labels · show"]


def test_the_label_moves_right_when_agreeing_labels_are_on(r):
    m = ok(r["n_many"])
    assert m["rootOn"] > m["rootOff"] and m["agLeft"]
    assert m["agK"] >= 0.6


def test_the_flag_line_is_keyboard_reachable(r):
    k = ok(r["n_keys"])
    assert k["tab"] == "0" and k["role"] == "button"
    assert k["afterEnter"] is False and k["focusKept"]
    assert k["afterSpace"] is True and k["text"].endswith("· hide")


def test_several_flagged_anchors_each_open_their_own_neighbourhood(r):
    x = ok(r["n_multi"])
    assert x.get("found", True), x
    a, b = x["anchors"][0], x["anchors"][1]
    assert {d["id"] for d in x["lines"]} >= {str(a["id"]), str(b["id"])}
    for d in x["lines"]:
        n = next(v["n"] for v in x["anchors"] if str(v["id"]) == d["id"])
        assert d["text"] == f"⚑ {n} filed elsewhere · show"
    assert x["headerOpens"] == str(a["id"]) and x["bandUnder"] == f"label/a{a['id']}"
    assert x["lineOpens"] == str(b["id"]) and x["bandUnder2"] == f"label/a{b['id']}"
    assert x["drawnA"] > 0 and x["drawnB"] > 0
    assert [h["hide"] for h in x["hide"] if h["id"] == str(b["id"])] == [True]
    assert not any(h["hide"] for h in x["hide"] if h["id"] != str(b["id"]))


def test_when_the_file_lists_fewer_labels_than_the_flag_counts_the_card_says_so(r):
    x = ok(r["n_fewer"])
    assert x.get("found", True), x
    assert (f"SNOMED files {x['n']} Mondo labels beneath this concept that Mondo files elsewhere. {x['m']} of them have a concept Mondo maps to "
            "in this release and are listed") in x["card"]
    if x["m"] > 12:     # folded: only 8 drawn, and the card says so
        assert x["drawn"] == 8
        assert f'(8 drawn; "+ {x["m"] - 8} more" shows the rest)' in x["card"]
    assert "are drawn" not in x["card"]


def test_a_label_behind_the_flag_that_is_the_shared_ancestor_draws(r):
    x = ok(r["n_lca"])
    assert x.get("found", True), x
    assert x["u"] == x["lca"] and x["drawn"] and x["at"] == str(x["anchor"])
    assert x["rightOfLabel"] and not x["lcaBox"]


def test_a_flagged_concept_without_a_recorded_neighbourhood_says_so(r):
    x = ok(r["n_absent"])
    assert x.get("found", True), x
    assert "No flag neighborhood is recorded" in x["card"] and x["g"] == 0 and x["lab"] == 0 and x["boxes"] > 2


def test_no_script_errors_in_the_neighbourhood(r):
    assert r["n_errors"] == []


def _variant(v, mode, words):
    assert v["variant"] == mode
    o = ok(v["v"])
    assert all(w in o["card"] for w in words), o["card"]
    assert o["g"] == 0 and o["lab"] == 0 and o["boxes"] > 2
    assert o["closed"] == {"nb": False, "card": ""}
    assert all(w in o["again"] for w in words)
    assert o["sel"] == "label" and "osteoarthritis" in o["selCard"]
    assert o["all"] > o["boxes"]
    assert v["errors"] == []


def test_no_neighbourhood_file_shows_a_notice_and_draws_nothing(missing):
    _variant(missing, "missing", ("could not be loaded", "nothing is drawn"))


def test_a_neighbourhood_file_of_another_identity_shows_a_notice_and_draws_nothing(wrong):
    _variant(wrong, "wrong", ("another version of the mapping", "nothing is drawn"))


def test_folded_runs_keep_their_steps_per_edge_on_both_sides(r):
    d = ok(r["n_diamond"])
    import re
    steps = lambda e: int(re.search(r"(\d+) steps", e["text"]).group(1)) if "steps" in e["text"] else 1
    # X has two parents: t through A (2 steps) and M through B1, B2 (3 steps); one is the
    # tree edge, the other the cross link, each with its own count
    x = {e["p"]: e for e in d["x"] if e["rel"] == "SNOMED Is a"}
    assert set(x) == {"label/a80180", "nb/990003"}, d["x"]
    assert steps(x["label/a80180"]) == 2 and x["label/a80180"]["hops"] == "2"
    assert steps(x["nb/990003"]) == 3 and x["nb/990003"]["hops"] == "3"
    assert sum(e["cross"] for e in x.values()) == 1
    assert not d["aBox"] and not d["bBox"]
    # the diamond Y -> X and Y -> D -> X keeps both routes
    assert d["dBox"] and {e["p"] for e in d["y"] if e["rel"] == "SNOMED Is a"} == {"nb/990001", "nb/990007"}
    # each folded edge names only the concepts on its own run (its hover lists them)
    tree = next(p for p, e in x.items() if not e["cross"])
    on, off = (["SNOMED 990002"], ["SNOMED 990004", "SNOMED 990005"]) if tree == "label/a80180" \
        else (["SNOMED 990004", "SNOMED 990005"], ["SNOMED 990002"])
    v = x[tree]["via"]
    assert all(c in v for c in on) and not any(c in v for c in off), v
    # Mondo: U1 is_a G1 in 3 steps and G2 in 2; this label is_a G1 in 2 steps and G2 in 1
    u1 = {e["p"]: e for e in d["u1"] if e["rel"] == "Mondo is_a"}
    assert u1["nbm/MONDO:9900001"]["hops"] == "3" and steps(u1["nbm/MONDO:9900001"]) == 3
    assert u1["nbm/MONDO:9900002"]["hops"] == "2" and steps(u1["nbm/MONDO:9900002"]) == 2
    assert "via MONDO:9900021 › MONDO:9900022" in u1["nbm/MONDO:9900001"]["title"]
    me = {e["p"]: e["hops"] for e in d["me"] if e["rel"] == "Mondo is_a"}
    assert me == {"nbm/MONDO:9900001": "2", "nbm/MONDO:9900002": "1"}


def test_the_key_draws_mondo_is_a_solid_as_the_drawing_does(r):
    assert "dashed" not in r["key_isa_style"]


@pytest.mark.parametrize("mid", ["MONDO:0001292", "MONDO:0001864"])
def test_reset_and_collapse_custom_keep_the_open_neighbourhood(r, mid):
    x = ok(r["n_keep"])[mid]
    assert x["folded"], "the flagged concept is outside the opening view"
    for step in ("open", "reset", "hidden", "shown"):
        v = x[step]
        assert v["nb"] and v["anchor"] and v["g"] > 0, (step, v)
        assert "No flag neighborhood is recorded" not in v["card"], (step, v)


def test_no_relation_names_on_the_neighbourhoods_faint_edges(r):
    x = ok(r["n_rel"])
    assert x["rel"] is True and x["n"] > 0 and x["others"] > 0
    assert any(e["hops"] > 1 for e in x["texts"])
    for e in x["texts"]:
        assert e["text"] == (f"Is a · {e['hops']} steps" if e["hops"] > 1 else ""), e
        assert e["title"]


def test_a_label_without_source_codes_has_no_explorer(r):
    assert ok(r["n_nocode"]) == {"opened": False, "afterLink": False}


def test_a_mondo_connector_card_names_the_folded_is_a_run(r):
    d = ok(r["n_diamond"])
    # G1 is_a its parent through a folded run: the edge names the label it stands for
    assert any("MONDO:9900041" in e["via"] for e in d["g1"]), d["g1"]


# The hover card: a box's details at reading size, whatever the zoom (it names the role the
# column headers used to give).
def test_hovering_a_box_shows_its_details_in_a_card(r):
    o = ok(r["n_hover"])
    assert o["start"] is False
    for k in ("label", "anchor", "nblab", "nbmondo", "ghost", "src"):
        if k in o:
            assert o[k]["shown"] and o[k]["in"], (k, o[k])
    assert "nblab" in o, "a label behind the flag is on screen"
    assert o["label"]["text"].startswith(o["nodeLabel"]) and "Mondo label" in o["label"]["text"]
    a = o["anchor"]["text"]
    assert a.startswith(o["anchorName"]) and "Concept Mondo maps to" in a and "⚑ 19 Mondo labels filed elsewhere" in a
    assert "Behind the flag" in o["nblab"]["text"]
    assert "Source code, as recorded" in o["src"]["text"] or "Custom concept" in o["src"]["text"]
    if "nbmondo" in o:
        assert "Mondo label" in o["nbmondo"]["text"]
    if "ghost" in o:
        assert "SNOMED concept in the flag neighborhood" in o["ghost"]["text"]


def test_the_hover_card_hides_on_leave_press_and_touch(r):
    o = ok(r["n_hover"])
    assert o["left"] is False and o["touch"] is False and o["pressed"] is False


def test_hovering_an_edge_shows_its_relation_ends_and_load(r):
    o = ok(r["n_hover"])
    assert o["titles"] == 0, "no native tooltips left in the drawing"
    for k, rel in (("eMaps", "OMOP Maps to"), ("eSame", "Mondo same_as"), ("eGhost", "SNOMED Is a"),
                   ("eIsa", "Mondo is_a")):
        e = o[k]
        assert e, k
        assert e["shown"] and e["in"] and e["lit"] and e["hit"], (k, e)
        # one step reads "A → B"; a folded chain lists its nodes, each but the last ending in "→"
        assert e["text"].startswith(rel) and "→" in e["text"], (k, e["text"])
    assert "diagnoses" in o["eMaps"]["text"]
    # Mondo states same_as from the label: the card reads label → concept
    assert o["eSame"]["text"].split(" → ")[1].startswith("SNOMED "), o["eSame"]["text"]
    assert "no diagnoses reach" in o["eGhost"]["text"]


def test_one_code_with_1_to_20_diagnoses_reads_le_20_and_totals_keep_the_star(r):
    f = ok(r["n_hover"])["fmt"]
    assert f["box"] == "≤20" and f["one"] == "≤20"
    assert f["total"] == "350*" and f["plain"] == "30"
    assert f["drawn"] is False


def test_dashed_edges_carry_no_diagnoses_and_their_boxes_are_solid(r):
    o = ok(r["n_open"])
    assert o["ghost"] and all(e["dash"] for e in o["ghost"])
    assert all(d for d in o["sameZero"]) and not any(o["sameFlow"])
    assert o["flowDashed"] == 0, "no edge that carries diagnoses is dashed (a dotted climb aside)"
    assert o["ghostBoxDash"] and all(d in ("none", "") for d in o["ghostBoxDash"]), o["ghostBoxDash"]


def test_a_folded_chain_shows_a_pill_and_its_card_lists_the_chain(r):
    f = ok(r["n_hover"]).get("fold")
    assert f, "a folded chain is on screen"
    assert f["pill"] and f["pillText"].endswith(f"{f['via'] + 1} steps")
    # a list read top to bottom: an arrow after every node but the last, no up arrows
    assert f["arrows"] == f["via"] + 1 and not f["ups"], f
    assert f["text"].startswith(f"{f['rel']} · {f['via'] + 1} steps")


def test_connecting_mondo_labels_show_their_id_and_what_is_mapped_to_them(r):
    o = ok(r["n_hover"])
    assert o["mondoSubs"] and all(s.startswith("MONDO:") for s in o["mondoSubs"]), o["mondoSubs"]
    assert o["mondoId"] in o["mondoTip"] and "mapped to this label itself" in o["mondoTip"]


def test_a_selection_dims_dashed_and_zero_edges_too(r):
    o = ok(r["n_hover"])
    assert o["dimGhost"] > 0
    assert o["dimmed"] and max(o["dimmed"]) <= 0.25, sorted(set(o["dimmed"]))
