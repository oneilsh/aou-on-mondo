"""Counting diagnoses on the ladder (`aou_mondo.counting`): the SQL, run in DuckDB, against
the pandas reference, on synthetic condition rows (tests/synthetic.py)."""
import pandas as pd
import pytest

import synthetic as W
from aou_mondo import counting as K
from aou_mondo.build import GUARDS_OFF, build_mapping
from aou_mondo.hpo import xrefs_to_sssom
from aou_mondo.ladder import COUNT_SPACES

duckdb = pytest.importorskip("duckdb")
from duck import DuckUsage, conditions  # noqa: E402

I_OTHER = 9100        # an ICD code that is no Mondo xref
C_UNMAPPED = 99999    # a standard concept no rung reaches


def _ladder():
    return build_mapping(W.mondo(), W.vocab(), guards=GUARDS_OFF,
                         rungs=COUNT_SPACES["source_climb_hpo"],
                         hpo_sssom=xrefs_to_sssom(W.HPO_OBO)).ladder


ROWS = [
    # source-exact: O90.3 is peripartum CM's own xref (its decomposition to PREG ignored)
    (1, W.I_O903, W.C_PPCM), (1, W.I_O903, W.C_PREG), (2, W.I_O903, W.C_PPCM),
    # A21.3 is tularemia's xref: source-exact, whatever it maps to
    (3, W.I_A213, W.C_GI),
    # no source concept: the origin is the standard concept, which climbs (GI other -> TUL)
    (4, 0, W.C_GI_OTHER), (5, None, W.C_GI_OTHER),
    # a non-xref ICD code: standard-exact on some rows, climbed on others
    (6, I_OTHER, W.C_PPCM), (7, I_OTHER, W.C_GEST), (7, I_OTHER, W.C_PPCM),
    (8, I_OTHER, W.C_GEST),
    # the HPO rung: hypomagnesemia's SNOMED code
    (9, None, W.C_HYPOMG),
    # nothing reaches these
    (10, I_OTHER, C_UNMAPPED), (11, None, None),
]


@pytest.fixture()
def counted():
    """`parse_counts` of `COUNT_SQL` in DuckDB, and the pandas reference, on `ROWS`."""
    cond = conditions(ROWS)
    d = DuckUsage(condition_occurrence=cond, person=pd.DataFrame({"person_id": range(1, 13)}))
    links = K.link_rows(_ladder())
    enc, target_of = K.encode_links(links)
    d.load_links(enc)
    got = K.parse_counts(K.decode_targets(d.run(K.count_sql()), target_of))
    total = int(d.run(K.TOTAL_SQL)["n"].iloc[0])
    yield got, K.reference_counts(cond, links), total, d
    d.close()


def _sorted(df, cols):
    return df[cols].sort_values(cols).reset_index(drop=True)


def test_link_rows_follow_the_ladder_and_its_precedence():
    links = K.link_rows(_ladder())
    by = {(k, c): (a, t, s) for k, c, a, t, s in links.itertuples(index=False)}
    assert by[("source", W.I_O903)] == ("mondo", W.PPCM, 1)
    assert by[("standard", W.C_HYPOMG)] == ("hpo", "HP:0002917", 3)
    assert by[("standard", W.C_GI_OTHER)] == ("mondo", W.TUL, 4)
    # an exact concept never appears as climbed
    assert not ((links["key_kind"] == "standard") & (links["concept_id"] == W.C_PPCM)
                & (links["step"] != 2)).any()


def test_encode_links_round_trips_and_rejects_inconsistent_rows():
    links = K.link_rows(_ladder())
    enc, target_of = K.encode_links(links)
    back = K.decode_targets(enc.assign(axis=links["axis"].values), target_of)
    assert list(back["target"]) == list(links["target"])
    with pytest.raises(ValueError):
        K.encode_links(links.assign(step=2))


def test_count_sql_equals_the_reference(counted):
    got, ref, _total, _d = counted
    cols = ["axis", "target", "origin", "step", "n", "std", "n_std"]
    pd.testing.assert_frame_equal(_sorted(got["cells"], cols), _sorted(ref["cells"], cols),
                                  check_dtype=False)
    for k in ("persons_by_step", "persons_by_axis", "persons_rolled_up_only",
              "persons_coded"):
        assert got[k] == ref[k], k
    assert sorted(got["unmatched_sources"], key=lambda x: (x is None, x)) == \
        ref["unmatched_sources"]
    pd.testing.assert_frame_equal(_sorted(got["persons_by_std"], ["std", "np"]),
                                  _sorted(ref["persons_by_std"], ["std", "np"]),
                                  check_dtype=False)
    pd.testing.assert_frame_equal(_sorted(got["hpo_std"], ["target", "k_std"]),
                                  _sorted(ref["hpo_std"], ["target", "k_std"]),
                                  check_dtype=False)


def test_cells_follow_the_rules(counted):
    got, _ref, _total, _d = counted
    cell = {(r.target, r.origin): r for r in got["cells"].itertuples(index=False)}
    # source-exact: 2 persons, step 1; the decomposition row adds nobody
    assert (cell[(W.PPCM, W.I_O903)].step, cell[(W.PPCM, W.I_O903)].n) == (1, 2)
    # mixed code: lowest step wins; std is the exact concept; persons 6, 7 (and 8 climbed)
    mixed = cell[(W.PPCM, I_OTHER)]
    assert (mixed.step, mixed.n, mixed.std, mixed.n_std) == (2, 3, W.C_PPCM, 1)
    # no source concept: the standard concept is the origin
    assert (cell[(W.TUL, W.C_GI_OTHER)].step, cell[(W.TUL, W.C_GI_OTHER)].n) == (4, 2)
    assert cell[("HP:0002917", W.C_HYPOMG)].axis == "hpo"


def test_cohort_figures(counted):
    got, _ref, total, _d = counted
    assert total == 12
    assert got["persons_coded"] == 10          # person 11 has no concept at all
    # I_OTHER's step is 2 for PPCM but 4 for PREE (GEST climbs to the PPCM/PREE tie), so
    # persons 7 and 8 reach PREE only by climbing; persons 4 and 5 reach tularemia so.
    assert got["persons_rolled_up_only"] == 4
    assert got["persons_by_step"][("mondo", 1)] == 3
    assert got["persons_by_step"][("hpo", 3)] == 1
    # one unresolved source code (person 10's)
    assert got["unmatched_sources"] == [I_OTHER]


def test_sample_clause_filters_persons(counted):
    _got, _ref, _total, d = counted
    assert K.sample_clause(None) == "" and "{sample}" not in K.count_sql(5)
    with pytest.raises(ValueError):
        K.sample_clause(100)
    full = d.run(K.count_sql())
    half = d.run(K.count_sql(5))      # person ids 1-4 of 1-12
    n = lambda df: int(df.loc[df["kind"] == "coded", "n"].sum())  # noqa: E731
    assert 0 < n(half) < n(full)


def test_source_catalog_publishes_cells_and_provenance(counted):
    cells = counted[0]["cells"]
    lad = _ladder()
    ident = {int(c): (v, k) for c, v, k in W.vocab().identities(
        set(cells["origin"]) | set(cells["std"].dropna())).itertuples(index=False)}
    from aou_mondo.usage import build_climb_paths
    rows, isa = W.vocab().climb_structure(K.climb_path_pairs(lad))
    paths = build_climb_paths(K.climb_path_pairs(lad), rows.itertuples(index=False),
                              isa.itertuples(index=False))
    cat, concept_ids = K.source_catalog(cells[cells["axis"] == "mondo"], ident,
                                        paths_of=paths)
    recs = {(m, r["id"]): r for m, e in cat.items() for r in e["list"]}
    assert recs[(W.PPCM, W.I_O903)] == {"id": W.I_O903, "vocab": "ICD10CM",
                                        "code": "O90.3", "step": 1, "n": 10}
    gi = recs[(W.TUL, W.C_GI_OTHER)]
    assert gi["step"] == 4 and gi["path"] == [W.C_GI_OTHER, W.C_GI] and "std" not in gi
    assert {W.C_GI_OTHER, W.C_GI} <= concept_ids
