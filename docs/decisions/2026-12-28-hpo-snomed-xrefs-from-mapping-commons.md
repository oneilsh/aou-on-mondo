# 2026-12-28 — The HPO step reads its SNOMED xrefs from the Monarch mapping commons file

**Status:** Accepted (maintainer, 2026-12-29)
**Date:** 2026-12-28
**Issue:** #2

## Context

The HPO-exact rung needs SNOMED → HPO links. Until now it read the inline `SNOMEDCT_US`
xrefs of `hp.obo` 2026-06-23, the last HPO release that carries them: HPO PR #11730
removed every SNOMED (and UMLS) xref from HPO on 2026-09-01. So **the HPO step cannot be
rerun on a current HPO release**.

The Monarch mapping commons now publishes the removed xrefs as SSSOM,
`mappings/hp-snomed-xref.sssom.tsv` (added in commit `0707f87`, publication date
2026-12-22), taken from `hp-edit.owl` just before the removal. The file is marked
deprecated: its rows were never reviewed as mappings, and its predicate stays
`oboInOwl:hasDbXref`. External feedback asked us to read the xrefs from there.

Checked locally: the file (4,584 SNOMED xrefs on 3,431 HPO phenotypes) is a strict subset
of `hp.obo` 2026-06-23 (4,596 on 3,439). The 12 missing xrefs, on 8 HPO phenotypes, were
removed from HPO between June and the snapshot (listed in issue #2); several are
disorders, which HPO has been moving out.

## Decision

- The HPO step's SNOMED xrefs come from the commons file, pinned by commit
  `0707f878d80c50ba4897609e95a0729ef947c96f` and sha256
  `b0a4fa3b4ad05b5f13b52b808d915389fc990a028c533a3f45c9e2e43c73f115`
  (`aou_mondo.hpo.COMMONS_PIN`). A cached copy with another checksum is refused, and so is
  a file with no SNOMED rows.
- The identity tuple's HPO-source version becomes
  `monarch-mapping-commons@0707f87 (2026-12-22)` (`identity.HPO_XREF_SOURCE`). The guard
  version does not change: no rung or guard changed.
- `hp.obo` 2026-06-23 stays the pin for the HPO **hierarchy** (the dashboard's HPO axis).
- `--hpo-source obo` keeps the old source, for before/after comparison
  (`build_mapping.py --compare-hpo-source`).

This supersedes the xref half of the HPO pin in AGENTS.md ("the last release with inline
`SNOMEDCT_US` xrefs"); the hierarchy half stands.

## Alternatives considered

- **Keep reading `hp.obo` 2026-06-23.** Reproducible and 12 xrefs larger, but it ties the
  rung to a file HPO no longer maintains, and the commons file is where the Monarch team
  now publishes these xrefs, with provenance and a deprecation notice.
- **The curated `hpo-snomed.sssom.tsv` in the same repository.** Manually reviewed
  matches, but about a tenth of the coverage and unchanged since 2025-02. Issue #6.

## Consequences

- The HPO rung loses the 12 xrefs; codes that lose their HPO match may climb to a Mondo
  label instead. The `sssom-export` run measures both.
- Wherever the mapping is published (the SSSOM files, the README, the dashboard footer,
  the explainer), we state that the HPO step's xrefs were removed from HPO on 2026-09-01
  and cannot be reproduced from a current HPO release.
- The HPO SSSOM file we publish carries HPO's licence
  (`https://hpo.jax.org/app/license`), as the commons file does.
