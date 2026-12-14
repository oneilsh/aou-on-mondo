# 2026-12-14 — bigquery-query-efficiency

**Date:** 2026-12-14
**Topic:** BigQuery cost on the AoU CDR
**Status:** Observed

**Finding.** The first BigQuery port of the usage counting used 634 slot-hours in 28
minutes on one query, and was cancelled before it finished (experiment
`2026-12-14-usage-port-guards-off`, run 3). The bytes billed were modest. The cost was
compute (slot time), from how the SQL was written:

- **`NOT IN (subquery)` as an anti-join.** This was the worst part, and it should not
  have been written. `NOT IN` has to honor NULL semantics: one NULL in the subquery makes
  the predicate unknown for every row. So the engine cannot treat it as a plain hash
  anti-join, and over a billion-row table it can fall back to something close to a
  nested-loop comparison. Use `LEFT JOIN ... WHERE right.key IS NULL`, or
  `NOT EXISTS`.
- **No collapse before joining.** `condition_occurrence` holds one row per diagnosis
  event, and most of them repeat the same (person, source code, standard code). Joining
  those rows to the ~60k link rows multiplied the work by the repeat count. Collapse to
  `SELECT DISTINCT person_id, source, standard` first; every figure the dashboard needs
  is a distinct-person count, so nothing is lost.
- **One query per figure.** Each of the separate survey queries re-read and re-joined
  the table. Now a single statement returns every figure in a long format keyed by
  `kind` (`aou_mondo.counting.COUNT_SQL`, parsed by `parse_counts`).

**Run 4 (a 1% trial of the rewrite) still used 9.19 slot-hours in 701 s.** The rest
of the query had shrunk with the sample; the link table had not. It was passed as two
54k-element arrays and rebuilt with `UNNEST(a) WITH OFFSET JOIN UNNEST(b) WITH OFFSET ON
offsets equal`. That is a join of two arrays, and BigQuery re-evaluates a CTE at every
reference, so it ran several times. Pass a parameter table as ONE array (pack the columns
into an INT64, or use an ARRAY of STRUCT), never as parallel arrays joined on offset. A
cost that stays the same when the sample shrinks is a fixed cost: a sample trial
exposes it, which is a second reason to run one.

**Guard rails, now standard for any query over CDR event tables (`BigQueryUsage`):**

- a dry run first, printing the bytes it would read;
- `maximum_bytes_billed`, so BigQuery refuses a job over the cap (`--max-gb`);
- `job_timeout_ms`, so BigQuery cancels a runaway job (`--timeout-min`);
- a `[bq]` log line per query with GB billed and slot-hours, line-buffered so progress
  shows through the runner's tee;
- a person-sample trial (`--sample-pct`, `MOD(person_id, 100) < pct`) before the first
  full run of new SQL.

Bytes caps do not limit slot time, and on capacity (reservation) billing slot time is
what costs. So the timeout and the sample trial are what protect against the failure
seen here. The bytes cap does not.

**Implication.** Write CDR SQL as: filter, then collapse to distinct keys, then join to
small tables, then aggregate, all in one statement. Never use `NOT IN (subquery)`. Run new
SQL on a sample first. The rule is in `AGENTS.md` (Workbench practices).

**Setting context:** AoU CDR v9 (`C2025Q4R6`), plain Jupyter VM, BigQuery from the
workbench billing project; `condition_occurrence` in full (all persons); link table of
about 60k (concept, target, step) rows passed as array parameters. Slot-hours read from
the job's `slot_millis` in the BigQuery job listing; the billing model of the workspace
(on-demand or capacity) was not confirmed.
