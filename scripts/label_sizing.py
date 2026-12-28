#!/usr/bin/env python3
"""Label sizing on the workbench (BigQuery, no Spark): how the label rule changes
per-person Mondo labels and node support, for CHARMPheno's DAG-gated model.

Builds one guarded ladder per config (`--configs`, names from
`aou_mondo.labels.sizing_configs()`: rung and guard settings, e.g. era, source_climb_hpo,
source_climb_disorders, source_climb_disorders_subtype), and counts all of them over `condition_occurrence` in ONE BigQuery statement
(`labels.LABEL_SQL`). Each config is also read exact-only (no climbed labels).

Outputs in --out:
  label_sizing_summary.json   pooled figures and counts of nodes per config and per pair,
                              every person count at or under the floor shown as ≤20
                              (`labels.summary_safe`): safe to copy into the repository
  label_sizing_nodes.tsv      per-node support per config, floored (WORKBENCH ONLY: per-node
                              person counts; do not commit)

Node support thresholds (`--thresholds`, default 100: CHARMPheno's minDocsPerNode) are
scaled by the sample fraction on a `--sample-pct` trial.

Usually run through the experiment runner (`make aou-run SLUG=<slug>`), which passes
`--config <run dir>/config.yaml`.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aou_mondo import labels as L  # noqa: E402
from aou_mondo.build import build_mapping  # noqa: E402
from aou_mondo.identity import HPO_VERSION, MONDO_VERSION  # noqa: E402
from aou_mondo.ontology import load_mondo  # noqa: E402

_KNOWN = {"out_dir": "out", "cdr": "cdr", "billing": "billing",
          "mondo_version": "mondo_version", "mondo_cache": "mondo_cache",
          "hpo_version": "hpo_version", "hpo_source": "hpo_source",
          "sample_pct": "sample_pct", "max_gb": "max_gb",
          "timeout_min": "timeout_min", "thresholds": "thresholds", "configs": "configs"}


def config_argv(path) -> list[str]:
    import yaml
    cfg = yaml.safe_load(Path(path).read_text()) or {}
    out = []
    for key, opt in _KNOWN.items():
        if key in cfg and cfg[key] is not None:
            out += ["--" + opt.replace("_", "-"), str(cfg[key])]
    return out


def make_vocab(cdr, billing):
    from aou_mondo.vocab import BigQueryVocab
    return BigQueryVocab(cdr, billing)


def make_backend(cdr, billing, max_gb, timeout_min):
    from aou_mondo.vocab import BigQueryLabels
    return BigQueryLabels(cdr, billing, max_gb=max_gb, timeout_min=timeout_min)


def scaled_thresholds(thresholds, sample_pct) -> list[int]:
    """Thresholds for a sample of about `sample_pct`% of persons (at least 1)."""
    if not sample_pct:
        return [int(t) for t in thresholds]
    return [max(1, round(int(t) * int(sample_pct) / 100)) for t in thresholds]


def print_summary(safe: dict, nominal) -> None:
    print(f"[labels] persons coded {safe['persons_coded']}")
    for name, c in safe["per_config"].items():
        print(f"[labels] {name}: labelled {c['persons_labelled']} (exact "
              f"{c['persons_exact_labelled']}) | labels per labelled person "
              f"{c['labels_per_labelled_person']} (median {c['median_labels']}) | climbed "
              f"label share {c['climbed_label_share']} | terms labelled {c['terms_labelled']}")
        for T, (t, b) in zip(nominal, c["by_threshold"].items()):
            print(f"[labels]   support >= {T} (counted at {t}): nodes {b['nodes_supported']}"
                  f" | exact-only {b['nodes_supported_exact_only']} | pooled climbed-only "
                  f"share {b['pooled_climbed_only_support_share']} | nodes >50% climbed-only "
                  f"{b['nodes_climbed_only_share_over_50pct']}, >90% "
                  f"{b['nodes_climbed_only_share_over_90pct']}")
    for pair, p in safe["pairs"].items():
        nodes = " ".join(f"T{T}: -{b['nodes_only_in_first']}/+{b['nodes_only_in_second']}"
                         for T, b in zip(nominal, p["by_threshold"].values()))
        print(f"[labels] {pair}: persons whose labels differ {p['persons_label_set_differs']}"
              f" | labels only first {p['labels_only_in_first']}, only second "
              f"{p['labels_only_in_second']} | labelled only first "
              f"{p['persons_labelled_only_in_first']}, only second "
              f"{p['persons_labelled_only_in_second']} | nodes {nodes}")


def print_node_lists(safe: dict, nominal, label_of) -> None:
    """Names of the nodes that move, at the first threshold: node ids and labels only
    (every listed node is supported by at least that many persons in some config)."""
    T0 = str(next(iter(next(iter(safe["per_config"].values()))["by_threshold"])))
    name = lambda i: f"{i} {label_of.get(i, '')}"  # noqa: E731
    for pair, p in safe["pairs"].items():
        b = p["by_threshold"][T0]
        for side, key in (("only first", "ids_only_in_first"),
                          ("only second", "ids_only_in_second")):
            for i in b[key]:
                print(f"[nodes] {pair} T{nominal[0]} {side}: {name(i)}")
    for cfg, c in safe["per_config"].items():
        b = c["by_threshold"][T0]
        for i in b["ids_supported_only_with_climbed"]:
            print(f"[nodes] {cfg} T{nominal[0]} supported only with climbed: {name(i)}")


def main(argv=None) -> int:
    sys.stdout.reconfigure(line_buffering=True)
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--config" in argv:
        i = argv.index("--config")
        argv = config_argv(argv[i + 1]) + argv[:i] + argv[i + 2:]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--cdr", default=None, help="project.dataset (default $WORKSPACE_CDR)")
    ap.add_argument("--billing", default=None, help="default $GOOGLE_PROJECT")
    ap.add_argument("--mondo-version", default=MONDO_VERSION)
    ap.add_argument("--mondo-cache", default="data/mondo")
    ap.add_argument("--hpo-version", default=HPO_VERSION)
    ap.add_argument("--hpo-source", default="mapping_commons", choices=["mapping_commons", "obo"],
                    help="SNOMED -> HPO xrefs: the pinned mapping commons file or the hp.obo xrefs")
    ap.add_argument("--configs", default=",".join(L.DEFAULT_CONFIGS),
                    help=f"comma-separated labels.sizing_configs() names, at most 4 "
                         f"(default {','.join(L.DEFAULT_CONFIGS)})")
    ap.add_argument("--thresholds", default="100",
                    help="comma-separated node-support thresholds (persons)")
    ap.add_argument("--sample-pct", type=int, default=0,
                    help="count about this percent of persons (a trial run; 0 = all)")
    ap.add_argument("--max-gb", type=float, default=200.0)
    ap.add_argument("--timeout-min", type=float, default=30.0)
    a = ap.parse_args(argv)
    print(f"[labels] options: {vars(a)}")
    names = [x.strip() for x in a.configs.split(",") if x.strip()]
    unknown = [n for n in names if n not in L.sizing_configs()]
    if unknown:
        ap.error(f"unknown configs {unknown}; known: {sorted(L.sizing_configs())}")
    nominal = [int(x) for x in a.thresholds.split(",") if x.strip()]
    thresholds = scaled_thresholds(nominal, a.sample_pct)
    if a.sample_pct:
        print(f"[labels] trial on about {a.sample_pct}% of persons: thresholds {nominal} "
              f"counted at {thresholds}")

    from aou_mondo.hpo import hpo_snomed_sssom
    t0 = time.time()
    vocab = make_vocab(a.cdr, a.billing)
    mondo = load_mondo(a.mondo_version, a.mondo_cache)
    sssom = hpo_snomed_sssom(a.hpo_source, hpo_version=a.hpo_version)
    builds = {}

    def build_fn(rungs, guards):
        b = build_mapping(mondo, vocab, rungs=rungs, guards=guards, hpo_sssom=sssom,
                          climb_universe="condition_occurrence")
        builds[b.identity.key()] = b
        for k in ("n_subtype_capture_links", "n_climb_findings_dropped"):
            if k in b.report:
                print(f"[labels] {b.identity.key()}: {k} {b.report[k]}")
        gl = b.guard_log[b.guard_log["guard"] == "subtype_capture"]
        for m, lab, tc, det in sorted(set(zip(gl["mondo_id"], gl["mondo_label"],
                                              gl["standard_concept_id"], gl["detail"]))):
            anc = det.rsplit(" ", 1)[-1]
            print(f"[subtype] {m} {lab} -> {anc} {mondo.label_of.get(anc, '')} "
                  f"(standard concept {int(tc)})")
        return b
    ladders = L.config_ladders(names, build_fn)
    print(f"[labels] {len(builds)} ladders built in {time.time() - t0:.0f}s: "
          + " | ".join(builds))
    links = L.config_links(ladders)
    srcmask = L.source_mask(ladders)
    targets = {f"MONDO:{t:07d}" for t in links["target"]}
    clo = L.closure_pairs(targets, mondo.parent_adj)
    print(f"[labels] {len(links)} config links over {len(targets)} terms; closure "
          f"{len(clo)} pairs; source mask {srcmask:04b}")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    backend = make_backend(a.cdr, a.billing, a.max_gb, a.timeout_min)
    try:
        backend.load_labels(links, clo, len(ladders))
        rows = L.tidy(backend.run(L.label_sql(srcmask, a.sample_pct or None),
                                  label="labels"))
    finally:
        backend.close()
        print(f"[bq] run total: {backend.gb_billed:.1f} GB billed, "
              f"{backend.slot_hours:.2f} slot-hours")

    summary = L.summarize(rows, names, thresholds=thresholds)
    safe = L.summary_safe(summary)
    safe["nominal_thresholds"] = nominal
    safe["sample_pct"] = a.sample_pct or None
    safe["identity"] = [b.identity.as_dict() for b in builds.values()]
    (out / "label_sizing_summary.json").write_text(
        json.dumps(safe, indent=2, ensure_ascii=False) + "\n")
    L.node_table(rows, names, mondo.label_of).to_csv(out / "label_sizing_nodes.tsv",
                                                    sep="\t", index=False)
    print_summary(safe, nominal)
    print_node_lists(safe, nominal, mondo.label_of)
    print(f"[labels] done in {time.time() - t0:.0f}s; wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
