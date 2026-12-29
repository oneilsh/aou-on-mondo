"""Label sizing (`aou_mondo.labels`): the SQL, run in DuckDB, against the pandas reference,
on synthetic condition rows (tests/synthetic.py), and the summary's disclosure rules."""
import pandas as pd
import pytest

import synthetic as W
from aou_mondo import labels as L
from aou_mondo.build import GUARDS_OFF, build_mapping
from aou_mondo.hpo import xrefs_to_sssom
from aou_mondo.ladder import COUNT_SPACES

duckdb = pytest.importorskip("duckdb")
from duck import DuckLabels, conditions  # noqa: E402

I_OTHER = 9100


def _build_fn(rungs, guards):
    return build_mapping(W.mondo(), W.vocab(), rungs=rungs, guards=guards,
                         hpo_sssom=xrefs_to_sssom(W.HPO_OBO))


def _ladders(names=L.DEFAULT_CONFIGS):
    # guards off in the synthetic world, as the counting tests use it
    import aou_mondo.labels as LL
    cfgs = LL.sizing_configs()
    return [_build_fn(cfgs[n][0], GUARDS_OFF).ladder for n in names]


ROWS = [
    (1, W.I_O903, W.C_PPCM), (1, W.I_O903, W.C_PREG), (2, W.I_O903, W.C_PPCM),
    (3, W.I_A213, W.C_GI),                    # tularemia's own ICD: source-exact
    (4, 0, W.C_GI_OTHER), (5, None, W.C_GI_OTHER),
    (6, I_OTHER, W.C_PPCM), (7, I_OTHER, W.C_GEST), (8, I_OTHER, W.C_GEST),
    (9, None, W.C_HYPOMG),                    # climbs without the HPO rung only
    (9, None, W.C_SKIN_TIE),
    (10, None, W.C_PYO), (10, None, W.C_SKIN),
    (11, None, None),
]


@pytest.fixture()
def sized():
    lads = _ladders()
    links = L.config_links(lads)
    srcmask = L.source_mask(lads)
    targets = {f"MONDO:{t:07d}" for t in links["target"]}
    clo = L.closure_pairs(targets, W.mondo().parent_adj)
    cond = conditions(ROWS)
    d = DuckLabels(condition_occurrence=cond)
    d.load_labels(links, clo, len(lads))
    got = L.tidy(d.run(L.label_sql(srcmask)))
    ref = L.reference_rows(cond, links, clo, len(lads), srcmask)
    yield got, ref, lads, links
    d.close()


def test_configs_get_the_rungs_and_the_right_build():
    lads = L.config_ladders(L.DEFAULT_CONFIGS, _build_fn)
    assert [l.rungs for l in lads] == [COUNT_SPACES[n] for n in L.DEFAULT_CONFIGS]
    # the HPO-claimed code climbs only in the ladders without the HPO rung
    assert W.C_HYPOMG in lads[0].climbed and W.C_HYPOMG not in lads[1].climbed
    assert L.source_mask(lads) == 0b1100


def test_links_carry_a_config_mask():
    links = L.config_links(_ladders())
    src = links[links["step"] == 1]
    assert set(src["mask"]) == {0b1100}       # source links: the source_climb configs
    hypo = links[links["concept_id"] == W.C_HYPOMG]
    assert set(hypo["mask"]) == {0b0101}      # climbs in era and source_climb only
    assert set(links["mask"]) <= set(range(1, 16))


def test_sql_matches_the_pandas_reference(sized):
    got, ref, *_ = sized
    pd.testing.assert_frame_equal(got, ref, check_dtype=False)


def test_source_exact_and_hpo_move_labels_as_designed(sized):
    got, _ref, lads, *_ = sized
    selfrows = got[got["kind"] == "self"]

    def labelled(cfg, term):
        r = selfrows[(selfrows["a"] == cfg) & (selfrows["b"] == L._num(term))]
        return 0 if r.empty else int(r["n"].iloc[0])
    # A21.3 is tularemia's own xref: the source configs label tularemia by source
    assert labelled(2, W.TUL) >= 1 and labelled(3, W.TUL) >= 1
    # skin disorder: person 10 by its exact code in every config; person 9 by climbing
    # from the hypomagnesemia code only without the HPO rung (person 9's tie code
    # reduces to pyoderma, the most specific tied term)
    assert labelled(0, W.SKIN) == labelled(2, W.SKIN) == 2
    assert labelled(1, W.SKIN) == labelled(3, W.SKIN) == 1
    # every coded person but 11 (no codes at all) has a label pattern
    pat = got[got["kind"] == "pat"]
    assert int(pat["n"].sum()) == 10


def test_node_support_counts_descendants(sized):
    got, *_ = sized
    node = got[(got["kind"] == "node") & (got["a"] == 0)]
    selfn = got[(got["kind"] == "self") & (got["a"] == 0)]
    root = node[node["b"] == L._num(W.ROOT)]
    # the root's support is every person with any label in that config
    pat = got[got["kind"] == "pat"]
    assert int(root["n"].iloc[0]) == int(pat.loc[L._bit(pat["a"], 0), "n"].sum())
    # a node's support is at least its own labels
    m = node.merge(selfn, on="b", suffixes=("", "_self"))
    assert (m["n"] >= m["n_self"]).all() and (m["n2"] <= m["n"]).all()


def test_summary_counts_nodes_and_floors_persons(sized):
    got, *_ = sized
    s = L.summarize(got, L.DEFAULT_CONFIGS, thresholds=(1, 2))
    era = s["per_config"]["era"]
    assert era["by_threshold"]["1"]["nodes_supported"] >= \
        era["by_threshold"]["2"]["nodes_supported"]
    assert set(s["pairs"]) == {f"{a} vs {b}" for i, a in enumerate(L.DEFAULT_CONFIGS)
                               for b in L.DEFAULT_CONFIGS[i + 1:]}
    safe = L.summary_safe(s)
    # every person figure is tiny here, so every one is floored
    assert safe["persons_coded"] == "≤20"
    assert safe["per_config"]["era"]["persons_labelled"] == "≤20"
    # counts of nodes are not person counts and stay exact
    assert isinstance(safe["per_config"]["era"]["by_threshold"]["1"]["nodes_supported"], int)


def test_packing_round_trips():
    links = pd.DataFrame({"concept_id": [2_000_000_123, 5], "target": [16_777_215, 1],
                          "step": [4, 1], "mask": [15, 1]})
    for k, (c, t, st, m) in zip(L.pack_config_links(links), links.values):
        assert k // 1073741824 == c and (k // 64) % 16777216 == t
        assert (k // 16) % 4 + 1 == st and k % 16 == m
    with pytest.raises(ValueError):
        L.pack_config_links(links.assign(mask=0))
    clo = pd.DataFrame({"term": [4995], "anc": [700096]})
    x = L.pack_closure(clo)[0]
    assert x // 16777216 == 4995 and x % 16777216 == 700096


def test_script_end_to_end_writes_a_safe_summary(monkeypatch, tmp_path, capsys):
    import importlib.util
    import json
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "scripts" / "label_sizing.py"
    spec = importlib.util.spec_from_file_location("label_sizing_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cond = conditions(ROWS)
    used = {"condition_occurrence": set(cond["condition_concept_id"].dropna().astype(int))}
    monkeypatch.setattr(mod, "make_vocab", lambda *a: W.vocab(used_concepts=used))
    monkeypatch.setattr(mod, "make_backend",
                        lambda *a, **k: DuckLabels(condition_occurrence=cond))
    monkeypatch.setattr(mod, "load_mondo", lambda *a, **k: W.mondo())
    import aou_mondo.hpo
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_obo", lambda *a, **k: W.HPO_OBO)
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_snomed_sssom", lambda *a, **k:
                        aou_mondo.hpo.parse_commons_sssom(W.HPO_COMMONS_SSSOM))
    assert mod.main(["--out", str(tmp_path), "--thresholds", "1,2"]) == 0
    s = json.loads((tmp_path / "label_sizing_summary.json").read_text())
    assert s["configs"] == list(L.DEFAULT_CONFIGS) and s["persons_coded"] == "≤20"
    assert (tmp_path / "label_sizing_nodes.tsv").exists()
    out = capsys.readouterr().out
    assert "era vs era_hpo" in out and "≤20" in out


def test_trial_scales_the_thresholds():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "scripts" / "label_sizing.py"
    spec = importlib.util.spec_from_file_location("label_sizing_script2", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.scaled_thresholds([100, 150], 10) == [10, 15]
    assert mod.scaled_thresholds([100], 0) == [100]
    assert mod.scaled_thresholds([5], 1) == [1]


def test_hpo_claims_list_the_climbs_the_hpo_rung_removes():
    cfgs = L.sizing_configs()
    plain = _build_fn(cfgs["source_climb"][0], GUARDS_OFF)
    hpo = _build_fn(cfgs["source_climb_hpo"][0], GUARDS_OFF)
    claims = L.hpo_claim_rows(plain.ladder, hpo.ladder, W.mondo().child_adj)
    assert list(claims["concept_id"]) == [W.C_HYPOMG]
    r = claims.iloc[0]
    assert r["hp_ids"] == "HP:0002917" and r["mondo_id"] == W.SKIN
    assert r["climb_level"] == 1 and bool(r["mondo_internal"]) is True   # skin > pyoderma
    s = L.hpo_claim_summary(claims)
    assert s["codes"] == 1 and s["codes_by_climb_level"] == {"1": 1}
    assert s["pairs_by_level_and_target"] == {"level 1 -> grouping term": 1}


def test_hpo_claims_script_end_to_end(monkeypatch, tmp_path, capsys):
    import importlib.util
    import json
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "scripts" / "hpo_claims.py"
    spec = importlib.util.spec_from_file_location("hpo_claims_script", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cond = conditions(ROWS)
    used = {"condition_occurrence": set(cond["condition_concept_id"].dropna().astype(int))}
    monkeypatch.setattr(mod, "make_vocab", lambda *a: W.vocab(used_concepts=used))
    monkeypatch.setattr(mod, "load_mondo", lambda *a, **k: W.mondo())
    import aou_mondo.hpo
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_obo", lambda *a, **k: W.HPO_OBO)
    monkeypatch.setattr(aou_mondo.hpo, "load_hpo_snomed_sssom", lambda *a, **k:
                        aou_mondo.hpo.parse_commons_sssom(W.HPO_COMMONS_SSSOM))
    assert mod.main(["--out", str(tmp_path), "--nodes", W.SKIN]) == 0
    s = json.loads((tmp_path / "hpo_claims_summary.json").read_text())
    assert s["codes"] == 1
    out = capsys.readouterr().out
    assert "[claim]" in out and "Hypomagnesemia" in out
