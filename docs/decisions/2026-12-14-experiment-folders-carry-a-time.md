# 2026-12-14 — experiment-folders-carry-a-time

**Status:** Accepted
**Date:** 2026-12-14

## Context
Experiment folders were named `YYYY-MM-DD-<slug>`, and each run directory under
`$RUNS_ROOT` takes its experiment's folder name. Several experiments on one day then sort
by slug, not by when they were made, in both places. The maintainer asked for a time in
the name (2026-12-14, after four experiments in one day).

## Decision
New experiment folders are named `YYYY-MM-DD-HHMM-<slug>`, HHMM being the UTC time the
folder was scaffolded (`make new-exp`). The runner and the slug check read both forms;
`SLUG=<slug>` still finds an experiment by its slug alone, and the full folder name stays
the escape hatch. Existing folders keep their names: commits, run logs and docs cite them.
ADRs and insights keep `YYYY-MM-DD-<slug>`: they are cited by name and rarely browsed in
time order.

## Alternatives considered
- **Rename today's folders too:** consistent listings, but it breaks every citation in
  commits and docs, against the docs discipline (supersession is recorded, never
  overwritten).
- **A time on the run directory only** (`$RUNS_ROOT/<folder>/<run time>/`): keeps each
  rerun, but the experiment folders in the repository would still sort by slug, and the
  runner's one-directory-per-experiment layout changes.
- **Local time:** the workbench runs in UTC, and UTC does not move with daylight saving.

## Consequences
Within a day, new folders sort in creation order. A day that has both forms lists the
old-style folders after the timed ones (letters sort after digits). Citations of new
experiments are longer by five characters. A rerun still writes into its experiment's one
run directory.
