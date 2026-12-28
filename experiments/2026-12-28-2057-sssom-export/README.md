---
status: pending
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
<dated entries: launches, failures and their fixes, with commits>

## Results
<aggregate figures only: counts of rows, codes and terms; file sizes>

## Interpretation
<what you concluded>
