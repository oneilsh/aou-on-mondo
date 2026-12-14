# Architecture Decision Records

Each ADR records *why* a significant design choice was made: about 200 words, numbered
`NNNN-slug.md` from 0001. Supersession is recorded, never overwritten (see
[`../META_process.md`](../META_process.md) §1).

Format skeleton:

    # NNNN — Short Title
    **Status:** Proposed | Accepted | Superseded by NNNN
    **Date:** YYYY-MM-DD
    ## Context
    ## Decision
    ## Alternatives considered
    ## Consequences

## Index

- [0001](0001-bigquery-and-pandas-not-spark.md): BigQuery SQL and pandas, not Spark, for the mapping build.
- [0002](0002-the-ladder-is-a-vocabulary-only-table.md): the ladder is a vocabulary-only table; count spaces are rung settings.
