"""The SNOMED neighbourhood of each flagged concept, for the provenance view's flag view.

The hierarchy-consistency test (`guards.unrelated_counts`) flags a link from a Mondo label
to an OHDSI standard concept t when SNOMED places the concepts of other Mondo labels beneath
t that Mondo does not place under the label. This module writes down what that judgement
looked at, so the dashboard can draw both hierarchies side by side:

* `labelled`: every concept strictly beneath t that a Mondo label maps to (through the
  build's exact rungs), with those labels; the dashboard tells the ones Mondo files under
  the flagged label from the ones it files elsewhere, with its own Mondo hierarchy;
* `nodes`: t, those concepts, and every concept on a SNOMED path between them;
* `edges`: the valid `Is a` edges among all nodes (child, parent), shared by every flag.

Vocabulary structure only: concept ids, their vocabulary and code, Mondo ids. No concept
names (SNOMED CT text is licensed) and no counts, so nothing here is disclosure-sensitive.
"""
from __future__ import annotations


def flag_neighbourhoods(build, vocab) -> dict:
    """`build` is an `aou_mondo.build.MappingBuild` (its `mapping` and `flags`); `vocab` a
    `vocab.VocabSource`. Returns `{"concepts": {id: [vocabulary_id, concept_code]},
    "edges": [[child, parent], ...], "flags": [{"concept", "links", "nodes", "labelled"}]}`,
    one flag entry per flagged standard concept (levels `flag` and `near`)."""
    flags = build.flags
    if flags is None or not len(flags):
        return {"concepts": {}, "edges": [], "flags": []}
    targets = sorted({int(t) for t in flags["standard_concept_id"]})
    terms_of: dict[int, set] = {}
    for c, m in zip(build.mapping["standard_concept_id"], build.mapping["mondo_id"]):
        terms_of.setdefault(int(c), set()).add(str(m))

    # the labelled concepts strictly beneath each flagged concept
    under: dict[int, set] = {t: set() for t in targets}
    pairs = vocab.ancestor_pairs(targets, sorted(terms_of))
    for a, d in zip(pairs["ancestor_concept_id"], pairs["descendant_concept_id"]):
        under[int(a)].add(int(d))
    labelled = sorted(set().union(*under.values()))

    # the concepts between: ancestors of a labelled concept that sit beneath t
    anc = vocab.ancestors_of(labelled) if labelled else None
    ancestors_of: dict[int, set] = {}
    if anc is not None:
        for a, d in zip(anc["ancestor_concept_id"], anc["descendant_concept_id"]):
            ancestors_of.setdefault(int(d), set()).add(int(a))
    between = sorted(set().union(*ancestors_of.values())) if ancestors_of else []
    beneath: dict[int, set] = {t: set() for t in targets}
    if between:
        tp = vocab.ancestor_pairs(targets, between)
        for a, d in zip(tp["ancestor_concept_id"], tp["descendant_concept_id"]):
            beneath[int(a)].add(int(d))

    links: dict[int, list] = {}
    for m, t, lv, n in sorted({(str(m), int(t), str(lv), int(n)) for m, t, lv, n in zip(
            flags["mondo_id"], flags["standard_concept_id"], flags["level"],
            flags["n_unrelated"])}):
        links.setdefault(t, []).append([m, lv, n])

    out_flags, all_nodes = [], set()
    for t in targets:
        nodes = {t} | under[t]
        for c in under[t]:
            nodes |= ancestors_of.get(c, set()) & beneath[t]
        all_nodes |= nodes
        out_flags.append({
            "concept": t, "links": links.get(t, []), "nodes": sorted(nodes),
            "labelled": {str(c): sorted(terms_of[c]) for c in sorted(under[t])}})

    ids = sorted(all_nodes)
    e = vocab.isa_edges(ids)
    edges = sorted({(int(a), int(b)) for a, b in zip(e["concept_id_1"], e["concept_id_2"])})
    idf = vocab.identities(ids)
    concepts = {str(int(c)): [str(v), str(k)] for c, v, k in zip(
        idf["concept_id"], idf["vocabulary_id"], idf["concept_code"])}
    return {"concepts": concepts, "edges": [list(x) for x in edges], "flags": out_flags}


def size_report(nb: dict) -> dict:
    """Counts for the run log: how large the neighbourhood file is, and its largest flag."""
    per = [len(f["nodes"]) for f in nb["flags"]]
    return {"flagged_concepts": len(nb["flags"]), "concepts": len(nb["concepts"]),
            "edges": len(nb["edges"]),
            "labelled_pairs": sum(len(f["labelled"]) for f in nb["flags"]),
            "largest_flag_nodes": max(per) if per else 0,
            "median_flag_nodes": sorted(per)[len(per) // 2] if per else 0}
