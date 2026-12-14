"""scripts/build_usage.py end to end on the synthetic world: BigQuery swapped for DuckDB
(tests/duck.py), the Mondo and HPO downloads for synthetic stand-ins."""
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

import synthetic as W
from aou_mondo.disclosure import assert_cells_safe

pytest.importorskip("duckdb")
from duck import DuckUsage, conditions  # noqa: E402
from test_counting import ROWS  # noqa: E402


def _script(monkeypatch):
    path = Path(__file__).resolve().parent.parent / "scripts" / "build_usage.py"
    spec = importlib.util.spec_from_file_location("build_usage_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cond = conditions(ROWS)
    used = {"condition_occurrence": set(cond["condition_concept_id"].dropna().astype(int))}
    monkeypatch.setattr(mod, "make_vocab", lambda *a: W.vocab(used_concepts=used))
    monkeypatch.setattr(mod, "make_backend", lambda *a, **k: DuckUsage(
        condition_occurrence=cond, person=pd.DataFrame({"person_id": range(1, 13)}),
        concept=W.vocab_frames()[0]))
    monkeypatch.setattr(mod, "load_mondo", lambda *a, **k: W.mondo())
    import aou_mondo.hpo
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_obo", lambda *a, **k: W.HPO_OBO)
    return mod


def test_build_usage_writes_safe_payloads(monkeypatch, tmp_path, capsys):
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--guards", "off", "--hpo-first-only",
                     "--compare-to", "0120"]) == 0
    m = json.loads((tmp_path / "mondo_usage.json").read_text())
    h = json.loads((tmp_path / "hpo_usage.json").read_text())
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
    assert m["meta"]["identity"]["guards"] == []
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
