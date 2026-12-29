#!/usr/bin/env python3
"""The disclosure check on the dashboard folder: what the Pages workflow runs before it
publishes `dashboard/`, and what to run locally before committing payloads there.

- every non-sample `*_usage*.json`: `assert_cells_safe` (AoU egress floor; cells at bin
  midpoints);
- every non-sample `review*.json`: `assert_review_safe`;
- no HTML file but `index.html` (the workbench `review.html` carries concept names);
- no file carries concept names (SNOMED CT text is licensed) or the workbench-only flag.

Exits 0 when everything passes, 1 otherwise.

Example:
  python scripts/check_dashboard_payloads.py dashboard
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
    a = ap.parse_args(argv)
    from aou_mondo.disclosure import assert_cells_safe
    from aou_mondo.review import assert_review_safe

    root, failures, n = Path(a.dir), [], 0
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
        try:
            if "_usage" in p.name:
                assert_cells_safe(json.loads(text)["nodes"])
            elif p.name.startswith("review"):
                assert_review_safe(json.loads(text))
            else:
                continue
        except Exception as e:  # noqa: BLE001 (any failure fails the check, with its reason)
            failures.append(f"{p}: {type(e).__name__}: {e}")
            continue
        n += 1
        print(f"safe: {p}")
    print(f"checked {n} payloads")
    for f in failures:
        print(f"FAIL: {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
