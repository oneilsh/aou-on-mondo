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


def test_usage_session_loads_links_in_chunks_and_names_tables(monkeypatch):
    """BigQueryUsage: one session for every statement, temp tables unqualified, CDR
    tables qualified, links inserted in parameterized chunks (no named dataset)."""
    class Client:
        def __init__(self, project=None):
            self.calls = []

        def query(self, sql, job_config=None):
            self.calls.append((sql, job_config))
            return types.SimpleNamespace(
                result=lambda: None, to_dataframe=lambda: pd.DataFrame({"n": [1]}),
                session_info=types.SimpleNamespace(session_id="sess-1"))

    fake = types.ModuleType("google.cloud.bigquery")
    fake.ArrayQueryParameter = _Param
    fake.ConnectionProperty = lambda k, v: (k, v)
    fake.QueryJobConfig = lambda **kw: types.SimpleNamespace(**kw)
    fake.Client = Client
    cloud = types.ModuleType("google.cloud")
    cloud.bigquery = fake
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.cloud", cloud)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", fake)
    from aou_mondo.counting import HITS_SQL, LINK_COLUMNS
    from aou_mondo.vocab import BigQueryUsage
    u = BigQueryUsage("proj.cdr", "bill", client=Client(), chunk=2)
    assert u.client.calls[0][1].create_session is True and u.session_id == "sess-1"
    links = pd.DataFrame([("source", 1, "mondo", "M:1", 1), ("standard", 2, "mondo", "M:1", 2),
                          ("standard", 3, "hpo", "HP:1", 3)], columns=LINK_COLUMNS)
    u.load_links(links)
    u.materialize("hits", HITS_SQL)
    calls = u.client.calls[1:]
    assert "CREATE OR REPLACE TEMP TABLE links" in calls[0][0]
    inserts = [c for c in calls if "INSERT INTO links" in c[0]]
    assert len(inserts) == 2                                     # 3 rows, chunks of 2
    params = {p.name: p for p in inserts[1][1].query_parameters}
    assert params["c"].values == [3] and params["t"].values == ["HP:1"]
    # hits is never a table (the workbench refuses copying CDR rows): it is inlined
    assert not any("TEMP TABLE hits" in c[0] for c in u.client.calls)
    u.run("SELECT COUNT(*) AS n FROM {t:hits}")
    sql = u.client.calls[-1][0]
    assert "FROM (" in sql and "`proj.cdr.condition_occurrence`" in sql
    assert " links l" in sql and "{t:" not in sql
    calls = u.client.calls[1:]
    assert all(c[1].connection_properties == [("session_id", "sess-1")] for c in calls)
