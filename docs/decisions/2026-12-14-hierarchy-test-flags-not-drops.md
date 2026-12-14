# 2026-12-14 — The hierarchy test flags links for review; curated lists do the dropping

**Status:** Accepted (maintainer, 2026-12-14)
**Date:** 2026-12-14
**Guard version:** guards-v3

## Context

The hierarchy-consistency test came from CHARMPheno
(`charmpheno:claude/dismech-ribbon:charmpheno/charmpheno/mondo/native_dag.py`, exp 0137),
where it was added to stop one failure: gastrointestinal tularemia's ICD code A21.3 maps
in OMOP to "Disorder of gastrointestinal tract", so every GI code with no exact term
climbed to tularemia. The test scores a link (Mondo term m -> standard concept t) by how
many other Mondo terms SNOMED puts under t but Mondo does not put under m, and through
guards-v2 it dropped non-SNOMED links scoring 10 or more.

Two workbench runs
([2026-12-14-first-guarded-build](../../experiments/2026-12-14-first-guarded-build/README.md),
[2026-12-14-guards-one-at-a-time](../../experiments/2026-12-14-guards-one-at-a-time/README.md))
showed that the score is not, by itself, evidence that a link is wrong:

- The test dropped 49 ICD links. 25 changed nothing: the same term reached the same
  concept through its own SNOMED `same_as`.
- Of the 24 that changed the mapping, a review by concept name
  ([2026-12-14-hierarchy-drop-review](../reports/2026-12-14-hierarchy-drop-review.md))
  found 18 over-broad (subtype to class, one site to all sites, organ-system or
  body-region context: the tularemia pattern) and 6 correct. In those 6 the target is the
  disease's own concept and SNOMED subdivides it more finely than Mondo does: anencephaly,
  macular degeneration, proteinuria, immune thrombocytopenia, cleft palate, syndactyly.
- The score is high for the same reason in both cases (insight
  [2026-12-14-hierarchy-test-measures-granularity-disagreement](../insights/2026-12-14-hierarchy-test-measures-granularity-disagreement.md)),
  so no threshold separates them.

The maintainer prefers flagging over dropping, with review in the dashboard, so a
mapping decision is a recorded human decision rather than a threshold's side effect.

## Decision

- **The hierarchy test flags, it does not drop** (`Guards.hierarchy_mode = "flag"`, the
  default). It scores every exact row, SNOMED rows included. Rows scoring 10 or more are
  level `flag`; 3 to 9, level `near`. Flags are written per mapping row
  (`MappingBuild.flags`, `flags.tsv`) and carried onto the ladder rows they reach
  (`ladder_standard.tsv` columns `flag_n_unrelated`, `flag_level`, `flag_review`; a
  climbed code inherits the highest-scoring flag among the links it climbed through).
- **Reviewed wrong links are dropped by a curated list, `guards.EXCLUDED_MAPS_TO`** (a new
  guard, `excluded_maps_to`), keyed (mondo_id, source vocabulary, source code, standard
  concept_id). It removes only that standard-exact link. The term keeps its source code
  (source-exact), because the xref is right and the fault is OMOP's 'Maps to'. This is a
  different kind of error from a wrong Mondo xref, which stays in
  `EXCLUDED_MONDO_XREFS` and removes the xref from both exact steps.
- **Reviewed correct links are recorded in `guards.REVIEWED_KEEP_MAPS_TO`.** It changes no
  mapping; it marks the flag as reviewed so the review is not repeated.
- **Every flag carries a review state** (`guards.link_review`): `declared` (a SNOMED
  `same_as`, Mondo's own equivalence; its remedy is an xref exclusion), `excluded`,
  `kept`, or `pending`. When several source rows reach one link, the link shows the
  strongest: declared, kept, pending, excluded.
- **Scores are computed before the curated exclusions** (build order: xref exclusions,
  hierarchy scores, maps-to exclusions, multi-map guard), so a score never depends on
  the review it informs.
- The first review fills the lists: 18 excluded, 6 kept (decisions in the review
  report). guards-v2 to guards-v3 therefore moves exactly the codes under the 6 kept
  links; `--compare-guards` checks this against the `guards_v2_equivalent` setting
  (`hierarchy_mode="drop"`, no maps-to exclusions), which stays available for
  before/after comparison.

## Alternatives considered

- **Keep dropping, tune the threshold.** The correct and the wrong links score alike
  (proteinuria and the GI tract both subsume many unrelated Mondo terms), so any
  threshold drops correct links or keeps wrong ones.
- **Keep dropping, but skip links with a SNOMED twin.** Removes the 25 no-ops from the
  receipt, but still drops the 6 correct links without review.
- **Put wrong 'Maps to' links in `EXCLUDED_MONDO_XREFS`.** Would also remove the correct
  source-exact match of the ICD code to its own term (ADR
  [2026-12-14-the-ladder-is-a-vocabulary-only-table](2026-12-14-the-ladder-is-a-vocabulary-only-table.md)).
- **Flag only, drop nothing.** Would bring back the tularemia capture and the other 17
  reviewed-wrong links unreviewed, in this mapping and in CHARMPheno's labels.

## Consequences

- **Mapping change (guards-v3).** Relative to guards-v2, the 6 kept links return, with
  the codes under them that used to climb elsewhere or not resolve. Every other v2 drop
  is preserved, now as a named curated decision instead of a threshold.
- **New flags will appear as `pending`.** A new Mondo or OMOP release can create links the
  test flags that nobody has reviewed; they stay in the mapping, flagged, until reviewed.
  The build prints them as `[flag] pending` lines, and the dashboard is to show them for
  review (spec in `docs/superpowers/specs/`, to come). Reviewing means adding an entry to
  `EXCLUDED_MAPS_TO` or `REVIEWED_KEEP_MAPS_TO`, which bumps the guard version.
- **CHARMPheno.** Its `native-mondo-v6`/`-v7` labels drop the 6 kept links. When it
  imports this package (keyed on the identity tuple, guard version `guards-v3`), those
  six terms gain their concepts back, and its caches rebuild.
- **The paper** reports the hierarchy test as a reviewer's aid (flags, reviewed counts),
  not as an automatic guard with a drop count.
- **Review quality.** The first review was by concept name with the maintainer, not by an
  expert curator. The lists are data, so a later expert review amends them under a new
  guard version.
- Three of the reviewed xrefs are themselves loose in Mondo (periodontitis = K05.4
  periodontosis, polyp = N84 polyp of female genital tract, cystic fibrosis-related
  diabetes = E13 other specified diabetes). Their links are excluded here. Reporting them
  to Mondo is open.
