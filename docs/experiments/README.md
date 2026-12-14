# Experiment Log

One numbered file per run with a question: `NNNN-<slug>.md`, numbered from 0001 in this
repository. **CHARMPheno's experiment numbers are a different namespace** (and collide
between its own branches); always cite those as `charmpheno:<branch>:docs/experiments/NNNN`.

Each doc has front matter (id, slug, status, driver, CDR / Mondo / HPO / vocabulary
versions, count space, rungs and guards), a rationale, an append-only run log, and
results within the egress floor (pooled figures and counts of terms only).

Status lifecycle: `planned` → `running` → `done` (or `abandoned`, with the reason).

## Index

- [0001](0001-first-guarded-build.md): first guarded build on the CDR vocabulary (done).
- [0002](0002-guards-one-at-a-time.md): each guard alone, and the SNOMED suspects by name (planned).
