# 2026-12-14 — BigQuery SQL and pandas, not Spark, for the mapping build

**Status:** Accepted
**Date:** 2026-12-14

## Context

CHARMPheno builds the Mondo code ladder in Spark on a Dataproc cluster: the vocabulary
and patient tables are read through the spark-bigquery connector, filtered and joined in
Spark, and collected to the driver. This repository's work runs on a plain AoU Jupyter
VM with no Spark. Looking at what the build actually does, its large operations are a few
joins over the vocabulary (`concept`, `concept_relationship`, `concept_ancestor`) and one
nearest-ancestor window. Everything after that is small: about 20k xrefs and tens of
thousands of codes, handled in pandas and pure Python.

## Decision

The build talks to the vocabulary through a narrow interface, `aou_mondo.vocab.VocabSource`,
with four calls: concepts by vocabulary, 'Maps to' rows from given sources, strict ancestor
pairs between two id sets, and the nearest mapped ancestors. `BigQueryVocab` implements it
as single-statement SQL with array query parameters; the nearest-ancestor window runs
inside BigQuery (`QUALIFY`). `FrameVocab` implements it over pandas frames, for tests and
for Athena exports. The ladder, the guards and the mondo2omop port stay pure.

## Alternatives considered

- **Keep Spark.** Needs a cluster for a job that fits in memory, and no Spark VM is
  available for this work.
- **Pull whole vocabulary tables into pandas.** `concept_ancestor` is tens of millions of
  rows; pushing the filters into SQL is cheaper and keeps memory small.
- **Temp tables for id lists.** These need a writable dataset. Array parameters
  (thousands of ids) are within BigQuery's limits and need none.

## Consequences

- The package's only hard dependency is pandas. `google-cloud-bigquery` is imported only
  when `BigQueryVocab` is constructed, so the package still ships on `--py-files` and
  CHARMPheno can import the pure parts (or add a Spark `VocabSource`) later.
- The patient-weighted dashboard counts (handoff step 3) must also be written as
  BigQuery SQL instead of Spark joins. That is a port, not a reuse, of the CHARMPheno
  driver, so the guards-off equivalence check against exp 0120 matters more.
- `BigQueryVocab`'s SQL is tested only against a fake client here. Its first real run is
  experiment 2026-12-14-first-guarded-build.
