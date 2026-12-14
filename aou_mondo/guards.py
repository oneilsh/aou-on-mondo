"""The three mapping guards: curation findings in their own right (handoff §3).

Ported from `charmpheno:claude/dismech-ribbon:charmpheno/charmpheno/mondo/native_dag.py`
(commit f1eaa28; `native-mondo-v6`). Each guard is pure: it takes plain rows and dicts,
never a database handle, so its decisions can be tested and reported on directly.

  1. `drop_excluded_xrefs`: reviewed wrong Mondo `same_as` xrefs (`EXCLUDED_MONDO_XREFS`).
  2. `overbroad_exact_rows`: the hierarchy-consistency test on non-SNOMED exact rows.
  3. `drop_ancestor_multimap_targets`: the multi-map guard on one-to-many 'Maps to'.

The order the build applies them in is the CHARMPheno order: exclusions, then the
hierarchy test, then the multi-map guard (`aou_mondo.build`).

API change from CHARMPheno: `overbroad_exact_rows` returns its SNOMED suspects in its
result instead of stashing them on a function attribute.
"""
from __future__ import annotations

from typing import NamedTuple

from aou_mondo.graph import AncestorMemo

# --------------------------------------------------------------------------- #
# 1. Curated wrong cross-references                                            #
# --------------------------------------------------------------------------- #
# Mondo `same_as` xrefs found WRONG on inspection, as (mondo_id, vocabulary_id,
# concept_code). Dropped before mapping; each is a Mondo curation issue to report
# upstream. Kept short and explicit on purpose: the hierarchy test REPORTS suspect
# SNOMED xrefs (`OverbroadResult.snomed_suspects`) but never drops them, so an entry
# here is a reviewed decision, not an automatic one. Adding one bumps GUARD_VERSION.
EXCLUDED_MONDO_XREFS = frozenset({
    # 'thrombophilia due to thrombin defect' -> SCTID 111293003 'Venous thrombosis':
    # every DVT code climbed to it and rolled up to thrombophilia (162 codes, 106 DVT).
    # Found in charmpheno:claude/dismech-ribbon exp 0137.
    ("MONDO:0008559", "SNOMED", "111293003"),
    # guards-v2, reviewed 2026-12-14 from the hierarchy test's SNOMED suspects
    # (experiment 2026-12-14-guards-one-at-a-time):
    # 'epilepsy with generalized tonic-clonic seizures' -> SCTID 352818000, whose standard
    # concept in the CDR is 380378 'Epilepsy' (64 unrelated Mondo terms under it).
    # If 352818000 is itself a correct, non-standard 'tonic-clonic epilepsy' code, the
    # fault is the OMOP 'Maps to'; excluding the xref also drops its source-exact rung.
    ("MONDO:0005754", "SNOMED", "352818000"),
    # 'TWIST1-related craniosynostosis' -> SCTID 57219006, standard 4210998
    # 'Craniosynostosis syndrome' (43 unrelated Mondo terms under it).
    ("MONDO:0007399", "SNOMED", "57219006"),
})


def drop_excluded_xrefs(same_as_df, excluded=EXCLUDED_MONDO_XREFS):
    """`same_as_df` (`id` or `mondo_id`, `vocabulary_id`, `concept_code`) minus the
    curated wrong cross-references. Returns `(kept_df, n_dropped)`."""
    idc = "mondo_id" if "mondo_id" in same_as_df.columns else "id"
    bad = [(str(m), str(v), str(c)) in excluded for m, v, c in
           zip(same_as_df[idc], same_as_df["vocabulary_id"], same_as_df["concept_code"])]
    return same_as_df[[not b for b in bad]], sum(bad)


# --------------------------------------------------------------------------- #
# 2. Hierarchy-consistency test                                                #
# --------------------------------------------------------------------------- #
HIERARCHY_MIN_UNRELATED = 10
HIERARCHY_NEAR_FLOOR = 3


class OverbroadResult(NamedTuple):
    kept: list            # rows kept
    dropped: list         # rows dropped
    near_counts: dict     # {(mondo_id, target): n_unrelated} for non-SNOMED rows >= near_floor
    snomed_suspects: dict  # {(mondo_id, target): n_unrelated} for SNOMED rows that would fail


def overbroad_exact_rows(rows, subsumed_terms, parent_adj, *,
                         min_unrelated=HIERARCHY_MIN_UNRELATED,
                         near_floor=HIERARCHY_NEAR_FLOOR) -> OverbroadResult:
    """Hierarchy-consistency test on exact-map rows.

    `rows` are `(mondo_id, source_vocabulary_id, source_concept_id,
    standard_concept_id)`. `subsumed_terms` is `{standard_concept_id t: {mondo_id}}`:
    the Mondo terms whose own exact concepts are strict SNOMED descendants of t.

    A non-SNOMED row (ICD10CM, MeSH) of term m with target t is dropped when t subsumes
    the exact concepts of at least `min_unrelated` Mondo terms that are NOT m's Mondo
    descendants. SNOMED says t is above them; Mondo says m is not; so the mapping put
    m too high. Rows from Mondo's own SNOMED `same_as` are never dropped (they are
    Mondo's declared equivalent), but a failing one is reported in `snomed_suspects`
    for review into `EXCLUDED_MONDO_XREFS` (the thrombophilia case was exactly this).

    Why this test: an earlier anchor test (every ICD target at or under the term's
    SNOMED concept) dropped dilated cardiomyopathy, Down syndrome, Lyme disease and
    others whose ICD code maps to a sibling or synonym of their SNOMED xref, while
    leaving tularemia (-> 'Disorder of gastrointestinal tract') untouched. This test
    asks what those captures get wrong: is the concept broader than the disease, by
    the disease hierarchy's own account? DCM's concept subsumes peripartum and
    familial DCM, which Mondo places under DCM, so DCM is left alone.

    Threshold: true captures subsume tens to hundreds of unrelated terms (pregnancy
    findings, GI-tract disorders, vertebral-column disorders), but a disease concept
    SNOMED subdivides more finely than Mondo clears 3 (Down syndrome, acute kidney
    injury, ITP, acne were lost at 3). Default 10. `near_counts` reports every
    non-SNOMED row at or above `near_floor`, so the borderline band is visible and
    the threshold is calibrated on data."""
    rows = [(str(m), str(v), int(sc), int(tc)) for m, v, sc, tc in rows]
    anc = AncestorMemo(parent_adj)
    kept, dropped, near, suspects = [], [], {}, {}
    for r in rows:
        m, v, _sc, tc = r
        n_un = sum(1 for u in subsumed_terms.get(tc, ())
                   if u != m and not anc.is_ancestor(m, u))
        if v == "SNOMED":
            if n_un >= int(min_unrelated):
                suspects[(m, tc)] = n_un
            kept.append(r)
            continue
        if n_un >= int(near_floor):
            near[(m, tc)] = n_un
        (dropped if n_un >= int(min_unrelated) else kept).append(r)
    return OverbroadResult(kept, dropped, near, suspects)


# --------------------------------------------------------------------------- #
# 3. Multi-map guard                                                           #
# --------------------------------------------------------------------------- #
def shared_context_targets(terms_of_target, parent_adj) -> set:
    """Standard concepts that are the exact concept of two or more Mondo terms neither
    of which is an is-a ancestor of the other: a shared context concept, not any one
    disease's (444094 'Finding related to pregnancy' <- peripartum CM, preeclampsia)."""
    anc = AncestorMemo(parent_adj)
    out = set()
    for t, terms in terms_of_target.items():
        ts = sorted(terms)
        if any(not anc.comparable(a, b) for i, a in enumerate(ts) for b in ts[i + 1:]):
            out.add(int(t))
    return out


def drop_ancestor_multimap_targets(source_targets, ancestor_pairs, *,
                                   terms_of_target=None, parent_adj=None):
    """Drop, per source code, every 'Maps to' target that is an is-a ancestor of another
    target of the same source code, or (fan-in test) a shared context concept.

    `source_targets` is `{source_concept_id: {standard_concept_id, ...}}`;
    `ancestor_pairs` the strict `(ancestor, descendant)` concept_ancestor pairs among
    those targets. Returns `(kept {source: set}, dropped [(source, target)])`.

    Why: OMOP maps many ICD-10-CM codes to two standard concepts, the disorder and a
    broad context finding. O90.3 'Peripartum cardiomyopathy' -> {Dilated peripartum
    cardiomyopathy, Finding related to pregnancy (444094)}. Mondo's `same_as O90.3`
    made 444094 an exact concept of peripartum cardiomyopathy, and the climb then sent
    every pregnancy code without a term of its own up to it: every pregnant woman in
    All of Us was labelled peripartum cardiomyopathy. Keeping only the most specific
    targets of each source code removes the context finding and keeps the disorder.

    Fan-in (`terms_of_target` over ALL exact pairs, plus Mondo's `parent_adj`): a
    test that does not depend on SNOMED placing the context finding above the
    disorder; see `shared_context_targets`. Applied only to targets of multi-target
    source codes: a 1:1 map is never touched.

    Sources: charmpheno:claude/dismech-ribbon exp 0136 and insight 0097;
    charmpheno:main insight 0076."""
    anc = {}
    for a, d in ancestor_pairs:
        anc.setdefault(int(d), set()).add(int(a))
    shared = (shared_context_targets(terms_of_target, parent_adj)
              if terms_of_target is not None and parent_adj is not None else set())
    kept, dropped = {}, []
    for src, tg in source_targets.items():
        tg = {int(t) for t in tg}
        broad = {t for t in tg if any(t in anc.get(u, ()) for u in tg if u != t)}
        if len(tg) > 1:
            broad |= (tg & shared)
        kept[int(src)] = tg - broad
        dropped.extend((int(src), t) for t in sorted(broad))
    return kept, dropped
