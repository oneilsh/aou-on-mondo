#!/usr/bin/env python3
"""Synthetic review-queue sample for the dashboard (no patient data).

Reads `dashboard/mondo_usage.sample.json` (real Mondo hierarchy, synthetic counts), picks
terms that carry `same_as` codes and standard concepts, and invents flags for them: a
seeded score, level and review state per (term, code, standard concept), and a seeded
impact made of bin midpoints. Writes the term flags back into the sample payload (`flag`
on nodes) and the rows to `dashboard/review.sample.json`, both marked SAMPLE. Every figure
here is invented; only the Mondo ids, labels and the codes' identities are real.

    python3 scripts/make_review_sample.py
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from aou_mondo.review import REVIEW_COLUMNS, assert_review_safe, term_flags  # noqa: E402

SAMPLE = ROOT / "dashboard" / "mondo_usage.sample.json"
OUT = ROOT / "dashboard" / "review.sample.json"


def d_nodes():
    return [n for n in json.loads(SAMPLE.read_text())["nodes"] if n.get("kind") != "root"]


def main() -> int:
    rnd = random.Random(20261214)
    rnd_u = random.Random(14)             # the listed terms; separate, so the rest holds still
    pool = [(n["id"], n["label"]) for n in d_nodes()]
    d = json.loads(SAMPLE.read_text())
    rows = []
    terms = [n for n in d["nodes"] if n.get("codes") and n.get("std_concepts")
             and n.get("kind") != "root"]
    for n in terms[::9][:90]:
        for c in n["codes"][:2]:
            std = n["std_concepts"][0]
            score = rnd.choice([3, 4, 6, 8, 10, 12, 15, 22, 31, 48])
            level = "flag" if score >= 10 else "near"
            if c["vocab"] == "SNOMED":
                review = "declared"
            else:
                review = rnd.choices(["pending", "kept", "excluded"], [6, 2, 1])[0]
            codes = rnd.randint(0, 12)
            exact = min(codes, rnd.randint(0, 3))
            diag = sum(20 * rnd.choice([1, 1, 1, 2, 3, 6, 15]) - 10 for _ in range(codes))
            rows.append({
                "mondo_id": n["id"], "mondo_label": n["label"],
                "source_vocabulary_id": c["vocab"], "source_concept_id": c.get("id"),
                "source_concept_code": str(c["code"]), "standard_concept_id": int(std),
                "n_unrelated": score, "level": level, "snomed_twin": c["vocab"] != "SNOMED"
                and rnd.random() < 0.3, "review": review,
                "in_release": review != "excluded",
                "unrelated": [list(t) for t in rnd_u.sample(pool, min(score, 25))],
                "impact": {"codes": codes, "codes_exact": exact, "codes_climbed": codes - exact,
                           "diagnoses": diag},
                "impact_from": "aou_mondo" if review != "excluded" else "aou_mondo_guards_off",
            })
    rows.sort(key=lambda r: (-r["impact"]["diagnoses"] * r["n_unrelated"], r["mondo_id"]))
    review = {"meta": {"sample": True, "label": "SAMPLE DATA: synthetic flags and impact",
                       "identity": {"guard_version": "guards-v3 (sample)"}, "min_cell": 20},
              "rows": rows}
    assert_review_safe(review)
    flags = pd.DataFrame([{k: r[k] for k in REVIEW_COLUMNS} for r in rows])
    tf = term_flags(flags)
    for n in d["nodes"]:
        n.pop("flag", None)
        if n["id"] in tf:
            n["flag"] = tf[n["id"]]
    SAMPLE.write_text(json.dumps(d, separators=(",", ":")))
    OUT.write_text(json.dumps(review, ensure_ascii=False, separators=(",", ":")))
    print(f"{len(rows)} sample rows on {len(tf)} terms -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
