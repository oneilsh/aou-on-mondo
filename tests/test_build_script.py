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
    import aou_mondo.hpo
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_obo", lambda *a, **k: W.HPO_OBO)
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_snomed_sssom", lambda *a, **k:
                        aou_mondo.hpo.parse_commons_sssom(W.HPO_COMMONS_SSSOM))
    return mod


def test_compare_guards_writes_every_setting_and_attributes_changes(monkeypatch, tmp_path,
                                                                     capsys):
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--compare-guards",
                     "--hierarchy-min-unrelated", "3"]) == 0
    labels = ("guards_off", "only_excluded_xrefs", "only_hierarchy_drop",
              "only_excluded_maps_to", "only_multimap", "only_subtype_capture",
              "only_most_specific", "guards_v2_equivalent", "guards_v3_equivalent",
              "guards_v4_equivalent", "guards_v5_equivalent", "guards_on")
    for label in labels:
        assert (tmp_path / label / "ladder_standard.tsv").exists()
        assert (tmp_path / label / "flags.tsv").exists()
        assert json.loads((tmp_path / label / "identity.json").read_text())
    cmp = json.loads((tmp_path / "guard_comparison.json").read_text())
    assert set(cmp) == set(labels[1:]) | {"guards_on_vs_guards_v2_equivalent",
                                           "guards_on_vs_guards_v3_equivalent",
                                           "guards_on_vs_guards_v4_equivalent",
                                           "guards_on_vs_guards_v5_equivalent"}
    assert set(cmp["only_multimap"]["changed_codes"]) == {str(W.C_PREG), str(W.C_GEST)}
    assert cmp["guards_v2_equivalent"]["lost"] == 6
    assert cmp["guards_on"]["lost"] == 4           # the GI capture is flagged, not dropped
    assert cmp["guards_on_vs_guards_v2_equivalent"]["gained"] == 2
    log = (tmp_path / "guards_v2_equivalent" / "guard_log.tsv").read_text()
    assert "tularemia" in log and "concept 5000" in log
    flags = (tmp_path / "guards_on" / "flags.tsv").read_text()
    assert "tularemia" in flags and "pending" in flags
    out = capsys.readouterr().out
    assert "[compare] only_hierarchy_drop" in out
    assert "[flag] pending MONDO:0000020 tularemia" in out


def test_runner_config_sets_options_and_the_command_line_wins(monkeypatch, tmp_path):
    mod = _script(monkeypatch)
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"entrypoint: python3 scripts/build_mapping.py\nout_dir: {tmp_path}/o\n"
                   "experiment: 2026-12-14-x\ncompare_guards: true\nhpo_first_only: false\n"
                   "space: era\nhierarchy_min_unrelated: 3\nseed: 42\nhpo_source: obo\n"
                   "sssom: true\nrelease_tag: t1\n")
    argv = mod.config_argv(cfg)
    assert argv == ["--out", f"{tmp_path}/o", "--space", "era", "--hpo-source", "obo",
                    "--hierarchy-min-unrelated", "3", "--compare-guards", "--sssom",
                    "--release-tag", "t1"]
    assert mod.main(["--config", str(cfg), "--space", "source_climb"]) == 0
    ident = json.loads((tmp_path / "o" / "guards_on" / "identity.json").read_text())
    assert ident["rungs"] == ["source_exact", "standard_exact", "climb"]   # CLI won


def test_every_committed_experiment_config_resolves(tmp_path):
    """Each experiments/<YYYY-MM-DD-slug>/ has a README with a status and a config whose
    entrypoint script exists and whose keys the script understands."""
    import yaml
    from utilities.config import effective_config, read_frontmatter
    root = Path(__file__).resolve().parent.parent
    exps = [p for p in (root / "experiments").iterdir()
            if p.is_dir() and p.name[:4].isdigit()]
    assert exps
    for d in exps:
        assert read_frontmatter(d / "README.md")["status"] in ("pending", "done",
                                                               "abandoned", "running")
        cfg = effective_config(d, root / "experiments" / "_defaults.yaml")
        assert (root / cfg["entrypoint"].split()[1]).exists()


def test_hpo_source_reaches_the_identity(monkeypatch, tmp_path):
    mod = _script(monkeypatch)
    for src, want in (("mapping_commons", "monarch-mapping-commons@0707f87 (2026-12-22)"),
                      ("obo", "hp/releases/2026-06-23")):
        assert mod.main(["--out", str(tmp_path / src), "--space", "source_climb_hpo",
                         "--hpo-source", src]) == 0
        ident = json.loads((tmp_path / src / "guards_on" / "identity.json").read_text())
        assert ident["hpo_source_version"] == want


def test_sssom_option_writes_four_files_and_reports_sizes(monkeypatch, tmp_path, capsys):
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--space", "source_climb_hpo", "--sssom",
                     "--compare-hpo-source", "--hierarchy-min-unrelated", "3"]) == 0
    d = tmp_path / "guards_on" / "sssom"
    assert sorted(p.name for p in d.iterdir()) == [
        "aou_mondo.sssom.tsv", "aou_mondo_climb.sssom.tsv",
        "aou_mondo_excluded.sssom.tsv", "aou_mondo_hpo.sssom.tsv"]
    climb = (d / "aou_mondo_climb.sssom.tsv").read_text()
    assert "SCTID:s8400 >is_a> SCTID:s5000 >standard_exact> MONDO:0000020" in climb
    assert "releases/download/unreleased/" in climb
    main = (d / "aou_mondo.sssom.tsv").read_text()
    assert "icd A21.3" in main and "concept 5000" not in main
    out = capsys.readouterr().out
    assert "[sssom] aou_mondo_climb: 2 rows" in out and "bytes gzipped" in out
    assert "[sssom] aou_mondo by rung and predicate:" in out
    assert '[sssom] aou_mondo_hpo by ladder_resolution: {"hpo": 1}' in out
    assert "[sssom] chains: 2 · ambiguous 0 · not realised 0" in out
    assert "[hpo-source] hpo_exact codes: obo 1 · mapping_commons 1" in out
    assert "[hpo-source] standard codes obo -> mapping_commons:" in out


def test_flag_neighbourhood_option_writes_the_file_and_logs_its_size(monkeypatch, tmp_path,
                                                                     capsys):
    import gzip
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--hierarchy-min-unrelated", "3",
                     "--flag-neighbourhood"]) == 0
    p = tmp_path / "guards_on" / "flag_neighbourhood.json.gz"
    nb = json.loads(gzip.decompress(p.read_bytes()))
    assert nb["identity"]["guard_version"] and nb["flags"]
    assert any(f["concept"] == W.C_GI for f in nb["flags"])
    out = capsys.readouterr().out
    assert "[neighbourhood] " in out and "gz bytes" in out
