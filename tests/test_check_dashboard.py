"""scripts/check_dashboard_payloads.py: the disclosure check the Pages workflow runs, and
that runs locally before payloads are committed to dashboard/."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from test_build_usage import _script as _usage_script


def _check():
    path = Path(__file__).resolve().parent.parent / "scripts" / "check_dashboard_payloads.py"
    spec = importlib.util.spec_from_file_location("check_dashboard_payloads", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def payloads(monkeypatch, tmp_path):
    """Real-format payloads (mondo, hpo, review) from build_usage on the synthetic world,
    in a nested folder as a strategies run writes them."""
    out = tmp_path / "run"
    mod = _usage_script(monkeypatch)
    assert mod.main(["--out", str(out), "--strategies", "aou_mondo"]) == 0
    d = tmp_path / "dashboard"
    (d / "aou_mondo").mkdir(parents=True)
    for f in ("mondo_usage.json", "hpo_usage.json"):
        shutil.copy(out / "aou_mondo" / f, d / "aou_mondo" / f)
    shutil.copy(out / "review.json", d / "review.json")
    (d / "index.html").write_text("<html></html>")
    return d


def _unsafe(p: Path):
    data = json.loads(p.read_text())
    for nd in data["nodes"]:
        for c in nd.get("source_codes") or []:
            if c.get("n"):
                c["n"] = 7
                p.write_text(json.dumps(data))
                return
    raise AssertionError("no cell to make unsafe")


def test_safe_payloads_in_a_nested_folder_pass(payloads, capsys):
    assert _check().main([str(payloads)]) == 0
    out = capsys.readouterr().out
    assert "safe:" in out and "mondo_usage.json" in out and "review.json" in out


def test_a_cell_under_the_floor_fails(payloads, capsys):
    _unsafe(payloads / "aou_mondo" / "mondo_usage.json")
    assert _check().main([str(payloads)]) == 1
    assert "mondo_usage.json" in capsys.readouterr().out


def test_sample_files_are_skipped(payloads):
    p = payloads / "mondo_usage.sample.json"
    shutil.copy(payloads / "aou_mondo" / "mondo_usage.json", p)
    _unsafe(p)
    assert _check().main([str(payloads)]) == 0


def test_concept_names_fail(payloads):
    r = json.loads((payloads / "review.json").read_text())
    r["standard_concept_name"] = "x"
    (payloads / "review.json").write_text(json.dumps(r))
    assert _check().main([str(payloads)]) == 1


def test_html_other_than_index_fails(payloads):
    (payloads / "review.html").write_text("<html></html>")
    assert _check().main([str(payloads)]) == 1


def test_an_empty_folder_passes_and_says_so(tmp_path, capsys):
    assert _check().main([str(tmp_path)]) == 0
    assert "checked 0 payloads" in capsys.readouterr().out


def test_a_missing_folder_fails(tmp_path, capsys):
    assert _check().main([str(tmp_path / "typo")]) == 1
    assert "not a directory" in capsys.readouterr().out


def test_expect_fails_when_fewer_payloads_were_checked(payloads, tmp_path, capsys):
    assert _check().main([str(payloads), "--expect", "3"]) == 0
    assert _check().main([str(tmp_path / "x"), "--expect", "3"]) == 1
    (tmp_path / "empty").mkdir()
    assert _check().main([str(tmp_path / "empty"), "--expect", "3"]) == 1
    assert "expected 3" in capsys.readouterr().out


def test_trial_payloads_are_refused(payloads):
    p = payloads / "aou_mondo" / "mondo_usage.json"
    data = json.loads(p.read_text())
    data["meta"]["sample_pct"] = 5
    p.write_text(json.dumps(data))
    assert _check().main([str(payloads)]) == 1
