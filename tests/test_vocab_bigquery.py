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
        params = getattr(job_config, "query_parameters", None) or []
        self.calls.append((sql, {p.name: p for p in params},
                           getattr(job_config, "dry_run", False)))
        return types.SimpleNamespace(total_bytes_processed=2_500_000_000,
                                     to_dataframe=lambda: pd.DataFrame(
                                         {"vocabulary_version": ["v5.0 TEST"]}))


@pytest.fixture
def bq(monkeypatch):
    fake = types.ModuleType("google.cloud.bigquery")
    fake.ArrayQueryParameter = _Param
    fake.QueryJobConfig = lambda query_parameters=(), **kw: types.SimpleNamespace(
        query_parameters=query_parameters, **kw)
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
    sql, p, _ = bq.client.calls[0]
    assert "`proj.cdr.concept`" in sql and p["vocabs"].typ == "STRING"
    sql, p, _ = bq.client.calls[1]
    assert "'Maps to'" in sql and p["src"].typ == "INT64" and p["src"].values == [1, 3]


def test_nearest_ancestors_windows_in_bigquery_and_takes_a_universe(bq):
    bq.nearest_mapped_ancestors([10, 20], [5], universe=None)
    bq.nearest_mapped_ancestors([10], [], universe="condition_occurrence")
    bq.nearest_mapped_ancestors([10], [], universe=[7, 8])
    (s0, p0, _), (s1, _, _), (s2, p2, _) = bq.client.calls
    assert "QUALIFY" in s0 and "domain_id = 'Condition'" in s0
    assert p0["mapped"].values == [10, 20] and p0["excl"].values == [5]
    assert "`proj.cdr.condition_occurrence`" in s1
    assert p2["universe"].values == [7, 8]


def test_version_reads_the_vocabulary_table(bq):
    assert bq.version() == "v5.0 TEST"


def _fake_bq(monkeypatch, bytes_estimate):
    class Job:
        def __init__(self, cfg):
            self.total_bytes_processed = bytes_estimate
            self.total_bytes_billed = bytes_estimate
            self.slot_millis = 7_200_000

        def to_dataframe(self):
            return pd.DataFrame({"n": [30]})

    class Client:
        def __init__(self, project=None):
            self.calls = []

        def query(self, sql, job_config=None):
            self.calls.append((sql, job_config))
            return Job(job_config)

    fake = types.ModuleType("google.cloud.bigquery")
    fake.ArrayQueryParameter = _Param
    fake.QueryJobConfig = lambda **kw: types.SimpleNamespace(**kw)
    fake.Client = Client
    cloud = types.ModuleType("google.cloud")
    cloud.bigquery = fake
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.cloud", cloud)
    monkeypatch.setitem(sys.modules, "google.cloud.bigquery", fake)
    return Client


def test_usage_runs_one_plain_query_with_links_as_int_arrays_and_guard_rails(monkeypatch):
    """BigQueryUsage: no session and no table (the workbench refuses both): the links
    travel as INT64 array parameters; each query is dry-run first, then capped and timed."""
    Client = _fake_bq(monkeypatch, 3e9)
    from aou_mondo.counting import LINK_COLUMNS, count_sql, encode_links
    from aou_mondo.vocab import BigQueryUsage
    u = BigQueryUsage("proj.cdr", "bill", client=Client(), max_gb=10, timeout_min=5)
    links = pd.DataFrame([("source", 5, "mondo", "MONDO:0000001", 1),
                          ("standard", 6, "hpo", "HP:0000002", 3)], columns=LINK_COLUMNS)
    enc, _ = encode_links(links)
    u.load_links(enc)
    assert u.client.calls == []                       # nothing runs until a query
    u.run(count_sql(), label="counts")
    (dry_sql, dry), (sql, cfg) = u.client.calls
    assert dry.dry_run and dry_sql == sql
    assert cfg.maximum_bytes_billed == 10e9 and cfg.job_timeout_ms == 300_000
    assert "TEMP TABLE" not in sql and "session" not in str(vars(cfg))
    assert "`proj.cdr.condition_occurrence`" in sql and "UNNEST(@lk)" in sql and " JOIN UNNEST" not in sql
    assert "{t:" not in sql and "{sample}" not in sql
    p = {x.name: x for x in cfg.query_parameters}
    assert p["lk"].values == [((5 << 24) + 1) * 4, ((6 << 24) + 2) * 4 + 2]
    assert u.gb_billed == 3.0 and u.slot_hours == 2.0


def test_usage_refuses_a_query_over_the_byte_cap(monkeypatch):
    Client = _fake_bq(monkeypatch, 50e9)
    from aou_mondo.vocab import BigQueryUsage
    u = BigQueryUsage("proj.cdr", "bill", client=Client(), max_gb=10)
    with pytest.raises(RuntimeError, match="over the cap"):
        u.run("SELECT 1 FROM {t:person}")
    assert len(u.client.calls) == 1                   # the dry run only


def test_packed_links_unpack_in_sql():
    """LINKS_SQL's arithmetic inverts pack_links (checked in DuckDB, whose DIV/MOD on
    non-negative integers agree with BigQuery's)."""
    duckdb = pytest.importorskip("duckdb")
    from aou_mondo.vocab import BigQueryUsage, pack_links
    enc = pd.DataFrame({"concept_id": [0, 45_000_000, 2_100_000_123],
                        "target": [1, 9_999_999, 2917], "step": [1, 4, 3]})
    ks = ", ".join(str(k) for k in pack_links(enc))
    con = duckdb.connect()
    con.execute("CREATE MACRO div(a, b) AS a // b")       # BigQuery's DIV
    sql = BigQueryUsage.LINKS_SQL.replace(
        "UNNEST(@lk) AS k", f"(SELECT UNNEST([{ks}]::BIGINT[]) AS k)")
    got = con.execute(f"SELECT * FROM {sql} ORDER BY concept_id").df()
    assert got.values.tolist() == enc.values.tolist()
    with pytest.raises(ValueError):
        pack_links(enc.assign(target=2 ** 24))



def test_condition_structure_queries_take_no_parameters_and_dry_run_first(bq, capsys):
    bq.export_concepts()
    bq.export_isa_edges()
    (s0, p0, d0), (s1, _, d1), (s2, p2, d2), (s3, _, d3) = bq.client.calls
    assert (d0, d1, d2, d3) == (True, False, True, False) and s0 == s1 and s2 == s3
    assert p0 == {} and p2 == {}
    assert "standard_concept = 'S'" in s0 and "domain_id = 'Condition'" in s0
    assert "vocabulary_id = 'SNOMED'" in s0
    assert "'Is a'" in s2 and "`proj.cdr.concept_relationship`" in s2
    assert "cr.invalid_reason IS NULL" in s2
    assert "(domain_id = 'Condition' OR vocabulary_id = 'SNOMED')" in s2
    err = capsys.readouterr().err
    assert "[vocab] export_isa_edges dry run: 2.50 GB" in err


def _answer(bq, row):
    bq.client.query = lambda sql, job_config=None: (bq.client.calls.append((sql, {}, False))
                                                    or types.SimpleNamespace(
        to_dataframe=lambda: pd.DataFrame([row])))


def test_cdr_release_date_reads_cdm_source(bq):
    import datetime
    _answer(bq, {"c": datetime.date(2025, 2, 13), "s": datetime.date(2025, 1, 1)})
    assert bq.cdr_release_date() == "2025-02-13"
    assert "`proj.cdr.cdm_source`" in bq.client.calls[-1][0]


def test_cdr_release_date_falls_back_to_the_source_release_date(bq):
    import datetime
    _answer(bq, {"c": None, "s": datetime.date(2025, 1, 31)})
    assert bq.cdr_release_date() == "2025-01-31"


def test_cdr_release_date_is_none_without_a_valid_date(bq, capsys):
    _answer(bq, {"c": None, "s": None})
    assert bq.cdr_release_date() is None
    _answer(bq, {"c": "13 Feb 2025", "s": pd.NA})
    assert bq.cdr_release_date() is None
    assert "[vocab] cdm_source: no release date" in capsys.readouterr().err


def test_cdr_release_date_is_none_when_cdm_source_fails(bq, capsys):
    def boom(sql, job_config=None):
        raise RuntimeError("Not found: Table proj.cdr.cdm_source")
    bq.client.query = boom
    assert bq.cdr_release_date() is None
    assert "[vocab] cdm_source: no release date" in capsys.readouterr().err


def test_frame_vocab_takes_a_release_date():
    import synthetic as W
    from aou_mondo.vocab import FrameVocab
    assert FrameVocab(*W.vocab_frames(), cdr_release_date="2025-02-13").cdr_release_date() \
        == "2025-02-13"
    assert W.vocab().cdr_release_date() is None
