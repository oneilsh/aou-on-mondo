"""scripts/build_usage.py end to end on the synthetic world: BigQuery swapped for DuckDB
(tests/duck.py), the Mondo and HPO downloads for synthetic stand-ins."""
import importlib.util
import json
import re
from pathlib import Path

import pandas as pd
import pytest

import synthetic as W
from aou_mondo.disclosure import assert_cells_safe

pytest.importorskip("duckdb")
from duck import DuckUsage, conditions  # noqa: E402
from test_counting import ROWS  # noqa: E402


def _script(monkeypatch, cdr_release_date=None):
    path = Path(__file__).resolve().parent.parent / "scripts" / "build_usage.py"
    spec = importlib.util.spec_from_file_location("build_usage_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cond = conditions(ROWS)
    used = {"condition_occurrence": set(cond["condition_concept_id"].dropna().astype(int))}
    monkeypatch.setattr(mod, "make_vocab", lambda *a: W.vocab(used_concepts=used,
                                                         cdr_release_date=cdr_release_date))
    monkeypatch.setattr(mod, "make_backend", lambda *a, **k: DuckUsage(
        condition_occurrence=cond, person=pd.DataFrame({"person_id": range(1, 13)}),
        concept=W.vocab_frames()[0]))
    monkeypatch.setattr(mod, "load_mondo", lambda *a, **k: W.mondo())
    import aou_mondo.hpo
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_obo", lambda *a, **k: W.HPO_OBO)
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_snomed_sssom", lambda *a, **k:
                        aou_mondo.hpo.parse_commons_sssom(W.HPO_COMMONS_SSSOM))
    return mod


def test_build_usage_writes_safe_payloads(monkeypatch, tmp_path, capsys):
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--guards", "off", "--hpo-first-only",
                     "--compare-to", "0120"]) == 0
    m = json.loads((tmp_path / "mondo_usage.json").read_text())
    h = json.loads((tmp_path / "hpo_usage.json").read_text())
    assert m["meta"]["cdr"] == h["meta"]["cdr"]
    assert re.fullmatch(r"All of Us CDR v9 \(queried \d{4}-\d{2}-\d{2}\)", m["meta"]["cdr"])
    for p in (m, h):
        assert_cells_safe(p["nodes"])
        for nd in p["nodes"]:
            for c in nd.get("source_codes") or []:
                assert c["n"] in (0, 10) or c["n"] % 20 == 10
    node = {nd["id"]: nd for nd in m["nodes"]}
    ppcm = node[W.PPCM]
    steps = {c["code"]: c["step"] for c in ppcm["source_codes"]}
    assert steps["O90.3"] == 1 and ppcm["count"] == sum(c["n"] for c in ppcm["source_codes"])
    tul = node[W.TUL]
    assert {c["step"] for c in tul["source_codes"]} == {1, 4}
    sv = m["meta"]["survey"]
    assert sv["persons_climbed"] == "≤20" and sv["persons_source_exact"] == "≤20"
    assert sv["hpo"]["drop"]["mass"] == "≤20" and sv["hpo"]["drop"]["concepts"] == 2
    assert m["meta"]["identity"]["guards"] == ["susceptibility_diseases"]
    assert {n["id"] for n in h["nodes"]} >= {"HP:0002917"}
    eq = json.loads((tmp_path / "equivalence.json").read_text())
    assert eq["ours"]["catalog_entries_by_step"] == {"1": 2, "2": 1, "4": 2}
    summary = (tmp_path / "mondo_usage_summary.md").read_text()
    assert "≤20" in summary
    out = capsys.readouterr().out
    assert "[equivalence] catalog_entries_by_step_in_payload" in out
    assert "[equivalence] persons_climbed: ours \"\u226420\"" in out   # never raw
    assert (tmp_path / "mondo_usage_nodes.tsv").exists()
    assert json.loads((tmp_path / "identity.json").read_text())["guard_version"]


def test_build_usage_counts_strategies_and_writes_the_review_queue(monkeypatch, tmp_path,
                                                                   capsys):
    mod = _script(monkeypatch, cdr_release_date="2025-02-13")
    assert mod.main(["--out", str(tmp_path), "--hpo-first-only", "--strategies",
                     "aou_mondo,aou_mondo_guards_off,aou_mondo_v2"]) == 0
    rv = json.loads((tmp_path / "review.json").read_text())
    assert rv["meta"]["cdr"] == "All of Us CDR v9 (2025-02-13)"
    for s in ("aou_mondo", "aou_mondo_guards_off", "aou_mondo_v2"):
        p = json.loads((tmp_path / s / "mondo_usage.json").read_text())
        assert_cells_safe(p["nodes"])
        assert p["meta"]["strategy"] == s
    m = json.loads((tmp_path / "aou_mondo" / "mondo_usage.json").read_text())
    tul = {nd["id"]: nd for nd in m["nodes"]}[W.TUL]
    # the term carries its flagged link; the code climbed through it inherits the flag
    assert tul["flag"] == {"n": 3, "level": "near", "review": "pending"}
    climbed = [c for c in tul["source_codes"] if c["step"] == 4]
    assert climbed and all(c["flag"] == [3, "near", "pending"] for c in climbed)
    off = json.loads((tmp_path / "aou_mondo_guards_off" / "mondo_usage.json").read_text())
    assert not any("flag" in nd for nd in off["nodes"])     # guards off: no hierarchy test
    rv = json.loads((tmp_path / "review.json").read_text())
    (row,) = rv["rows"]
    assert (row["mondo_id"], row["standard_concept_id"], row["review"]) == (W.TUL, 5000,
                                                                           "pending")
    assert row["in_release"] and row["impact_from"] == "aou_mondo"
    assert row["impact"] == {"codes": 1, "codes_exact": 0, "codes_climbed": 1,
                             "diagnoses": 10}
    st = json.loads((tmp_path / "strategies.json").read_text())
    assert set(st) == {"aou_mondo", "aou_mondo_guards_off", "aou_mondo_v2"}
    assert st["aou_mondo_guards_off"]["guards"] == ["susceptibility_diseases"]
    out = capsys.readouterr().out
    assert "[usage] CDR: All of Us CDR v9 (2025-02-13)" in out
    assert "[review] 1 flagged link rows: near/pending 1" in out
    page = (tmp_path / "review.html").read_text()
    assert '<script id="review-data" type="application/json">{' in page
    # concept names go in the workbench-only page, never in review.json
    assert '"standard_concept_name": "concept 5000"' in page
    # ... and a name for every concept the page shows (the path dialog, the drawer)
    names = json.loads(page.split('<script id="concept-names" type="application/json">')[1]
                       .split("</script>")[0])
    assert names["5000"] == "concept 5000"
    assert set(names) <= {str(i) for i in mod.payload_concept_ids(
        json.loads((tmp_path / "aou_mondo" / "mondo_usage.json").read_text()))}
    assert "[review] review.html:" in out
    assert "standard_concept_name" not in (tmp_path / "review.json").read_text()
    assert row["unrelated"] and len(row["unrelated"]) == row["n_unrelated"]
    assert '<script id="mondo-data" type="application/json">{' in page
    assert "[strategy] aou_mondo_v2:" in out


def test_focus_terms_and_the_v5_strategy(monkeypatch, tmp_path, capsys):
    """guards-v6 experiment: the v5 strategy counts beside the release, and --focus-terms
    prints a Mondo label's links, the OHDSI standard concepts it shares with other labels,
    and its published count (a sum of published cells) per strategy."""
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--hpo-first-only", "--strategies",
                     "aou_mondo,aou_mondo_v5", "--focus-terms", f"{W.PPCM},MONDO:NOPE"]) == 0
    st = json.loads((tmp_path / "strategies.json").read_text())
    assert "susceptibility_diseases" not in st["aou_mondo_v5"]["guards"]
    out = capsys.readouterr().out
    focus = [ln for ln in out.splitlines() if ln.startswith("[focus]")]
    assert any(ln.startswith(f"[focus] aou_mondo {W.PPCM} ") and "count=" in ln
               for ln in focus)
    assert any(f"[focus] aou_mondo_v5 {W.PPCM} " in ln for ln in focus)
    assert any("link ICD10CM O90.3" in ln for ln in focus)
    assert any("MONDO:NOPE" in ln and "not a disease node" in ln for ln in focus)
    # the synthetic world has no susceptibility layout: nothing returns
    assert "[returned] aou_mondo vs aou_mondo_v5: 0 Mondo labels" in out


def test_compare_to_0120_uses_the_hp_obo_xrefs(monkeypatch, tmp_path, capsys):
    mod = _script(monkeypatch)
    import aou_mondo.hpo

    def refuse(*a, **k):
        raise AssertionError("exp 0120 used the hp.obo xrefs, not the mapping commons")
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_snomed_sssom", refuse)
    assert mod.main(["--out", str(tmp_path), "--guards", "off", "--hpo-first-only",
                     "--compare-to", "0120"]) == 0
    assert "--compare-to 0120: HPO xrefs from hp.obo" in capsys.readouterr().out


def test_the_release_run_zips_exactly_the_published_payloads(monkeypatch, tmp_path, capsys):
    import zipfile
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--guards", "on"]) == 0
    assert (tmp_path / "review.html").exists()          # stays on the workbench
    with zipfile.ZipFile(tmp_path / "dashboard_payloads.zip") as z:
        # review.json is not published (issue #10): the review queue is a workbench tool
        assert sorted(z.namelist()) == ["hpo_usage.json", "mondo_usage.json"]
        assert z.read("mondo_usage.json") == (tmp_path / "mondo_usage.json").read_bytes()
    assert "[usage] dashboard_payloads.zip:" in capsys.readouterr().out
