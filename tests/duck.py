"""DuckDB standing in for BigQuery: runs `aou_mondo.counting`'s SQL unchanged on synthetic
frames (a test dependency only; the package never imports duckdb)."""
import pandas as pd

from aou_mondo.counting import fill_tables


class DuckUsage:
    """The `BigQueryUsage` interface over an in-memory DuckDB database. `tables`: CDR
    tables as pandas frames (`condition_occurrence`, `person`)."""

    def __init__(self, **tables):
        import duckdb
        self.con = duckdb.connect()
        for name, df in tables.items():
            self.con.register(f"cdr_{name}", df)
        self.gb_billed = self.slot_hours = 0.0

    def table(self, name):
        return "links_enc" if name == "links" else f"cdr_{name}"

    def load_links(self, encoded):
        self.con.register("links_enc", encoded)

    def run(self, sql, label="query"):
        return self.con.execute(fill_tables(sql, self.table)).df()

    def close(self):
        self.con.close()


def conditions(rows):
    """`(person_id, source concept, standard concept)` triples as a condition_occurrence
    frame (None for null)."""
    return pd.DataFrame(rows, columns=["person_id", "condition_source_concept_id",
                                       "condition_concept_id"]).astype(
        {"condition_source_concept_id": "Int64", "condition_concept_id": "Int64"})


class DuckLabels(DuckUsage):
    """The `BigQueryLabels` interface over DuckDB: the config links, the closure and the
    config ids as registered frames."""

    def table(self, name):
        return {"cfg_links": "lab_links", "closure": "lab_closure",
                "cfgs": "lab_cfgs"}.get(name, f"cdr_{name}")

    def load_labels(self, links, closure, ncfg):
        self.con.register("lab_links", links)
        self.con.register("lab_closure", closure)
        self.con.register("lab_cfgs", pd.DataFrame({"cfg": list(range(ncfg))}, dtype="int64"))
