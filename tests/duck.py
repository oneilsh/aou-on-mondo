"""DuckDB standing in for BigQuery: runs `aou_mondo.counting`'s SQL unchanged on synthetic
frames (a test dependency only; the package never imports duckdb)."""
import pandas as pd

from aou_mondo.counting import fill_tables


class DuckUsage:
    """The `BigQueryUsage` interface over an in-memory DuckDB database. `tables`: CDR
    tables as pandas frames (`condition_occurrence`, `person`, `concept`)."""

    def __init__(self, **tables):
        import duckdb
        self.con = duckdb.connect()
        for name, df in tables.items():
            self.con.register(f"cdr_{name}", df)

    def table(self, name):
        return name if name in ("links", "hits") else f"cdr_{name}"

    def run(self, sql, params=()):
        return self.con.execute(fill_tables(sql, self.table)).df()

    def execute(self, sql, params=()):
        self.con.execute(fill_tables(sql, self.table))

    def load_links(self, links):
        self.con.register("links_in", links)
        self.con.execute("CREATE OR REPLACE TEMP TABLE links AS SELECT * FROM links_in")

    def materialize(self, name, sql):
        self.execute(f"CREATE OR REPLACE TEMP TABLE {name} AS {sql}")

    def close(self):
        self.con.close()


def conditions(rows):
    """`(person_id, source concept, standard concept)` triples as a condition_occurrence
    frame (None for null)."""
    return pd.DataFrame(rows, columns=["person_id", "condition_source_concept_id",
                                       "condition_concept_id"]).astype(
        {"condition_source_concept_id": "Int64", "condition_concept_id": "Int64"})
