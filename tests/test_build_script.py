"""scripts/build_mapping.py end to end on the synthetic world (BigQuery and the Mondo
download swapped for synthetic stand-ins)."""
import importlib.util
import json
from pathlib import Path

import synthetic as W


def _script(monkeypatch):
    path = Path(__file__).resolve().parent.parent / "scripts" / "build_mapping.py"
    spec = importlib.util.spec_from_file_location("build_mapping_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    import aou_mondo.vocab
    monkeypatch.setattr(aou_mondo.vocab, "BigQueryVocab", lambda *a, **k: W.vocab())
    monkeypatch.setattr(mod, "load_mondo", lambda *a, **k: W.mondo())
    return mod


def test_compare_guards_writes_every_setting_and_attributes_changes(monkeypatch, tmp_path,
                                                                     capsys):
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--compare-guards",
                     "--hierarchy-min-unrelated", "3"]) == 0
    for label in ("guards_off", "only_excluded_xrefs", "only_hierarchy", "only_multimap",
                  "guards_on"):
        assert (tmp_path / label / "ladder_standard.tsv").exists()
        assert json.loads((tmp_path / label / "identity.json").read_text())
    cmp = json.loads((tmp_path / "guard_comparison.json").read_text())
    assert set(cmp) == {"only_excluded_xrefs", "only_hierarchy", "only_multimap",
                        "guards_on"}
    assert set(cmp["only_multimap"]["changed_codes"]) == {str(W.C_PREG), str(W.C_GEST)}
    assert cmp["guards_on"]["lost"] == 6
    log = (tmp_path / "guards_on" / "guard_log.tsv").read_text()
    assert "tularemia" in log and "concept 5000" in log
    assert "[compare] only_hierarchy" in capsys.readouterr().out
