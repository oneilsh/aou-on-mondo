#!/usr/bin/env python3
"""What the HPO rung takes out of the climb, on the workbench (vocabulary only).

Builds the guarded ladder without and with the HPO rung and lists every standard
concept the HPO rung claims that would otherwise climb to a Mondo term: the code, its
HPO term, the Mondo term it climbed to, the SNOMED separation of that climb (1 = the
term's concept is the code's immediate SNOMED parent), and whether that term is a
grouping term (has Mondo children). No patient data is read.

Outputs in --out:
  hpo_claims.tsv            one row per (code, Mondo term): ids, names, level, kind.
                            Carries SNOMED concept names (licensed text): workbench only.
  hpo_claims_summary.json   counts of codes by climb level and target kind

Printed: the summary, and for each node in --nodes, the claimed codes that climbed to it
or below it, by name (`[claim]` lines).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aou_mondo import labels as L  # noqa: E402
from aou_mondo.build import Guards, build_mapping  # noqa: E402
from aou_mondo.graph import AncestorMemo  # noqa: E402
from aou_mondo.identity import HPO_VERSION, MONDO_VERSION  # noqa: E402
from aou_mondo.ladder import COUNT_SPACES  # noqa: E402
from aou_mondo.ontology import load_mondo  # noqa: E402

_KNOWN = {"out_dir": "out", "cdr": "cdr", "billing": "billing",
          "mondo_version": "mondo_version", "mondo_cache": "mondo_cache",
          "hpo_version": "hpo_version", "hpo_source": "hpo_source", "nodes": "nodes"}


def config_argv(path) -> list[str]:
    import yaml
    cfg = yaml.safe_load(Path(path).read_text()) or {}
    out = []
    for key, opt in _KNOWN.items():
        if key in cfg and cfg[key] is not None:
            v = cfg[key]
            v = ",".join(v) if isinstance(v, list) else str(v)
            out += ["--" + opt.replace("_", "-"), v]
    return out


def make_vocab(cdr, billing):
    from aou_mondo.vocab import BigQueryVocab
    return BigQueryVocab(cdr, billing)


def main(argv=None) -> int:
    sys.stdout.reconfigure(line_buffering=True)
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--config" in argv:
        i = argv.index("--config")
        argv = config_argv(argv[i + 1]) + argv[:i] + argv[i + 2:]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--cdr", default=None)
    ap.add_argument("--billing", default=None)
    ap.add_argument("--mondo-version", default=MONDO_VERSION)
    ap.add_argument("--mondo-cache", default="data/mondo")
    ap.add_argument("--hpo-version", default=HPO_VERSION)
    ap.add_argument("--hpo-source", default="mapping_commons", choices=["mapping_commons", "obo"],
                    help="SNOMED -> HPO xrefs: the pinned mapping commons file or the hp.obo xrefs")
    ap.add_argument("--nodes", default="", help="comma-separated Mondo ids to list codes for")
    a = ap.parse_args(argv)
    print(f"[claims] options: {vars(a)}")

    from aou_mondo.hpo import hpo_snomed_sssom, load_hpo_obo, parse_hpo_dag
    t0 = time.time()
    vocab = make_vocab(a.cdr, a.billing)
    mondo = load_mondo(a.mondo_version, a.mondo_cache)
    obo = load_hpo_obo(a.hpo_version, "data/hpo")
    hp_label, _ = parse_hpo_dag(obo)
    kw = dict(guards=Guards(), hpo_sssom=hpo_snomed_sssom(a.hpo_source, hpo_version=a.hpo_version),
              climb_universe="condition_occurrence")
    plain = build_mapping(mondo, vocab, rungs=COUNT_SPACES["source_climb"], **kw)
    hpo = build_mapping(mondo, vocab, rungs=COUNT_SPACES["source_climb_hpo"], **kw)
    print(f"[claims] ladders built in {time.time() - t0:.0f}s")

    claims = L.hpo_claim_rows(plain.ladder, hpo.ladder, mondo.child_adj)
    summary = L.hpo_claim_summary(claims)
    names = {}
    if len(claims):
        nm = vocab.names(sorted(set(claims["concept_id"])))
        names = {int(c): str(n) for c, n in zip(nm["concept_id"], nm["concept_name"])}
    claims["concept_name"] = [names.get(int(c), "") for c in claims["concept_id"]]
    claims["hp_labels"] = [" | ".join(hp_label.get(h, h) for h in s.split())
                           for s in claims["hp_ids"]]
    claims["mondo_label"] = [mondo.label_of.get(m, "") for m in claims["mondo_id"]]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    claims.to_csv(out / "hpo_claims.tsv", sep="\t", index=False)
    (out / "hpo_claims_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"[claims] summary: {json.dumps(summary)}")

    anc = AncestorMemo(mondo.parent_adj)
    for node in [x.strip() for x in a.nodes.split(",") if x.strip()]:
        hit = claims[[m == node or anc.is_ancestor(node, m) for m in claims["mondo_id"]]]
        print(f"[node] {node} {mondo.label_of.get(node, '')}: {hit['concept_id'].nunique()} "
              f"claimed codes")
        for r in hit.sort_values(["climb_level", "concept_name"]).itertuples(index=False):
            print(f"[claim] {node} <- level {r.climb_level} | {r.concept_name} "
                  f"({r.concept_id}) | HPO {r.hp_labels} | climbed to {r.mondo_label}")
    print(f"[claims] done in {time.time() - t0:.0f}s; wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
