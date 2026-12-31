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
    assert t["ex-custom"]["text"] == "Hide custom concepts" and t["ex-custom"]["disabled"]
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
