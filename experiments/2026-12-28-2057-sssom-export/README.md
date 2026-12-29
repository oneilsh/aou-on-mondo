---
status: done
created: 2026-12-28
---

# Experiment 2026-12-28 — sssom-export

## Intent
Generate the release mapping as SSSOM files on the workbench (issue #2; design
`docs/superpowers/specs/2026-12-28-sssom-export-design.md`; columns `docs/sssom.md`), so
the maintainer can read them there before deciding whether and how to publish. Three
questions:

1. **Size.** Each file's size, raw and gzipped, against the workbench egress limits. The
   old CHARMPheno payload (12.5 MB + 1.3 MB of JSON) left the workbench without trouble;
   the estimate here is 30–45 MB raw for all four files, most of it the climb file.
2. **The HPO source switch** (ADR `2026-12-28-hpo-snomed-xrefs-from-mapping-commons`):
   how many codes the HPO step claims with the mapping commons xrefs against the
   `hp.obo` 2026-06-23 xrefs (expected: slightly fewer; the commons file lacks 12 xrefs
   on 8 HPO phenotypes), and how many standard codes move (lost from HPO, gained by the
   climb).
3. **Chains.** How many climb chains the SNOMED `Is a` edges realise, and how many are
   ambiguous; and any curated 'Maps to' exclusion whose link survives through another
   source code.

**Nothing leaves the workbench in this run.** The files stay in
`$RUNS_ROOT/2026-12-28-2057-sssom-export/guards_on/sssom/`; only `summary.md` (counts,
sizes) is read back. Publishing is a later rerun with `release_tag` set.

## Run
On the workbench:

```bash
cd ~/repos/aou-on-mondo && git fetch origin feat/sssom-export && git checkout feat/sssom-export && git pull --ff-only && make aou-run SLUG=sssom-export
```

The scrubbed record is `$RUNS_ROOT/2026-12-28-2057-sssom-export/summary.md`. The lines to
read back: `[sssom]`, `[hpo-source]`, `[vocab]` (the two new queries' dry-run sizes) and
`[build] identity`. To look at the files there:
`head -40 $RUNS_ROOT/2026-12-28-2057-sssom-export/guards_on/sssom/aou_mondo.sssom.tsv`.

## Run log
- 2026-12-28, run 1 (commit d0f3f8c): completed. Files written and left on the workbench.
  84,915 of the 169,239 climb chains came out empty. The count by subject showed every
  climb row whose subject is a standard condition outside SNOMED (84,763 rows, written
  `OMOP:<id>`, mostly ICD-O-3) had no chain, against 152 of about 84,500 SNOMED subjects.
  Cause: the chain query kept only `Is a` edges between two standard SNOMED concepts,
  while `concept_ancestor` also follows the `Is a` edges from those conditions up to their
  SNOMED parents. Fixed by taking edges between all standard Condition or SNOMED
  concepts (`vocab.export_isa_edges`). Run 2 checks it.
- 2026-12-29, run 2 (commit 3c68239): the first attempt died with its Dataproc cluster
  before writing anything; rerun on a plain Jupyter VM, completed. Files written and left
  on the workbench. Only the climb file changed: 214 chains not realised (of 169,239).
- 2026-12-29, run 3 (commit 60d9f94): completed. Subject identifiers settled with the
  maintainer: Nebraska Lexicon codes (a SNOMED CT extension) are written `SCTID:<code>`;
  subjects in vocabularies without a prefix stay `OMOP:<concept_id>` and carry OMOP's code
  in a new column, `omop_concept_code`. The climb file now has 83,820 `OMOP:` rows, all
  with a code (mostly ICD-O-3; OMOP Extension, e.g. `OMOP5165853`). Chains unchanged from
  run 2. The files on the workbench are run 3's.

## Results
Run 1 (identity `aou_mondo=0.1.0|mondo=2026-06-02|hpo=monarch-mapping-commons@0707f87 (2026-12-22)|vocab=v5.0 30-AUG-24|guards=guards-v6|...`):

| file | rows | raw | gzipped |
|---|--:|--:|--:|
| `aou_mondo` | 20,099 | 4.7 MB | 0.66 MB |
| `aou_mondo_hpo` | 2,732 | 0.30 MB | 0.06 MB |
| `aou_mondo_climb` | 169,239 | 28.7 MB | 3.1 MB |
| `aou_mondo_excluded` | 23 | 0.01 MB | 0.003 MB |
| all four | | 33.7 MB | 3.9 MB |

- Main file: 10,883 `source_exact` rows; 8,556 `standard_exact` rows as `exactMatch`
  (Mondo lists the standard concept itself) and 660 as `closeMatch` (linked only through
  'Maps to').
- Exclusions: 19 'Maps to' and 4 xref rows; no excluded link survives through another
  source code.
- HPO source switch: the mapping commons xrefs claim 2,632 codes against 2,635 from
  `hp.obo` 2026-06-23; of 141,399 standard codes, 4 retargeted, 1 lost, 0 gained.
- Chains (run 1, before the fix): 18,127 ambiguous; 84,915 not realised.

Run 2 (same identity): every figure above is unchanged except the climb file, which now
carries a chain on all but 214 of its 169,239 rows:

| file | rows | raw | gzipped |
|---|--:|--:|--:|
| `aou_mondo_climb` | 169,239 | 35.2 MB | 4.0 MB |
| all four | | 40.3 MB | 4.8 MB |

- Chains: 169,239; 22,556 ambiguous (13%: SNOMED gives more than one equally short
  path; one is written); 214 not realised (0.13%: written with an empty chain).

## Interpretation
1. **Size.** 40 MB raw, under 5 MB gzipped for all four files. The old CHARMPheno payload
   (13.8 MB of JSON) left the workbench without trouble; gzipped, these are a third of
   that. Size is no obstacle to publishing.
2. **HPO source switch.** Moving the HPO step to the mapping commons xrefs changes 5 of
   141,399 standard codes (3 fewer codes claimed by HPO). The switch is safe.
3. **Chains.** After the run-1 fix, 99.9% of climb rows carry their full `Is a` path. The
   214 left are likely paths through concepts outside the export set; not worth chasing
   before publication.
4. **Not published.** The files stay on the workbench until the maintainer has read them
   and decided how to publish (issue #2).

