#!/usr/bin/env python3
"""Write the SSSOM export of the synthetic test world (tests/synthetic.py) to a local
folder, to read the file format before any workbench run (issue #2).

The synthetic world's codes are invented (`SCTID:s1001`, ...), so the files show the
format, not real mappings. Nothing here reads BigQuery or patient data.

Example:
  python scripts/sssom_sample.py --out runs/sssom-sample
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default="runs/sssom-sample")
    a = ap.parse_args(argv)

    import synthetic as W  # tests/synthetic.py
    from aou_mondo.build import Guards, build_mapping
    from aou_mondo.hpo import parse_commons_sssom
    from aou_mondo.ladder import COUNT_SPACES
    from aou_mondo.sssom import export_sssom, write_sssom

    hpo = parse_commons_sssom(W.HPO_COMMONS_SSSOM)
    vocab, mondo = W.vocab(), W.mondo()
    # min_unrelated 3: the synthetic GI capture has 3 unrelated labels, so a flag shows
    b = build_mapping(mondo, vocab, guards=Guards(hierarchy_min_unrelated=3),
                      rungs=COUNT_SPACES["source_climb_hpo"], hpo_sssom=hpo)
    c = W.vocab_frames()[0]
    identities = {int(i): (v, k) for i, v, k in
                  zip(c.concept_id, c.vocabulary_id, c.concept_code)}
    icd_names = {int(i): n for i, v, n in zip(c.concept_id, c.vocabulary_id,
                                              c.concept_name) if v in ("ICD10CM", "ICD9CM")}
    files, report = export_sssom(
        b, identities, icd_names,
        vocab.condition_isa_edges().itertuples(index=False, name=None),
        mondo.label_of, dict(zip(hpo.subject_id, hpo.subject_label)),
        mondo_version=mondo.version, release_tag="synthetic-sample",
        mapping_date="2026-12-28")
    for f in files:
        print(f"[sample] {write_sssom(f, a.out)}: {len(f.rows)} rows")
    print(f"[sample] report: {report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
