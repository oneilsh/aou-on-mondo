# AGENTS.md

Orientation for coding agents (and humans) working on **aou-on-mondo**: the Mondo → OMOP
mapping for All of Us, its counts-only usage dashboard, and the mapping paper built on them.
Loaded into every session through `CLAUDE.md`.

The founding plan is
[`docs/reports/2026-12-14-mapping-paper-handoff.md`](docs/reports/2026-12-14-mapping-paper-handoff.md).
Read it before writing code: it holds the harvest map, the design, and the open decisions.

---

## Start here

- **What this repository owns:** the mapping pipeline (Mondo `same_as` → OMOP concept →
  Maps to → standard Condition, the rung ladder, and the guards), a released mapping table,
  and the counts-only dashboard of Mondo usage in AoU.
- **What it does not own:** the topic model. That is CHARMPheno, which will eventually
  *import* this mapping as a package.
- **Split rule:** this repo answers "who has which (rare) disease in AoU, and what is recorded
  about them", model-free. CHARMPheno answers "what structure the records have, given that
  label space".

### Harvesting from CHARMPheno

Code and history come from `https://github.com/oneilsh/CHARMPheno`, two lines that do not
share recent history:

- `main`: the counts dashboard (`analysis/cloud/mondo_usage_cloud.py`,
  `mondo_to_omop_mapping.py`, `mondo-usage-dashboard/`).
- `claude/dismech-ribbon`: the topic-model mapping (`charmpheno/charmpheno/mondo/`), the
  newest copy, carrying the three guards.

Rules:

- **Never edit CHARMPheno from this repository's sessions.** Copy what you harvest. Its
  `charmpheno/mondo/*.py` modules are source-hashed into CHARMPheno's cache keys.
- **Always cite CHARMPheno material as `charmpheno:<branch>:<path>`.** Its experiment and
  insight numbers collide between branches, and they are a different namespace from ours.
- When a file is ported, record its origin (branch, path, commit) in the module docstring
  and the commit message.

## Operational invariants

### Egress floor (All of Us)

- **Any cell < 20 is not disclosable.** One constant (`EGRESS_FLOOR = 20`), defined once.
- Published payloads and tables carry three-state (unused / <20 / exact) or banded counts
  only. No `frac` fields derived from suppressed cells.
- Never publish per-code patient counts, or differences that reconstruct a suppressed cell
  (this includes guard before/after deltas: band both sides, then difference).
- The dashboard's tripwire is the reference implementation: `assert_cells_safe`, with
  `publish_cell` bin midpoints (`charmpheno:main:analysis/cloud/mondo_usage_cloud.py`). It
  replaced the `assert_diff_safe` the handoff names. Port it with the dashboard; don't write
  a second one. `aou_mondo.disclosure.EGRESS_FLOOR` is the one constant.
- Committed reports and docs carry pooled figures and counts of terms only.

### No patient-level data, ever

- Nothing patient-level enters the tree: not in `tests/`, not in `docs/`, not in a notebook
  output. Test fixtures are synthetic, under `tests/**/data/`, at most ~50 rows per file.
- `data/` and `runs/` are gitignored. Run outputs are copied into the repo only after a
  disclosure check.

### Mapping identity

Every released table, payload and run directory records the identity tuple:

`(package version, Mondo version, HPO-source version, OMOP vocabulary version, guard version)`

A change to any rung or guard that can change a mapping bumps the guard version in the same
commit, with a changelog line. Downstream consumers (CHARMPheno's caches) key on this tuple,
not on our module source hashes.

### Version pins (the shared basis with the clinical paper)

| Input | Pin |
|---|---|
| AoU CDR | v9 |
| Mondo | 2026-06-02 |
| HPO | 2026-06-23 (the HPO hierarchy) |
| HPO SNOMED xrefs | monarch-mapping-commons `hp-snomed-xref.sssom.tsv` at `0707f87`, sha256-checked; fail loudly on zero SNOMED rows (ADR `2026-12-28-hpo-snomed-xrefs-from-mapping-commons`). HPO removed these xrefs on 2026-09-01, so the HPO step cannot be rerun on a current HPO release |

Changing a pin is an ADR.

### Packaging

- **Pure Python, flat layout.** The package must ship on Spark `--py-files`: no C extensions,
  no build-time code generation, no import-time optional dependencies.
- PySpark is a runtime dependency of the Spark-facing modules only. Pure helpers (ladder
  logic, disclosure, payload assembly, ontology parsing) must import and test without it.
- No dependency on spark-vi or charmpheno. Copy small helpers (e.g. a transitive-closure
  `descendants`) instead.

### Rungs and guards are switchable

One ladder implementation. Each rung (source-exact, standard-exact, HPO-exact, climb) and
each guard (multi-map, hierarchy-consistency, curated exclusions) is a switch, so consumers
pick what their input frame can express (the dashboard on `condition_occurrence`: all rungs;
the model on `condition_era`: no source-exact). Guards default **on**. Turning a guard off
is for before/after comparison, not for production tables.

Since guards-v3 (ADR `2026-12-14-hierarchy-test-flags-not-drops`) the hierarchy-consistency
test **flags** links and drops nothing; mapping decisions are curated data in
`aou_mondo/guards.py`:

- a wrong Mondo xref goes in `EXCLUDED_MONDO_XREFS` (removes the xref from both exact rungs);
- a wrong OMOP 'Maps to' from a correct xref goes in `EXCLUDED_MAPS_TO` (removes only the
  standard-exact link);
- a flagged link reviewed as correct goes in `REVIEWED_KEEP_MAPS_TO` (changes nothing but
  the review state).

Each entry carries a comment (term, code name, target, reason), and any change to these
lists bumps the guard version. Agents propose entries; the maintainer decides. Record the
review in `docs/reports/`.

## Code layout

- `aou_mondo/`: the package (flat layout). `__init__.py` lists its modules. The pure core
  is `graph`, `omop_mapping`, `guards`, `ladder`, `hpo`. `vocab` is the only module that
  touches BigQuery, and `build` wires them together. The dashboard side: `disclosure`
  (cells, the tripwire), `counting` (the counting SQL and its pandas reference), `usage`
  (payload assembly, ported from CHARMPheno's driver) and `usage_run` (one run). `labels`
  sizes what a rung setting does to a DAG-gated model's labels (`scripts/label_sizing.py`).
  `sssom` writes a build as SSSOM files (issue #2; columns in `docs/sssom.md`).
  `flag_neighbourhood` holds the SNOMED neighbourhood of each flagged concept, and
  `dashboard_file`, the explorer's file; `scripts/flag_neighbourhood_payload.py` builds
  `dashboard/flag_neighbourhood.json` locally from the workbench export and the pinned Mondo
  release.
- `scripts/`: runnable entry points (thin). `scripts/build_mapping.py` builds the ladder on
  the workbench (with `--sssom`, also the SSSOM files, which stay in the run folder);
  `scripts/build_usage.py` counts and writes the dashboard payloads;
  `scripts/sssom_sample.py` writes the SSSOM files of the synthetic world locally.
- `dashboard/`: the static page, the synthetic sample, and payloads committed after a
  disclosure check; published to Pages from the default branch by `.github/workflows/pages.yml`.
- `experiments/`: one folder per run (below).
- `framework/`: the experiment runner and scaffolders, vendored from aou-research-template
  (`framework/README.md` records what was taken and what was changed).
- `tests/` and `framework/tests/`: unit tests on synthetic fixtures (`tests/synthetic.py`),
  run with `make test`. No test needs BigQuery or Spark; the counting SQL runs in DuckDB
  (a test dependency) against a pandas reference.
- `make zip` builds the `--py-files` archive; `make build` the wheel. Both stay green.

## Workbench practices

Runs happen on the AoU workbench. Agents have no access: the maintainer runs commands and
reports back. The default runner is a **plain Jupyter VM with no Spark** (ADR
`2026-12-14-bigquery-and-pandas-not-spark`): the build is BigQuery SQL plus pandas. The
repository is checked out at `~/repos/aou-on-mondo`.

**Experiments** follow [aou-research-template](https://github.com/oneilsh/aou-research-template)
(runner vendored in `framework/`):

- Each experiment is a folder `experiments/YYYY-MM-DD-HHMM-<slug>/` (UTC time of
  scaffolding, so folders sort by time within a day; folders before 2026-12-14 lack the
  HHMM; ADR `2026-12-14-experiment-folders-carry-a-time`), scaffolded with
  `make new-exp SLUG=<slug>`. It holds a `README.md` (front matter `status`
  pending/done/abandoned and `created`; then Intent, Run, Run log, Results,
  Interpretation) and a `config.yaml`, the single source of truth for the run's
  configuration. `config.yaml` is merged over `experiments/_defaults.yaml`, where the
  version pins live.
- `make aou-run SLUG=<slug>` is the one workbench command: it fast-forwards, installs,
  runs the tests, and runs the entrypoint with `--config`. Outputs, and a scrubbed
  `summary.md` of the run's output, go to `$RUNS_ROOT/<experiment folder>/`.
- Cite an experiment by its folder name; a slug is unique across dates.

- Every command handed to the maintainer for the workbench starts with a preamble that checks
  out the active branch and fast-forwards. Hand it over as **one** command, chained with
  `&&` to what it prepares, never as two blocks to run back to back (maintainer preference):

  ```bash
  cd ~/repos/aou-on-mondo && git fetch origin <branch> && git checkout <branch> && git pull --ff-only && make aou-run SLUG=<slug>
  ```

  The active branch is currently **`main`** (the default branch since 2026-12-29; it
  replaced `claude/cool-goodall-6tpuld`). Update this line when it
  changes.
- Run outputs go in `$RUNS_ROOT/<experiment folder>/` (the runner does this). `RUNS_ROOT`
  defaults in the Makefile to
  `$HOME/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs`
  (in the workspace's staging bucket; CHARMPheno's runs live beside it in `runs/`, so never
  write there). A local `runs/` in the checkout is gitignored, for scratch only. If a Dataproc
  cluster is used, nothing durable goes in `~` or `/tmp` there, and HDFS caches die with
  the cluster.
- **Don't guess bucket names.** Ask the maintainer for the current in-boundary bucket.
- Before handing over a workbench command, run the full local test suite.
- **BigQuery efficiency** (insight `2026-12-14-bigquery-query-efficiency`; one query
  once burned 634 slot-hours). On CDR event tables:
  - collapse to distinct keys before joining;
  - read the table once, in one statement;
  - write anti-joins as `LEFT JOIN ... IS NULL` or `NOT EXISTS`, never
    `NOT IN (subquery)`;
  - send every query through the dry-run, byte-cap and timeout guard rails
    (`BigQueryUsage`);
  - try new SQL on a `--sample-pct` trial before the full run.

## Docs discipline

Every non-obvious choice or observation leaves a durable, numbered artifact in `docs/`
([`docs/META_process.md`](docs/META_process.md)):

- [`docs/decisions/`](docs/decisions/): ADRs (why X over Y).
- [`docs/insights/`](docs/insights/): empirical findings, with setting context.
- [`experiments/`](experiments/): one dated folder per run (Workbench practices, above).
- [`docs/superpowers/`](docs/superpowers/): specs and plans.
- [`docs/reports/`](docs/reports/): dated analyses, scouting notes and handoffs.

Entries are dated, `YYYY-MM-DD-<slug>`, and cited by filename: `make new-decision` and
`make new-insight` scaffold them. Supersession is recorded, never overwritten. CHARMPheno's
numbered experiments and insights are a different namespace: cite them as
`charmpheno:<branch>:<path>`.

**Review log:** `docs/REVIEW_LOG.md` records human sign-off from maintainer-led
walkthroughs only. An agent never adds an entry on its own.

## Wording: name things precisely

This project uses many vocabularies, and loose words make it hard to follow, for
readers and for the maintainer. This applies to docs, reports, comments, commit
messages and chat:

- **Don't write "own code(s)", "a term's own ...", or "owns".** Name the relation:
  "a code in the Mondo label's cross-references (`same_as`)", "the ICD-10-CM code
  that Mondo lists for this label".
- **Don't write a bare "term".** Say which kind:
  - "Mondo label" for a Mondo disease class used as a label;
  - "HPO phenotype" for an HPO class;
  - "OHDSI standard concept" for an OMOP standard concept;
  - "source code" for the code as recorded (usually ICD-10-CM).
- **Say which vocabulary a code is from** (ICD-10-CM, SNOMED, HPO), and whether it is
  a source code or an OHDSI standard concept.
- **Don't invent shorthand.** If a short name is needed, define it once where it is
  first used.

## Rendering

The maintainer reads agent output as plain text: no LaTeX in chat. Markdown and code fences
render.

## When you finish a change

- Tests pass (synthetic fixtures; no Spark needed for the pure tier).
- An identity-changing edit bumps the guard version and says so in the commit.
- Docs updated: an ADR for a decision, an experiment/insight/report for a run.
- Nothing staged that is data, a secret, or a large binary; outputs within the egress floor.
