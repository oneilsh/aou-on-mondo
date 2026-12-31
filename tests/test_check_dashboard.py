"""scripts/check_dashboard_payloads.py: the disclosure check the Pages workflow runs, and
that runs locally before payloads are committed to dashboard/."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

import synthetic as W
from aou_mondo.build import Guards, build_mapping
from aou_mondo.flag_neighbourhood import dashboard_file, flag_neighbourhoods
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


def _neighbourhood() -> dict:
    """The explorer's neighbourhood file, as `dashboard_file` builds it from the synthetic
    world."""
    build = build_mapping(W.mondo(), W.vocab(), guards=Guards(hierarchy_min_unrelated=3))
    nb = flag_neighbourhoods(build, W.vocab())
    nb = {"identity": {**build.identity.as_dict(), "key": build.identity.key()}, **nb}
    return dashboard_file(nb, W.mondo())


def _write_neighbourhood(folder: Path, data: dict) -> None:
    (folder / "flag_neighbourhood.json").write_text(json.dumps(data))


def _checked(out: str) -> int:
    return int(out.split("checked ")[1].split()[0])


def test_neighbourhood_file_passes_and_counts(payloads, capsys):
    assert _check().main([str(payloads)]) == 0
    before = _checked(capsys.readouterr().out)
    _write_neighbourhood(payloads, _neighbourhood())
    assert _check().main([str(payloads), "--expect", str(before + 1)]) == 0
    out = capsys.readouterr().out
    assert _checked(out) == before + 1
    assert "flag_neighbourhood.json" in out


def _label(d: dict) -> dict:
    return next(v for f in d["flags"].values() for v in f["labels"].values() if v["groups"])


@pytest.mark.parametrize("spoil", [
    lambda d: d.update(concept_name="x"),
    lambda d: d.update(standard_concept_name="x"),
    lambda d: _label(d)["groups"][0].update(source_concept_name="x"),
    lambda d: d["identity"].update(local_only=True),
    lambda d: d.update(count=40),
    lambda d: d.update(n=40),
    lambda d: next(iter(d["flags"].values())).update(diagnoses=40),
    lambda d: _label(d)["groups"][0].update(persons=40),
    lambda d: _label(d)["groups"][0].update(n=40),
    lambda d: d["concepts"].update({"1": "a concept name, not a code"}),
    lambda d: d["mondo"].update({"40": "x"}),
    lambda d: d["identity"].pop("key"),
    lambda d: d.pop("identity"),
], ids=["concept_name", "standard_concept_name", "source_concept_name", "local_only",
        "count", "top-level n", "diagnoses", "persons", "n in a group",
        "a name as a code", "not a Mondo id", "no identity.key", "no identity"])
def test_neighbourhood_file_with_a_name_or_a_count_fails(payloads, capsys, spoil):
    data = _neighbourhood()
    spoil(data)
    _write_neighbourhood(payloads, data)
    assert _check().main([str(payloads)]) == 1
    out = capsys.readouterr().out
    assert any(line.startswith("FAIL: ") and "flag_neighbourhood.json" in line
               for line in out.splitlines())
    assert "a concept name, not a code" not in out
