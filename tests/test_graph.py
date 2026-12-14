"""DAG walks (copied from spark-vi; tests from charmpheno:claude/dismech-ribbon)."""
from aou_mondo.graph import AncestorMemo, ancestor_closure, descendants, parent_adjacency

#   A            A is the top; B and C are mid-level; D is under BOTH (a diamond);
#  / \           E is under C only.
# B   C
#  \ / \
#   D   E
CHILDREN = {"A": ["B", "C"], "B": ["D"], "C": ["D", "E"]}


def test_parent_adjacency_inverts_and_dedupes():
    pa = parent_adjacency(CHILDREN)
    assert pa["D"] == ["B", "C"]
    assert pa["E"] == ["C"]
    assert "A" not in pa


def test_ancestor_closure_is_reflexive_and_visits_a_diamond_once():
    pa = parent_adjacency(CHILDREN)
    assert ancestor_closure("D", pa) == {"A", "B", "C", "D"}
    assert ancestor_closure("A", pa) == {"A"}


def test_descendants_matches_networkx_semantics():
    assert descendants(CHILDREN, "A") == {"B", "C", "D", "E"}
    assert descendants(CHILDREN, "E") == set()


def test_ancestor_memo_comparability():
    m = AncestorMemo(parent_adjacency(CHILDREN))
    assert m.is_ancestor("A", "D") and not m.is_ancestor("D", "A")
    assert m.comparable("C", "E") and m.comparable("E", "E")
    assert not m.comparable("B", "E")


def test_cycle_terminates():
    assert ancestor_closure("x", {"x": ["y"], "y": ["x"]}) == {"x", "y"}
