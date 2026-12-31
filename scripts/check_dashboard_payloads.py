#!/usr/bin/env python3
"""The disclosure check on the dashboard folder: what the Pages workflow runs before it
publishes `dashboard/`, and what to run locally before committing payloads there.

- every non-sample `*_usage*.json`: `assert_cells_safe` (AoU egress floor; cells at bin
  midpoints);
- every non-sample `review*.json`: `assert_review_safe`;
- `flag_neighbourhood.json` (the mapping explorer's vocabulary structure): only the keys
  `aou_mondo.flag_neighbourhood.dashboard_file` writes, so no names and no counts of
  persons (`n`, inside a `labels` entry, counts Mondo labels), and `identity.key` present;
- no HTML file but `index.html` (the workbench `review.html` carries concept names);
- no file carries concept names (SNOMED CT text is licensed) or the workbench-only flag;
- no payload is a trial (`meta.sample_pct`, from `build_usage.py --sample-pct`).

A folder that does not exist fails. `--expect N` also fails when fewer than N payloads
were checked: use it on a release download, where an empty folder means a wrong path.

Exits 0 when everything passes, 1 otherwise.

Examples:
  python scripts/check_dashboard_payloads.py dashboard
  python scripts/check_dashboard_payloads.py ~/Downloads/usage-release --expect 3
  (a release folder: the Mondo payload, the HPO payload, flag_neighbourhood.json)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

NAME_KEYS = ('"standard_concept_name"', '"source_concept_name"', '"local_only"')
NEIGHBOURHOOD = "flag_neighbourhood.json"


# The shape of flag_neighbourhood.json. A dict spec is an object with exactly those keys;
# `{_Ids(...): spec}` an object keyed by ids; a one-item list an array of that item; a
# tuple an array of that length; a function a test of a single value.
def _concept_id(x) -> bool:
    return type(x) is int


def _count(x) -> bool:
    return type(x) is int and x >= 0


def _mondo_id(x) -> bool:
    return isinstance(x, str) and re.fullmatch(r"MONDO:\d+", x) is not None


def _code(x) -> bool:  # a SNOMED code has no spaces; a concept name usually does
    return isinstance(x, str) and re.fullmatch(r"\S+", x) is not None


def _version(x) -> bool:
    return x is None or isinstance(x, str) or (
        isinstance(x, list) and all(isinstance(i, str) for i in x))


class _Ids:
    def __init__(self, test):
        self.test = test


_ID_KEY = _Ids(lambda k: k.isdecimal())  # a concept id, as a JSON object key
_MONDO_KEY = _Ids(_mondo_id)
_PATH = [_mondo_id]
_MEMBER = {"id": _mondo_id, "path": _PATH}
_SHAPE = {
    "identity": {k: _version for k in (
        "package_version", "mondo_version", "hpo_source_version",
        "omop_vocabulary_version", "guard_version", "rungs", "guards", "key")},
    "concepts": {_ID_KEY: _code},
    "edges": [(_concept_id, _concept_id)],
    "mondo": {_MONDO_KEY: lambda x: isinstance(x, str)},  # Mondo labels are public
    "flags": {_ID_KEY: {
        "nodes": [_concept_id],
        "labelled": {_ID_KEY: _PATH},
        "labels": {_MONDO_KEY: {
            "level": lambda x: x in ("flag", "near"),
            "n": _count,  # Mondo labels, from the hierarchy test
            "top": lambda x: x is None or _mondo_id(x),
            "groups": [{"lca": _mondo_id, "up": _count, "lpath": _PATH, "toppath": _PATH,
                        "u": [_MEMBER]}],
            "agree": [_MEMBER]}}}},
}


def _walk(x, spec, at: str, problems: list) -> None:
    """Append to `problems` where `x` departs from `spec`. Messages give places and key
    names, never values: a value out of place may be a concept name, and the log of the
    Pages workflow is public."""
    if callable(spec):
        if not spec(x):
            problems.append(f"{at}: unexpected value")
    elif isinstance(spec, (list, tuple)):
        if not isinstance(x, list) or (isinstance(spec, tuple) and len(x) != len(spec)):
            problems.append(f"{at}: unexpected value")
            return
        for i, v in enumerate(x):
            _walk(v, spec[i] if isinstance(spec, tuple) else spec[0], f"{at}[{i}]", problems)
    elif not isinstance(x, dict):
        problems.append(f"{at}: not an object")
    else:
        ids = next((k for k in spec if isinstance(k, _Ids)), None)
        for k, v in x.items():
            if ids is None and k in spec:
                _walk(v, spec[k], f"{at}.{k}", problems)
            elif ids is not None and ids.test(k):
                _walk(v, spec[ids], f"{at}.{k}", problems)
            else:
                problems.append(f"{at}: key not allowed: {k!r}")
        if ids is None and at != "$.identity":
            problems += [f"{at}: missing {k!r}" for k in spec if k not in x]


def check_neighbourhood(path) -> list[str]:
    """What is wrong with a neighbourhood file; empty when it is safe to publish."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        return [f"{type(e).__name__}: {e}"]
    problems: list[str] = []
    _walk(data, _SHAPE, "$", problems)
    identity = data.get("identity") if isinstance(data, dict) else None
    if not (isinstance(identity, dict) and identity.get("key")):
        problems.append("$.identity.key: missing")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dir", nargs="?", default="dashboard")
    ap.add_argument("--expect", type=int, default=0,
                    help="fail unless at least this many payloads were checked")
    a = ap.parse_args(argv)
    from aou_mondo.disclosure import assert_cells_safe
    from aou_mondo.review import assert_review_safe

    root, failures, n = Path(a.dir), [], 0
    if not root.is_dir():
        print(f"FAIL: {root} is not a directory")
        return 1
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name == "index.html":
            continue
        if p.suffix == ".html":
            failures.append(f"{p}: only index.html is published")
            continue
        text = p.read_text(errors="ignore")
        failures += [f"{p}: carries {k}" for k in NAME_KEYS if k in text]
        if p.suffix != ".json" or "sample" in p.name:
            continue
        if p.name == NEIGHBOURHOOD:
            problems = check_neighbourhood(p)
            failures += [f"{p}: {x}" for x in problems[:10]]  # enough to see what is wrong
            if not problems:
                n += 1
                print(f"safe: {p}")
            continue
        if "_usage" not in p.name and not p.name.startswith("review"):
            continue
        try:
            data = json.loads(text)
            if (data.get("meta") or {}).get("sample_pct"):
                raise ValueError("a trial payload (meta.sample_pct): never published")
            if "_usage" in p.name:
                assert_cells_safe(data["nodes"])
            else:
                assert_review_safe(data)
        except Exception as e:  # noqa: BLE001 (any failure fails the check, with its reason)
            failures.append(f"{p}: {type(e).__name__}: {e}")
            continue
        n += 1
        print(f"safe: {p}")
    print(f"checked {n} payloads")
    if n < a.expect:
        failures.append(f"{root}: expected {a.expect} payloads, checked {n}")
    for f in failures:
        print(f"FAIL: {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
