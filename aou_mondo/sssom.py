"""The release mapping as SSSOM files (issue #2; design
`docs/superpowers/specs/2026-12-28-sssom-export-design.md`; column dictionary
`docs/sssom.md`).

Four files from one guarded build (`build.MappingBuild`):

  aou_mondo           source code or OHDSI standard concept -> Mondo label
                      (rungs source_exact, standard_exact)
  aou_mondo_hpo       OHDSI standard concept -> HPO phenotype (rung hpo_exact)
  aou_mondo_climb     OHDSI standard concept -> Mondo label (rung climb), with the full
                      SNOMED `Is a` path up to the concept whose link it borrowed
  aou_mondo_excluded  the curated exclusions, `predicate_modifier: Not`

Pure: the caller fetches the vocabulary lookups (concept identities, ICD names, SNOMED
`Is a` edges) and passes them in. Vocabulary-only: no counts, no patient data. No SNOMED
CT text is written (no SNOMED `subject_label`, no SNOMED names in comments).
"""
from __future__ import annotations

from typing import NamedTuple


# --------------------------------------------------------------------------- #
# Climb chains                                                                 #
# --------------------------------------------------------------------------- #
class ClimbChain(NamedTuple):
    anchor: int                       # the mapped ancestor whose link the row borrows
    distance: int                     # SNOMED Is a steps (concept_ancestor's minimum)
    chain: tuple[int, ...] | None     # start ... anchor; None when the edges disagree
    ambiguous: bool                   # more than one shortest path


def _anchor(ladder, std: int, mondo_id: str) -> int | None:
    """Among the climb anchors that carry `mondo_id`, the highest-scoring flagged link,
    then the lowest concept id: so the chain and the row's flag describe the same link."""
    _lev, ancs = ladder.climb_via.get(std, (None, []))
    carrying = [a for a in ancs if mondo_id in ladder.standard_exact.get(a, ())]
    if not carrying:
        return None

    def score(a):
        f = ladder.link_flags.get((int(a), str(mondo_id)))
        return f[0] if f else -1
    return sorted(carrying, key=lambda a: (-score(a), int(a)))[0]


def _shortest_path(start: int, target: int, distance: int,
                   parents_of: dict) -> tuple[tuple[int, ...] | None, bool]:
    """One shortest `Is a` path of exactly `distance` steps, lowest id at each choice.

    Layers L0 = {start}, L(k+1) = unseen parents of L(k). The nodes on some shortest path
    are found backwards from the target; the walk forward then picks, at each step, the
    lowest-id parent that is on one."""
    layers = [{start}]
    seen = {start}
    for _ in range(distance):
        nxt = {p for x in layers[-1] for p in parents_of.get(x, ()) if p not in seen}
        seen |= nxt
        layers.append(nxt)
    if target not in layers[-1]:
        return None, False
    on = [set() for _ in layers]
    on[distance] = {target}
    for k in range(distance - 1, -1, -1):
        on[k] = {x for x in layers[k] if on[k + 1] & set(parents_of.get(x, ()))}
    path, cur, ambiguous = [start], start, False
    for k in range(distance):
        cands = sorted(p for p in parents_of.get(cur, ()) if p in on[k + 1])
        ambiguous = ambiguous or len(cands) > 1
        cur = cands[0]
        path.append(cur)
    return tuple(path), ambiguous


def climb_chains(ladder, isa_edges) -> dict[tuple[int, str], ClimbChain]:
    """`{(standard_concept_id, mondo_id): ClimbChain}` for every climbed pair of `ladder`
    (`ladder.CodeLadder`). `isa_edges` are `(child, parent)` SNOMED `Is a` pairs."""
    parents_of: dict[int, list[int]] = {}
    for c, p in isa_edges:
        parents_of.setdefault(int(c), []).append(int(p))
    out = {}
    for std, terms in ladder.climbed.items():
        lev, _ancs = ladder.climb_via.get(std, (None, []))
        for t in terms:
            a = _anchor(ladder, std, t)
            if a is None or lev is None:
                continue
            chain, amb = _shortest_path(int(std), int(a), int(lev), parents_of)
            out[(int(std), str(t))] = ClimbChain(int(a), int(lev), chain, amb)
    return out
