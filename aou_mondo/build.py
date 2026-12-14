"""Build the guarded code ladder from a Mondo release and an OMOP vocabulary.

  1. `same_as` xrefs of the disease nodes (`omop_mapping.source_xrefs`), minus the
     curated exclusions;                                          -> rung 1 (source-exact)
  2. the mondo2omop port (`same_as` -> concept -> Maps to -> standard Condition), minus
     the exclusions, the hierarchy-consistency test and the multi-map guard;
                                                                  -> rung 2 (standard-exact)
  3. HPO xrefs (an SSSOM set) on standard SNOMED concepts with no exact term;
                                                                  -> rung 3 (HPO-exact)
  4. the nearest mapped standard ancestors of every other concept in the climb's
     universe, tie-reduced to the most specific Mondo terms.      -> rung 4 (climb)

Ported from the Spark build `build_mondo_native_fit_inputs`
(`charmpheno:claude/dismech-ribbon:charmpheno/charmpheno/mondo/native_dag.py`, commit
f1eaa28) and the `source_climb` branch of
`charmpheno:main:analysis/cloud/mondo_usage_cloud.py` (commit 7f7883c), with Spark
replaced by `aou_mondo.vocab` (ADR 2026-12-14-bigquery-and-pandas-not-spark). The guard order is CHARMPheno's.

Every guard decision is logged in `MappingBuild.guard_log` (one row per dropped mapping
row), so a guards-off and a guards-on build can be compared term by term. The report
carries counts of codes and terms only.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from aou_mondo import guards as G
from aou_mondo.identity import GUARD_VERSION, PACKAGE_VERSION, MappingIdentity
from aou_mondo.ladder import CodeLadder, Rungs, reduce_tie_map
from aou_mondo.omop_mapping import XREF_VOCABULARIES, build_mondo_to_omop, source_xrefs


@dataclass(frozen=True)
class Guards:
    excluded_xrefs: bool = True
    hierarchy: bool = True
    multimap: bool = True
    hierarchy_min_unrelated: int = G.HIERARCHY_MIN_UNRELATED

    def names(self) -> tuple[str, ...]:
        on = [n for n in ("excluded_xrefs", "hierarchy", "multimap") if getattr(self, n)]
        if self.hierarchy and self.hierarchy_min_unrelated != G.HIERARCHY_MIN_UNRELATED:
            on[on.index("hierarchy")] = f"hierarchy@{self.hierarchy_min_unrelated}"
        return tuple(on)


GUARDS_OFF = Guards(excluded_xrefs=False, hierarchy=False, multimap=False)

GUARD_LOG_COLUMNS = ["guard", "mondo_id", "source_vocabulary_id", "source_concept_id",
                     "source_concept_code", "standard_concept_id", "detail", "mondo_label",
                     "standard_concept_name"]

# One build per guard alone, for attributing each code's change to a guard (handoff §7.1).
GUARD_SETTINGS = {
    "guards_off": Guards(excluded_xrefs=False, hierarchy=False, multimap=False),
    "only_excluded_xrefs": Guards(excluded_xrefs=True, hierarchy=False, multimap=False),
    "only_hierarchy": Guards(excluded_xrefs=False, hierarchy=True, multimap=False),
    "only_multimap": Guards(excluded_xrefs=False, hierarchy=False, multimap=True),
    "guards_on": Guards(),
}


@dataclass
class MappingBuild:
    ladder: CodeLadder
    mapping: pd.DataFrame          # the guarded mondo2omop rows (rung 2's source)
    source_xrefs: pd.DataFrame     # mondo_id, vocabulary_id, concept_code, concept_id
    guard_log: pd.DataFrame        # GUARD_LOG_COLUMNS
    identity: MappingIdentity
    report: dict = field(default_factory=dict)


def build_mapping(mondo, vocab, *, rungs: Rungs = Rungs(), guards: Guards = Guards(),
                  hpo_sssom: pd.DataFrame | None = None, hpo_first_only: bool = False,
                  climb_universe=None) -> MappingBuild:
    """The guarded ladder for `mondo` (`ontology.MondoRelease`) over `vocab`
    (`vocab.VocabSource`).

    `hpo_sssom` is required when `rungs.hpo_exact` is on. `climb_universe` bounds which
    standard concepts are climbed (None = every standard Condition concept; see
    `VocabSource.nearest_mapped_ancestors`); it does not change any code's resolution,
    only which codes appear in the table."""
    if rungs.hpo_exact and hpo_sssom is None:
        raise ValueError("rungs.hpo_exact needs an hpo_sssom mapping set")
    nodes, edges, parent_adj = mondo.nodes_df, mondo.edges_df, mondo.parent_adj
    log: list[tuple] = []
    report: dict = {"mondo_version": mondo.version}

    # --- 1. same_as xrefs and the source-exact rung -------------------------------
    concept = vocab.concepts(XREF_VOCABULARIES)
    concept = concept.astype({"concept_id": "int64", "concept_code": str})
    same_as = source_xrefs(mondo_edges_df=edges, mondo_nodes_df=nodes)
    report["n_same_as_xrefs"] = len(same_as)
    if guards.excluded_xrefs:
        bad = same_as[[(str(m), str(v), str(c)) in G.EXCLUDED_MONDO_XREFS for m, v, c in
                       zip(same_as["mondo_id"], same_as["vocabulary_id"],
                           same_as["concept_code"])]]
        same_as, n = G.drop_excluded_xrefs(same_as)
        report["n_xref_excluded"] = int(n)
        log += [("excluded_xrefs", m, v, None, c, None, "curated wrong xref")
                for m, v, c in zip(bad["mondo_id"], bad["vocabulary_id"],
                                   bad["concept_code"])]
    src = same_as.merge(concept[["concept_id", "vocabulary_id", "concept_code"]],
                        on=["concept_code", "vocabulary_id"], how="inner")
    source_exact: dict = {}
    for cid, mid in zip(src["concept_id"], src["mondo_id"]):
        source_exact.setdefault(int(cid), set()).add(str(mid))
    report["n_source_exact_codes"] = len(source_exact)

    # --- 2. mondo2omop, guarded ----------------------------------------------------
    cr = vocab.maps_to(sorted(source_exact))
    mapping = build_mondo_to_omop(mondo_edges_df=edges, mondo_nodes_df=nodes,
                                  concept_df=concept, concept_relationship_df=cr)
    mapping = mapping.astype({"concept_id": "int64", "standard_concept_id": "int64"})
    report["n_exact_rows_unguarded"] = len(mapping)
    if guards.excluded_xrefs:
        # build_mondo_to_omop re-derives same_as from the nodes, so the exclusions are
        # applied to its rows too (logged once, above).
        mapping, _ = G.drop_excluded_xrefs(mapping)

    if guards.hierarchy:
        mapping = _hierarchy_guard(mapping, vocab, parent_adj, guards, log, report)
    if guards.multimap:
        mapping = _multimap_guard(mapping, vocab, parent_adj, log, report)

    standard_exact: dict = {}
    for c, m in zip(mapping["standard_concept_id"], mapping["mondo_id"]):
        standard_exact.setdefault(int(c), set()).add(str(m))
    report["n_standard_exact_codes"] = len(standard_exact)

    # --- 3. HPO-exact --------------------------------------------------------------
    hpo_exact: dict = {}
    hpo_version = None
    if rungs.hpo_exact:
        from aou_mondo.hpo import hpo_by_code, sssom_version
        hpo_version = sssom_version(hpo_sssom)
        by_code = hpo_by_code(hpo_sssom, vocabulary="SNOMED", first_only=hpo_first_only)
        sn = concept[(concept["vocabulary_id"] == "SNOMED")
                     & (concept["standard_concept"] == "S")]
        for cid, code in zip(sn["concept_id"], sn["concept_code"]):
            if code in by_code and int(cid) not in standard_exact:
                hpo_exact[int(cid)] = set(by_code[code])
        report["n_hpo_sssom_snomed_codes"] = len(by_code)
        report["n_hpo_exact_codes"] = len(hpo_exact)

    # --- 4. the climb -----------------------------------------------------------------
    climbed: dict = {}
    climb_via: dict = {}
    if rungs.climb:
        near = vocab.nearest_mapped_ancestors(
            sorted(standard_exact), sorted(set(standard_exact) | set(hpo_exact)),
            universe=climb_universe)
        for d, a, lv in zip(near["descendant_concept_id"], near["ancestor_concept_id"],
                            near["levels"]):
            ent = climb_via.setdefault(int(d), (int(lv), []))
            ent[1].append(int(a))
        climb_via = {d: (lv, sorted(a)) for d, (lv, a) in climb_via.items()}
        pairs = [(d, m) for d, (_lv, ancs) in climb_via.items()
                 for a in ancs for m in standard_exact.get(a, ())]
        climbed = {d: ts for d, ts in reduce_tie_map(pairs, parent_adj).items() if ts}
        report["n_climbed_codes"] = len(climbed)
        report["n_climb_orthogonal_ties"] = sum(1 for ts in climbed.values() if len(ts) > 1)

    cname = dict(zip(concept["concept_id"].astype(int), concept["concept_name"]))
    log = [r + (mondo.label_of.get(str(r[1])),
                cname.get(int(r[5])) if r[5] is not None else None) for r in log]
    if "snomed_suspects" in report:
        report["snomed_suspects"] = [
            {"mondo_id": m, "mondo_label": mondo.label_of.get(m), "standard_concept_id": t,
             "standard_concept_name": cname.get(int(t)), "n_unrelated": n}
            for m, t, n in report["snomed_suspects"]]

    ladder = CodeLadder(rungs=rungs, source_exact=source_exact,
                        standard_exact=standard_exact, hpo_exact=hpo_exact,
                        climbed=climbed, climb_via=climb_via)
    identity = MappingIdentity(
        package_version=PACKAGE_VERSION, mondo_version=str(mondo.version),
        hpo_source_version=hpo_version, omop_vocabulary_version=str(vocab.version()),
        guard_version=GUARD_VERSION, rungs=rungs.names(), guards=guards.names())
    return MappingBuild(
        ladder=ladder, mapping=mapping,
        source_xrefs=src[["mondo_id", "vocabulary_id", "concept_code", "concept_id"]],
        guard_log=pd.DataFrame(log, columns=GUARD_LOG_COLUMNS), identity=identity,
        report=report)


def _hierarchy_guard(mapping, vocab, parent_adj, guards, log, report):
    cand = sorted({int(x) for x in mapping.loc[mapping["vocabulary_id"] != "SNOMED",
                                               "standard_concept_id"]})
    report.update(n_hierarchy_dropped=0, hierarchy_snomed_suspects=0)
    if not cand:
        return mapping
    terms_of = {}
    for c, m in zip(mapping["standard_concept_id"], mapping["mondo_id"]):
        terms_of.setdefault(int(c), set()).add(str(m))
    pairs = vocab.ancestor_pairs(cand, sorted(terms_of))
    subsumed: dict = {}
    for a, d in zip(pairs["ancestor_concept_id"], pairs["descendant_concept_id"]):
        subsumed.setdefault(int(a), set()).update(terms_of.get(int(d), ()))
    rows = list(zip(mapping["mondo_id"], mapping["vocabulary_id"], mapping["concept_id"],
                    mapping["standard_concept_id"]))
    res = G.overbroad_exact_rows(rows, subsumed, parent_adj,
                                 min_unrelated=guards.hierarchy_min_unrelated)
    bad = {(m, sc, tc) for m, _v, sc, tc in res.dropped}
    code_of = dict(zip(mapping["concept_id"].astype(int), mapping["concept_code"]))
    log += [("hierarchy", m, v, sc, code_of.get(sc), tc,
             f"unrelated={res.near_counts.get((m, tc))}") for m, v, sc, tc in res.dropped]
    report["n_hierarchy_dropped"] = len(res.dropped)
    report["n_hierarchy_terms"] = len({m for m, *_ in res.dropped})
    report["n_hierarchy_near_kept"] = sum(
        1 for k, n in res.near_counts.items() if n < guards.hierarchy_min_unrelated)
    report["hierarchy_snomed_suspects"] = len(res.snomed_suspects)
    report["snomed_suspects"] = sorted(
        ((m, t, n) for (m, t), n in res.snomed_suspects.items()), key=lambda x: -x[2])
    keep = [(str(m), int(sc), int(tc)) not in bad for m, sc, tc in
            zip(mapping["mondo_id"], mapping["concept_id"], mapping["standard_concept_id"])]
    return mapping[keep]


def _multimap_guard(mapping, vocab, parent_adj, log, report):
    src_tg: dict = {}
    for sc, tc in zip(mapping["concept_id"], mapping["standard_concept_id"]):
        src_tg.setdefault(int(sc), set()).add(int(tc))
    multi = sorted({t for tg in src_tg.values() if len(tg) > 1 for t in tg})
    report["n_multimap_sources"] = sum(1 for tg in src_tg.values() if len(tg) > 1)
    report["n_multimap_dropped"] = 0
    if not multi:
        return mapping
    pairs = vocab.ancestor_pairs(multi, multi)
    terms_of: dict = {}
    for tc, m in zip(mapping["standard_concept_id"], mapping["mondo_id"]):
        terms_of.setdefault(int(tc), set()).add(str(m))
    _kept, dropped = G.drop_ancestor_multimap_targets(
        src_tg, zip(pairs["ancestor_concept_id"], pairs["descendant_concept_id"]),
        terms_of_target=terms_of, parent_adj=parent_adj)
    report["n_multimap_dropped"] = len(dropped)
    report["n_multimap_dropped_targets"] = len({t for _, t in dropped})
    bad = set(dropped)
    hit = mapping[[(int(sc), int(tc)) in bad for sc, tc in
                   zip(mapping["concept_id"], mapping["standard_concept_id"])]]
    log += [("multimap", m, v, int(sc), c, int(tc), "ancestor or shared-context target")
            for m, v, sc, c, tc in zip(hit["mondo_id"], hit["vocabulary_id"],
                                       hit["concept_id"], hit["concept_code"],
                                       hit["standard_concept_id"])]
    return mapping[[(int(sc), int(tc)) not in bad for sc, tc in
                    zip(mapping["concept_id"], mapping["standard_concept_id"])]]
