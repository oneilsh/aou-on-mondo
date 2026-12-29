#!/usr/bin/env python3
"""The disclosure check on the dashboard folder: what the Pages workflow runs before it
publishes `dashboard/`, and what to run locally before committing payloads there.

- every non-sample `*_usage*.json`: `assert_cells_safe` (AoU egress floor; cells at bin
  midpoints);
- every non-sample `review*.json`: `assert_review_safe`;
- no HTML file but `index.html` (the workbench `review.html` carries concept names);
- no file carries concept names (SNOMED CT text is licensed) or the workbench-only flag;
- no payload is a trial (`meta.sample_pct`, from `build_usage.py --sample-pct`).

A folder that does not exist fails. `--expect N` also fails when fewer than N payloads
were checked: use it on a release download, where an empty folder means a wrong path.

Exits 0 when everything passes, 1 otherwise.

Examples:
  python scripts/check_dashboard_payloads.py dashboard
  python scripts/check_dashboard_payloads.py ~/Downloads/usage-release --expect 3
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

NAME_KEYS = ('"standard_concept_name"', '"source_concept_name"', '"local_only"')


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
