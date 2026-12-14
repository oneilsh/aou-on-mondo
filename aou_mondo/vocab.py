"""OMOP vocabulary access for the mapping build: BigQuery SQL, or in-memory frames.

The build (`aou_mondo.build`) asks for four narrow vocabulary slices and never touches a
patient table except, optionally, to list the concept ids in use (ADR 2026-12-14-bigquery-and-pandas-not-spark). Two sources
implement the same methods:

- `BigQueryVocab`: SQL against a CDR dataset through `google-cloud-bigquery` (imported
  when the class is constructed, never at package import, so the package stays importable
  on Spark executors and in tests without it). Large joins and the nearest-ancestor
  window run inside BigQuery; pandas sees only the results.
- `FrameVocab`: pandas frames, for synthetic tests and for vocabulary files exported from
  Athena.

All results are vocabulary rows or concept ids: never person-level data.
"""
from __future__ import annotations

from typing import Iterable, Protocol

import pandas as pd

from aou_mondo.ladder import nearest_mapped_standard_ancestors

CONCEPT_COLUMNS = ["concept_id", "concept_name", "vocabulary_id", "domain_id",
                   "concept_code", "standard_concept"]

# Patient tables whose standard condition column can define the climb's universe.
_UNIVERSE_TABLES = {"condition_occurrence": "condition_concept_id",
                    "condition_era": "condition_concept_id"}


class VocabSource(Protocol):
    def concepts(self, vocabularies: Iterable[str]) -> pd.DataFrame:
        """`concept` rows (CONCEPT_COLUMNS) in the given vocabularies."""

    def maps_to(self, source_ids: Iterable[int]) -> pd.DataFrame:
        """'Maps to' rows (concept_id_1, concept_id_2, relationship_id) from the sources."""

    def ancestor_pairs(self, ancestor_ids: Iterable[int],
                       descendant_ids: Iterable[int]) -> pd.DataFrame:
        """Strict (separation >= 1) `concept_ancestor` pairs (ancestor_concept_id,
        descendant_concept_id) with both ends in the given sets."""

    def nearest_mapped_ancestors(self, mapped_ids: Iterable[int],
                                 exclude_ids: Iterable[int],
                                 universe=None) -> pd.DataFrame:
        """For each descendant in `universe` and not in `exclude_ids`, its ancestors in
        `mapped_ids` at the smallest separation >= 1: columns descendant_concept_id,
        ancestor_concept_id, levels. `universe` None = every standard Condition
        concept; a table name in `_UNIVERSE_TABLES` = the standard concepts used there;
        an iterable = those concept ids."""

    def version(self) -> str:
        """The OMOP vocabulary release (`vocabulary` row 'None')."""

    def identities(self, concept_ids: Iterable[int]) -> pd.DataFrame:
        """(concept_id, vocabulary_id, concept_code) for the given ids, any vocabulary
        (the dashboard payload's concept identities; never names)."""

    def climb_structure(self, pairs) -> tuple[pd.DataFrame, pd.DataFrame]:
        """The vocabulary structure for the climb chains of `pairs` (`(std, term, anc,
        levels)`, `counting.climb_path_pairs`), as the dashboard driver's
        `collect_climb_paths` gathers it: `concept_ancestor` rows
        (descendant_concept_id, ancestor_concept_id, min_levels_of_separation) from every
        node of the climb closure to every target ancestor, and the SNOMED `Is a` edges
        (concept_id_1 = child, concept_id_2 = parent) inside the closure. The closure of
        a standard concept is its ancestors closer than its farthest target."""


def closure_maxlev(pairs) -> dict:
    """{std: the largest `levels` among its climb pairs}."""
    out: dict = {}
    for std, _t, _a, lev in pairs:
        out[int(std)] = max(out.get(int(std), 0), int(lev))
    return out


# --------------------------------------------------------------------------- #
# In-memory frames                                                             #
# --------------------------------------------------------------------------- #
class FrameVocab:
    """A VocabSource over pandas frames (`concept`, `concept_relationship`,
    `concept_ancestor` with the OMOP column names)."""

    def __init__(self, concept, concept_relationship, concept_ancestor,
                 vocabulary_version="test", used_concepts=None):
        self._c = concept
        self._cr = concept_relationship
        self._ca = concept_ancestor
        self._v = vocabulary_version
        self._used = {k: {int(x) for x in v} for k, v in (used_concepts or {}).items()}

    def concepts(self, vocabularies):
        return self._c[self._c["vocabulary_id"].isin(list(vocabularies))][CONCEPT_COLUMNS]

    def maps_to(self, source_ids):
        ids = {int(x) for x in source_ids}
        cr = self._cr
        return cr[(cr["relationship_id"] == "Maps to") & cr["concept_id_1"].isin(ids)][
            ["concept_id_1", "concept_id_2", "relationship_id"]]

    def ancestor_pairs(self, ancestor_ids, descendant_ids):
        ca = self._ca
        m = (ca["min_levels_of_separation"] >= 1) \
            & ca["ancestor_concept_id"].isin({int(x) for x in ancestor_ids}) \
            & ca["descendant_concept_id"].isin({int(x) for x in descendant_ids})
        return ca[m][["ancestor_concept_id", "descendant_concept_id"]].drop_duplicates()

    def _universe(self, universe):
        if universe is None:
            c = self._c
            return set(c.loc[(c["standard_concept"] == "S")
                             & (c["domain_id"] == "Condition"), "concept_id"].astype(int))
        if isinstance(universe, str):
            return self._used[universe]
        return {int(x) for x in universe}

    def nearest_mapped_ancestors(self, mapped_ids, exclude_ids, universe=None):
        ca = self._ca
        keep = self._universe(universe) - {int(x) for x in exclude_ids}
        m = (ca["min_levels_of_separation"] >= 1) \
            & ca["ancestor_concept_id"].isin({int(x) for x in mapped_ids}) \
            & ca["descendant_concept_id"].isin(keep)
        sub = ca[m]
        near = nearest_mapped_standard_ancestors(zip(
            sub["descendant_concept_id"], sub["ancestor_concept_id"],
            sub["min_levels_of_separation"]))
        lev = {(int(d), int(a)): int(lv) for d, a, lv in zip(
            sub["descendant_concept_id"], sub["ancestor_concept_id"],
            sub["min_levels_of_separation"])}
        rows = [(d, a, lev[(d, a)]) for d, ancs in near.items() for a in ancs]
        return pd.DataFrame(rows, columns=["descendant_concept_id", "ancestor_concept_id",
                                           "levels"])

    def version(self):
        return self._v

    def identities(self, concept_ids):
        ids = {int(x) for x in concept_ids}
        c = self._c
        return c[c["concept_id"].isin(ids)][["concept_id", "vocabulary_id", "concept_code"]]

    def climb_structure(self, pairs):
        pairs = list(pairs)
        ca = self._ca
        maxlev = closure_maxlev(pairs)
        anc_ids = {int(a) for _s, _t, a, _l in pairs}
        sub = ca[ca["descendant_concept_id"].isin(set(maxlev))]
        clos = {int(a) for d, a, lv in zip(sub["descendant_concept_id"],
                                            sub["ancestor_concept_id"],
                                            sub["min_levels_of_separation"])
                if 1 <= int(lv) < maxlev[int(d)]}
        nodes = clos | set(maxlev) | anc_ids
        rows = ca[ca["descendant_concept_id"].isin(nodes)
                  & ca["ancestor_concept_id"].isin(anc_ids)][
            ["descendant_concept_id", "ancestor_concept_id", "min_levels_of_separation"]]
        cr = self._cr
        isa = cr[(cr["relationship_id"] == "Is a") & cr["concept_id_1"].isin(nodes)
                 & cr["concept_id_2"].isin(nodes)][["concept_id_1", "concept_id_2"]]
        return rows, isa


# --------------------------------------------------------------------------- #
# BigQuery                                                                     #
# --------------------------------------------------------------------------- #
class BigQueryVocab:
    """A VocabSource over a CDR dataset in BigQuery.

    `cdr_dataset` is `project.dataset` (on the AoU workbench, `os.environ["WORKSPACE_CDR"]`);
    `billing_project` defaults to `GOOGLE_PROJECT`. Id lists go in as array query
    parameters, which keeps every query a single statement with no temp tables."""

    def __init__(self, cdr_dataset: str | None = None, billing_project: str | None = None,
                 client=None):
        import os
        from google.cloud import bigquery
        self._bq = bigquery
        self.cdr = cdr_dataset or os.environ["WORKSPACE_CDR"]
        self.client = client or bigquery.Client(
            project=billing_project or os.environ.get("GOOGLE_PROJECT"))

    def _param(self, name, values):
        values = list(values)
        if values and isinstance(values[0], str):
            return self._bq.ArrayQueryParameter(name, "STRING", sorted(set(values)))
        return self._bq.ArrayQueryParameter(name, "INT64", sorted({int(x) for x in values}))

    def _query(self, sql: str, **arrays) -> pd.DataFrame:
        cfg = self._bq.QueryJobConfig(
            query_parameters=[self._param(k, v) for k, v in arrays.items()])
        return self.client.query(sql, job_config=cfg).to_dataframe()

    def concepts(self, vocabularies):
        return self._query(f"""
            SELECT {", ".join(CONCEPT_COLUMNS)}
            FROM `{self.cdr}.concept`
            WHERE vocabulary_id IN UNNEST(@vocabs)""", vocabs=list(vocabularies))

    def maps_to(self, source_ids):
        return self._query(f"""
            SELECT concept_id_1, concept_id_2, relationship_id
            FROM `{self.cdr}.concept_relationship`
            WHERE relationship_id = 'Maps to' AND concept_id_1 IN UNNEST(@src)""",
                           src=set(source_ids))

    def ancestor_pairs(self, ancestor_ids, descendant_ids):
        return self._query(f"""
            SELECT DISTINCT ancestor_concept_id, descendant_concept_id
            FROM `{self.cdr}.concept_ancestor`
            WHERE min_levels_of_separation >= 1
              AND ancestor_concept_id IN UNNEST(@anc)
              AND descendant_concept_id IN UNNEST(@desc)""",
                           anc=set(ancestor_ids), desc=set(descendant_ids))

    def _universe_sql(self, universe):
        if universe is None:
            return (f"descendant_concept_id IN (SELECT concept_id FROM `{self.cdr}.concept` "
                    f"WHERE standard_concept = 'S' AND domain_id = 'Condition')"), {}
        if isinstance(universe, str):
            col = _UNIVERSE_TABLES[universe]
            return (f"descendant_concept_id IN (SELECT DISTINCT {col} "
                    f"FROM `{self.cdr}.{universe}`)"), {}
        return "descendant_concept_id IN UNNEST(@universe)", {"universe": set(universe)}

    def nearest_mapped_ancestors(self, mapped_ids, exclude_ids, universe=None):
        where, extra = self._universe_sql(universe)
        return self._query(f"""
            SELECT descendant_concept_id, ancestor_concept_id,
                   min_levels_of_separation AS levels
            FROM `{self.cdr}.concept_ancestor`
            WHERE min_levels_of_separation >= 1
              AND ancestor_concept_id IN UNNEST(@mapped)
              AND descendant_concept_id NOT IN UNNEST(@excl)
              AND {where}
            QUALIFY min_levels_of_separation
                    = MIN(min_levels_of_separation) OVER (PARTITION BY descendant_concept_id)
            """, mapped=set(mapped_ids), excl=set(exclude_ids), **extra)

    def version(self):
        df = self._query(f"""
            SELECT vocabulary_version FROM `{self.cdr}.vocabulary`
            WHERE vocabulary_id = 'None'""")
        return str(df["vocabulary_version"].iloc[0]) if len(df) else "unknown"

    def identities(self, concept_ids):
        return self._query(f"""
            SELECT concept_id, vocabulary_id, concept_code FROM `{self.cdr}.concept`
            WHERE concept_id IN UNNEST(@ids)""", ids=set(concept_ids))

    def climb_structure(self, pairs):
        pairs = list(pairs)
        maxlev = closure_maxlev(pairs)
        anc_ids = {int(a) for _s, _t, a, _l in pairs}
        if not pairs:
            return (pd.DataFrame(columns=["descendant_concept_id", "ancestor_concept_id",
                                          "min_levels_of_separation"]),
                    pd.DataFrame(columns=["concept_id_1", "concept_id_2"]))
        stds = sorted(maxlev)
        cfg = self._bq.QueryJobConfig(query_parameters=[
            self._bq.ArrayQueryParameter("std", "INT64", stds),
            self._bq.ArrayQueryParameter("maxlev", "INT64", [maxlev[s] for s in stds])])
        clos = self.client.query(f"""
            WITH m AS (SELECT s AS std, @maxlev[OFFSET(i)] AS maxlev
                       FROM UNNEST(@std) s WITH OFFSET i)
            SELECT DISTINCT ca.ancestor_concept_id AS x
            FROM `{self.cdr}.concept_ancestor` ca JOIN m ON ca.descendant_concept_id = m.std
            WHERE ca.min_levels_of_separation >= 1
              AND ca.min_levels_of_separation < m.maxlev""", job_config=cfg).to_dataframe()
        nodes = {int(x) for x in clos["x"]} | set(maxlev) | anc_ids
        rows = self._query(f"""
            SELECT descendant_concept_id, ancestor_concept_id, min_levels_of_separation
            FROM `{self.cdr}.concept_ancestor`
            WHERE descendant_concept_id IN UNNEST(@nodes)
              AND ancestor_concept_id IN UNNEST(@anc)""", nodes=nodes, anc=anc_ids)
        isa = self._query(f"""
            SELECT concept_id_1, concept_id_2 FROM `{self.cdr}.concept_relationship`
            WHERE relationship_id = 'Is a'
              AND concept_id_1 IN UNNEST(@nodes) AND concept_id_2 IN UNNEST(@nodes)""",
                          nodes=nodes)
        return rows, isa


# --------------------------------------------------------------------------- #
# Counting on BigQuery                                                         #
# --------------------------------------------------------------------------- #
class BigQueryUsage:
    """Runs `aou_mondo.counting`'s SQL on BigQuery as plain queries.

    The AoU workbench refuses CDR access from BigQuery sessions and copies of CDR rows into
    tables (403 "does not have permission to query table", experiment
    2026-12-14-usage-port-guards-off, runs 1 and 2), while plain queries are allowed. So
    nothing is stored server-side: the link set travels with every query as three INT64
    array parameters (concept id, target, step), and `{t:links}` is an inline subquery
    over them; `materialize` keeps SQL to inline the same way. Targets are sent as
    integers (Mondo `MONDO:0001234` -> 1234, HPO `HP:0001234` -> -1234) to keep the request
    small, and mapped back in every result. Results are per-cell and per-concept counts;
    the caller publishes them only through `publish_cell` / `suppress_count`."""

    LINKS_SQL = """(SELECT CASE WHEN @ls[OFFSET(i)] = 1 THEN 'source' ELSE 'standard' END
                    AS key_kind, @lc[OFFSET(i)] AS concept_id,
                    CASE WHEN @ls[OFFSET(i)] = 3 THEN 'hpo' ELSE 'mondo' END AS axis,
                    @lt[OFFSET(i)] AS target, @ls[OFFSET(i)] AS step
                    FROM UNNEST(GENERATE_ARRAY(0, ARRAY_LENGTH(@lc) - 1)) AS i)"""

    def __init__(self, cdr_dataset: str | None = None, billing_project: str | None = None,
                 client=None):
        import os
        from google.cloud import bigquery
        self._bq = bigquery
        self.cdr = cdr_dataset or os.environ["WORKSPACE_CDR"]
        self.client = client or bigquery.Client(
            project=billing_project or os.environ.get("GOOGLE_PROJECT"))
        self._inline: dict = {}
        self._params: list = []
        self._target_of: dict = {}
        self.gb_billed = 0.0          # bytes billed by this run's counting queries, in GB
        self.n_queries = 0

    def table(self, name: str) -> str:
        from aou_mondo.counting import fill_tables
        if name == "links":
            return self.LINKS_SQL
        if name in self._inline:
            return f"({fill_tables(self._inline[name], self.table)})"
        return f"`{self.cdr}.{name}`"

    def load_links(self, links: pd.DataFrame) -> None:
        """Encode the link set as array parameters. Step fixes the key kind (1: source)
        and the axis (3: hpo), as `counting.link_rows` builds them; checked here."""
        kk = links["key_kind"] == "source"
        hp = links["axis"] == "hpo"
        st = links["step"].astype(int)
        if not ((kk == (st == 1)).all() and (hp == (st == 3)).all()):
            raise ValueError("links: step must determine key kind and axis")
        enc = []
        for t, h in zip(links["target"], hp):
            prefix, _, num = str(t).partition(":")
            if prefix not in ("MONDO", "HP") or not num.isdigit():
                raise ValueError(f"links: unexpected target id {t!r}")
            code = -int(num) if h else int(num)
            if self._target_of.setdefault(code, str(t)) != str(t):
                raise ValueError(f"links: target ids collide on {code}")
            enc.append(code)
        bq = self._bq
        self._params = [
            bq.ArrayQueryParameter("lc", "INT64", [int(x) for x in links["concept_id"]]),
            bq.ArrayQueryParameter("lt", "INT64", enc),
            bq.ArrayQueryParameter("ls", "INT64", [int(x) for x in st])]

    def run(self, sql: str, params=()) -> pd.DataFrame:
        from aou_mondo.counting import fill_tables
        text = fill_tables(sql, self.table)
        ps = list(params) + (self._params if "@lc" in text else [])
        import sys
        import time
        t0 = time.time()
        job = self.client.query(text, job_config=self._bq.QueryJobConfig(
            query_parameters=ps))
        df = job.to_dataframe()
        gb = (getattr(job, "total_bytes_billed", None) or 0) / 1e9
        self.gb_billed += gb
        sys.stderr.write(f"[bq] query {self.n_queries + 1}: {gb:.1f} GB billed, "
                         f"{time.time() - t0:.0f} s (run total {self.gb_billed:.1f} GB)\n")
        sys.stderr.flush()
        self.n_queries += 1
        if "target" in df.columns:
            df["target"] = [self._target_of[int(x)] for x in df["target"]]
        return df

    def materialize(self, name: str, sql: str) -> None:
        """Make `{t:name}` stand for `sql` in later queries (inlined, never a table)."""
        self._inline[name] = sql

    def close(self) -> None:
        pass
