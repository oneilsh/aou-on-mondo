"""BigQueryVocab's SQL and parameters, against a fake `google.cloud.bigquery`.

The real queries run on the AoU workbench (experiment docs); this checks they are
composed as intended: one statement each, ids as array parameters, the nearest-ancestor
window in BigQuery."""
import sys
import types

import pandas as pd
import pytest


class _Param:
    def __init__(self, name, typ, values):
        self.name, self.typ, self.values = name, typ, values


class _Client:
    def __init__(self, project=None):
        self.calls = []

    def query(self, sql, job_config=None):
        self.calls.append((sql, {p.name: p for p in job_config.query_parameters}))
        return types.SimpleNamespace(to_dataframe=lambda: pd.DataFrame(
            {"vocabulary_version": ["v5.0 TEST"]}))


@pytest.fixture
def bq(monkeypatch):
    fake = types.ModuleType("google.cloud.bigquery")
    fake.ArrayQueryParameter = _Param
    fake.QueryJobConfig = lambda query_parameters: types.SimpleNamespace(
        query_parameters=query_parameters)
    fake.Client = _Client
    cloud = types.ModuleType("google.cloud")
    cloud.bigquery = fake
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.cloud", cloud)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", fake)
    from aou_mondo.vocab import BigQueryVocab
    return BigQueryVocab("proj.cdr", billing_project="bill", client=_Client())


def test_queries_use_typed_array_parameters(bq):
    bq.concepts(["SNOMED", "ICD10CM"])
    bq.maps_to([3, 1, 3])
    sql, p = bq.client.calls[0]
    assert "`proj.cdr.concept`" in sql and p["vocabs"].typ == "STRING"
    sql, p = bq.client.calls[1]
    assert "'Maps to'" in sql and p["src"].typ == "INT64" and p["src"].values == [1, 3]


def test_nearest_ancestors_windows_in_bigquery_and_takes_a_universe(bq):
    bq.nearest_mapped_ancestors([10, 20], [5], universe=None)
    bq.nearest_mapped_ancestors([10], [], universe="condition_occurrence")
    bq.nearest_mapped_ancestors([10], [], universe=[7, 8])
    (s0, p0), (s1, _), (s2, p2) = bq.client.calls
    assert "QUALIFY" in s0 and "domain_id = 'Condition'" in s0
    assert p0["mapped"].values == [10, 20] and p0["excl"].values == [5]
    assert "`proj.cdr.condition_occurrence`" in s1
    assert p2["universe"].values == [7, 8]


def test_version_reads_the_vocabulary_table(bq):
    assert bq.version() == "v5.0 TEST"


def test_usage_runs_plain_queries_with_links_as_int_arrays(monkeypatch):
    """BigQueryUsage: no session and no table (the workbench refuses both): the links
    travel as INT64 array parameters inlined as a subquery, targets come back as ids."""
    class Client:
        def __init__(self, project=None):
            self.calls = []

        def query(self, sql, job_config=None):
            self.calls.append((sql, job_config))
            return types.SimpleNamespace(to_dataframe=lambda: pd.DataFrame(
                {"axis": ["mondo", "hpo"], "target": [1, -2], "n": [30, 10]}))

    fake = types.ModuleType("google.cloud.bigquery")
    fake.ArrayQueryParameter = _Param
    fake.QueryJobConfig = lambda **kw: types.SimpleNamespace(**kw)
    fake.Client = Client
    cloud = types.ModuleType("google.cloud")
    cloud.bigquery = fake
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.cloud", cloud)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", fake)
    from aou_mondo.counting import CELLS_SQL, HITS_SQL, LINK_COLUMNS
    from aou_mondo.vocab import BigQueryUsage
    u = BigQueryUsage("proj.cdr", "bill", client=Client())
    links = pd.DataFrame([("source", 5, "mondo", "MONDO:0000001", 1),
                          ("standard", 6, "hpo", "HP:0000002", 3)], columns=LINK_COLUMNS)
    u.load_links(links)
    u.materialize("hits", HITS_SQL)
    assert u.client.calls == []                       # nothing runs until a query
    df = u.run(CELLS_SQL)
    sql, cfg = u.client.calls[0]
    assert "TEMP TABLE" not in sql and "session" not in str(vars(cfg))
    assert "`proj.cdr.condition_occurrence`" in sql and "UNNEST(GENERATE_ARRAY" in sql
    assert "{t:" not in sql
    p = {x.name: x for x in cfg.query_parameters}
    assert p["lc"].values == [5, 6] and p["lt"].values == [1, -2] and p["ls"].values == [1, 3]
    assert list(df["target"]) == ["MONDO:0000001", "HP:0000002"]
    bad = links.assign(step=[2, 3])
    with pytest.raises(ValueError):
        u.load_links(bad)
