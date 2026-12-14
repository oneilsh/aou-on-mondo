# 2026-12-14 — The hierarchy test measures granularity disagreement, not over-breadth alone

**Date:** 2026-12-14
**Topic:** guards
**Status:** Tentative

> **Acted on 2026-12-14:** the review of the 24 effective drops found 18 over-broad and 6
> correct equivalents. The test now flags rather than drops (guards-v3, ADR
> [2026-12-14-hierarchy-test-flags-not-drops](../decisions/2026-12-14-hierarchy-test-flags-not-drops.md);
> review [2026-12-14-hierarchy-drop-review](../reports/2026-12-14-hierarchy-drop-review.md)).

**What the test computes.** For a mapping row of Mondo term m to standard concept t, the
hierarchy-consistency test (`aou_mondo.guards.overbroad_exact_rows`) counts the Mondo terms
whose own exact concepts SNOMED places under t, but which Mondo does not place under m. It
drops the row when that count reaches 10. The count depends only on (m, t). So:

- a SNOMED `same_as` row and an ICD row of the same term to the same concept always score
  the same;
- the ICD row is dropped, and the SNOMED row is kept and reported as a "suspect".

**The mechanism.** A high count has two causes the test cannot tell apart:

1. **An over-broad capture.** t is a grouping concept above the disease: gastrointestinal
   tularemia's ICD code maps to 'Disorder of GI tract'.
2. **Granularity disagreement.** t is the disease's own concept, but SNOMED files many
   specific conditions under it that Mondo files elsewhere: osteoarthritis, hearing loss,
   albinism, hydrocephalus, cleft palate.

In the first guarded builds, 25 of the 49 drops and 25 of the 31 suspects are case 2 with a
SNOMED twin. Those drops change nothing, because the term keeps the concept through its
SNOMED row. Some case-2 drops without a twin do change resolution, and they remove a correct
equivalent: proteinuria R80 -> Proteinuria, anencephaly Q00.0 -> Anencephalus.

**The implication.** The test's count is not by itself evidence that a mapping is wrong.
A refined guard could do either of these:

- leave a row alone when the same term's own SNOMED `same_as` resolves to the same concept
  (a no-op anyway, but it inflates the receipt);
- treat the remaining drops as candidates for review rather than automatic removals.

Either change bumps the guard version. For the paper, "rows dropped by the hierarchy test"
overstates the guard's effect unless the no-ops are separated out.

**Setting context:** CDR v9 vocabulary (v5.0 30-AUG-24), Mondo 2026-06-02, `source_climb`
rungs, climb universe = every standard Condition concept, hierarchy `min_unrelated` = 10
(guards-v1). Experiments
[2026-12-14-first-guarded-build](../../experiments/2026-12-14-first-guarded-build/README.md)
and [2026-12-14-guards-one-at-a-time](../../experiments/2026-12-14-guards-one-at-a-time/README.md).
The equivalent / over-broad reading of individual rows is by concept name, not expert
review.
