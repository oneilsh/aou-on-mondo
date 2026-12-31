#!/usr/bin/env python3
"""Build the mapping explorer's neighbourhood file from the workbench export, locally.

The export is `flag_neighbourhood.json.gz` (`build_mapping.py --flag-neighbourhood`); the
Mondo side comes from the pinned Mondo release (`aou_mondo.flag_neighbourhood.dashboard_file`).
No BigQuery: concept ids, SNOMED codes, Mondo ids and Mondo labels only.

    scripts/flag_neighbourhood_payload.py --export <gz> --out dashboard/flag_neighbourhood.json
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aou_mondo.flag_neighbourhood import dashboard_file  # noqa: E402
from aou_mondo.identity import MONDO_VERSION  # noqa: E402
from aou_mondo.ontology import load_mondo  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--export", required=True, help="flag_neighbourhood.json.gz")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    nb = json.loads(gzip.decompress(Path(a.export).read_bytes()))
    built_on = nb["identity"]["mondo_version"]
    if built_on != MONDO_VERSION:
        sys.exit(f"the export was built on Mondo {built_on}, the pin is {MONDO_VERSION}")
    out = dashboard_file(nb, load_mondo(MONDO_VERSION))
    raw = json.dumps(out, separators=(",", ":")).encode()
    Path(a.out).write_bytes(raw)
    print(f"[neighbourhood] flags {len(out['flags'])}, concepts {len(out['concepts'])}, "
          f"edges {len(out['edges'])}, bytes {len(raw)}, gz bytes {len(gzip.compress(raw, 9))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
