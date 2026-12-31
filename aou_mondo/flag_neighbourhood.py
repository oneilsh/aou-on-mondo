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

`dashboard_file` turns that into the file the dashboard's mapping explorer reads, adding the
Mondo side, built locally from the pinned Mondo release: for each flagged label, where Mondo
files the labels behind the flag, and the agreeing labels (those Mondo files under it). The
names it carries are Mondo labels, in one table (`mondo`); everywhere else, ids.
"""
from __future__ import annotations

from collections import deque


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


def _up(x: str, parent_adj) -> tuple[dict, dict]:
    """Shortest Mondo is_a distances from x to itself and each ancestor, and for each
    ancestor the child on that path (so a path can be walked back down to x)."""
    dist, child, q = {x: 0}, {}, deque([x])
    while q:
        a = q.popleft()
        for p in sorted(parent_adj.get(a, ())):
            if p not in dist:
                dist[p], child[p] = dist[a] + 1, a
                q.append(p)
    return dist, child


def _down(top: str, bottom: str, child: dict) -> list:
    """The Mondo ids from `top`'s child down to `bottom` (included); `child` is
    `_up(bottom, ...)[1]`."""
    path, a = [], top
    while a != bottom:
        a = child[a]
        path.append(a)
    return path


def _label_view(label: str, behind: set, parent_adj) -> dict:
    """One flagged Mondo label under one flagged concept: `behind` is every Mondo id with a
    concept beneath it. Those Mondo files under `label` are the agreeing labels; the others
    are the labels behind the flag, grouped by the ancestor they share with `label`."""
    dist_l, child_l = _up(label, parent_adj)
    groups: dict[str, dict] = {}
    agree = []
    for m in sorted(behind - {label}):
        dist_m, child_m = _up(m, parent_adj)
        if label in dist_m:
            agree.append({"id": m, "path": _down(label, m, child_m)})
            continue
        common = dist_m.keys() & dist_l.keys()
        if not common:
            continue
        lca = min(common, key=lambda a: (dist_l[a] + dist_m[a], dist_l[a], a))
        g = groups.setdefault(lca, {"lca": lca, "up": dist_l[lca],
                                    "lpath": _down(lca, label, child_l),
                                    "toppath": [], "u": []})
        g["u"].append({"id": m, "path": _down(lca, m, child_m)})

    top = None
    if groups:
        ups = {a: _up(a, parent_adj) for a in groups}
        common = set.intersection(*[set(d) for d, _ in ups.values()])
        if common:
            top = min(common, key=lambda a: (sum(d[a] for d, _ in ups.values()), a))
            for a, g in groups.items():
                g["toppath"] = _down(top, a, ups[a][1])
    return {"top": top,
            "groups": sorted(groups.values(),
                             key=lambda g: (-len(g["u"]), g["up"], g["lca"])),
            "agree": agree}


def dashboard_file(nb: dict, mondo) -> dict:
    """`nb` is `flag_neighbourhoods`'s result, with the `identity` the workbench export
    carries; `mondo` an `ontology.MondoRelease` of the same Mondo version. Returns
    `{"identity", "concepts": {id: SNOMED code}, "edges", "mondo": {Mondo id: label},
    "flags": {concept id: {"nodes", "labelled", "labels": {flagged Mondo id: {"level", "n",
    "top", "groups", "agree"}}}}}`. `top`, `lca` and every path are Mondo ids; `mondo` has
    the label of every Mondo id in the file.

    In a group, `lpath` runs from the shared ancestor's child down to the flagged label, and
    each `u` entry's `path` from that child down to its label (empty when the label behind the
    flag is itself the shared ancestor, `lca`); `toppath` runs from the
    child of `top` (the common ancestor of the shared ancestors) down to the shared
    ancestor, and is empty when they are the same. An agreeing label's `path` runs from the
    flagged label's child down to it. `n` is the hierarchy test's count, from the build."""
    flags, ids = {}, set()
    for f in nb["flags"]:
        behind = {m for ms in f["labelled"].values() for m in ms}
        labels = {m: {"level": level, "n": n, **_label_view(m, behind, mondo.parent_adj)}
                  for m, level, n in f["links"]}
        flags[str(f["concept"])] = {"nodes": f["nodes"], "labelled": f["labelled"],
                                    "labels": labels}
        ids |= behind | labels.keys()
        for view in labels.values():
            ids.update([view["top"]] if view["top"] else [])
            for g in view["groups"]:
                ids.update([g["lca"], *g["lpath"], *g["toppath"]])
            for entry in [u for g in view["groups"] for u in g["u"]] + view["agree"]:
                ids.update(entry["path"])
    return {"identity": nb.get("identity", {}),
            "concepts": {c: code for c, (_vocabulary, code) in nb["concepts"].items()},
            "edges": nb["edges"],
            "mondo": {m: mondo.label_of.get(m, m) for m in sorted(ids)},
            "flags": flags}


def size_report(nb: dict) -> dict:
    """Counts for the run log: how large the neighbourhood file is, and its largest flag."""
    per = [len(f["nodes"]) for f in nb["flags"]]
    return {"flagged_concepts": len(nb["flags"]), "concepts": len(nb["concepts"]),
            "edges": len(nb["edges"]),
            "labelled_pairs": sum(len(f["labelled"]) for f in nb["flags"]),
            "largest_flag_nodes": max(per) if per else 0,
            "median_flag_nodes": sorted(per)[len(per) // 2] if per else 0}
