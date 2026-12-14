#!/usr/bin/env python3
"""Build the Mondo usage dashboard payloads on the workbench (BigQuery, no Spark).

Builds the ladder (`build_mapping`, `source_climb` rungs plus HPO), counts diagnoses per
(term, source code) over `condition_occurrence` in one BigQuery session
(`aou_mondo.counting`, `aou_mondo.vocab.BigQueryUsage`), and assembles the payloads in the
CHARMPheno driver's 0122 format (`aou_mondo.usage_run`). Plan:
docs/superpowers/plans/2026-12-14-usage-dashboard-phase-1.md.

Outputs (in --out):
  mondo_usage.json, hpo_usage.json      the dashboard payloads (cells at AoU bin midpoints;
                                        `assert_cells_safe` checked)
  mondo_usage_nodes.tsv, hpo_usage_nodes.tsv
  mondo_usage_summary.md                the disclosure-safe summary (counts of terms;
                                        person figures suppressed under the floor)
  identity.json                         the mapping identity tuple
  equivalence.json                      (--compare-to 0120) the figures to check against
                                        CHARMPheno exp 0120 run 2 / 0122

`--guards off` is the equivalence configuration (handoff step 3).

Usually run through the experiment runner (`make aou-run SLUG=<slug>`), which passes
`--config <run dir>/config.yaml`: every key matching an option below sets it, and `out_dir`
sets `--out`.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aou_mondo.build import GUARD_SETTINGS, GUARDS_OFF, Guards, build_mapping  # noqa: E402
from aou_mondo.identity import HPO_VERSION, MONDO_VERSION  # noqa: E402
from aou_mondo.ladder import COUNT_SPACES  # noqa: E402
from aou_mondo.ontology import load_mondo  # noqa: E402
from aou_mondo.usage_run import HpoAxis, run_usage  # noqa: E402

# CHARMPheno exp 0120 run 2 (charmpheno:main:docs/experiments/0120-mondo-usage-provenance-
# split.md), as quoted in the handoff §2a, plus the mapping-side stats of the payload it
# published (charmpheno:main:mondo-usage-dashboard/mondo_usage.json, commit 7f7883c).
# Counts of terms and catalog entries, and one cohort-wide distinct-person count.
# 0120 ran on CDR R2024Q3R8 (v8); ours is v9, so only the mapping-side figures
# (mapped terms, codes) can match closely. Its catalog figures are IN-PAYLOAD counts
# (capped at 400 codes per term), so they compare with catalog_entries_by_step_in_payload.
REFERENCE_0120 = {"cdr": "R2024Q3R8",
                  "mondo_mapped_terms": 9927, "mondo_total_codes": 10772,
                  "mondo_used_terms": 4822, "mondo_reported_terms": 3063,
                  "catalog_entries_by_step_in_payload": {"1": 5074, "2": 13595, "4": 44520},
                  "hpo_used_terms": 1347, "persons_climbed": 322454}

_FLAGS = ("hpo_first_only",)
_KNOWN = {"out_dir": "out", "cdr": "cdr", "billing": "billing", "guards": "guards",
          "mondo_version": "mondo_version", "mondo_cache": "mondo_cache",
          "hpo_version": "hpo_version", "hpo_first_only": "hpo_first_only",
          "compare_to": "compare_to", "sample_pct": "sample_pct", "max_gb": "max_gb",
          "timeout_min": "timeout_min"}


def config_argv(path) -> list[str]:
    """A runner config (YAML) as command-line options (see build_mapping.py)."""
    import yaml
    cfg = yaml.safe_load(Path(path).read_text()) or {}
    out = []
    for key, opt in _KNOWN.items():
        if key not in cfg or cfg[key] is None:
            continue
        flag = "--" + opt.replace("_", "-")
        if opt in _FLAGS:
            out += [flag] if cfg[key] else []
        else:
            out += [flag, str(cfg[key])]
    return out


def make_backend(cdr, billing, max_gb, timeout_min):
    from aou_mondo.vocab import BigQueryUsage
    return BigQueryUsage(cdr, billing, max_gb=max_gb, timeout_min=timeout_min)


def make_vocab(cdr, billing):
    from aou_mondo.vocab import BigQueryVocab
    return BigQueryVocab(cdr, billing)


def load_hpo(version):
    from aou_mondo.hpo import (hpo_data_version, load_hpo_obo, parse_hpo_dag,
                               parse_hpo_xrefs, xrefs_to_sssom)
    text = load_hpo_obo(version, "data/hpo")
    labels, parents = parse_hpo_dag(text)
    by_snomed: dict = {}
    for hp_id, hp_label, vocab, code in parse_hpo_xrefs(text):
        if vocab == "SNOMED":
            by_snomed.setdefault(code, (hp_id, hp_label))
    return xrefs_to_sssom(text), HpoAxis(labels=labels, parents=parents,
                                         by_snomed=by_snomed,
                                         version=hpo_data_version(text))


def main(argv=None) -> int:
    # the runner pipes our output through a sanitizing tee: flush line by line so progress
    # shows while the BigQuery counting runs
    sys.stdout.reconfigure(line_buffering=True)
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--config" in argv:
        i = argv.index("--config")
        argv = config_argv(argv[i + 1]) + argv[:i] + argv[i + 2:]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--cdr", default=None, help="project.dataset (default $WORKSPACE_CDR)")
    ap.add_argument("--billing", default=None, help="default $GOOGLE_PROJECT")
    ap.add_argument("--guards", choices=sorted(GUARD_SETTINGS) + ["on", "off"], default="on")
    ap.add_argument("--mondo-version", default=MONDO_VERSION)
    ap.add_argument("--mondo-cache", default="data/mondo")
    ap.add_argument("--hpo-version", default=HPO_VERSION)
    ap.add_argument("--hpo-first-only", action="store_true",
                    help="one HPO term per SNOMED code (reproduces charmpheno:main exp 0120)")
    ap.add_argument("--compare-to", choices=["none", "0120"], default="none")
    ap.add_argument("--sample-pct", type=int, default=0,
                    help="count about this percent of persons (a trial run; 0 = all)")
    ap.add_argument("--max-gb", type=float, default=200.0,
                    help="refuse any query that would bill more than this many GB")
    ap.add_argument("--timeout-min", type=float, default=30.0,
                    help="BigQuery cancels a query that runs longer than this")
    a = ap.parse_args(argv)
    print(f"[usage] options: {vars(a)}")

    t0 = time.time()
    guards = {"on": Guards(), "off": GUARDS_OFF}.get(a.guards) or GUARD_SETTINGS[a.guards]
    vocab = make_vocab(a.cdr, a.billing)
    mondo = load_mondo(a.mondo_version, a.mondo_cache)
    sssom, hpo = load_hpo(a.hpo_version)
    b = build_mapping(mondo, vocab, guards=guards, rungs=COUNT_SPACES["source_climb_hpo"],
                      hpo_sssom=sssom, hpo_first_only=a.hpo_first_only,
                      climb_universe="condition_occurrence")
    print(f"[usage] ladder built in {time.time() - t0:.0f}s: {b.identity.key()}")

    backend = make_backend(a.cdr, a.billing, a.max_gb, a.timeout_min)
    try:
        meta_base = {"mondo_version": a.mondo_version, "cdr": getattr(vocab, "cdr", None),
                     "source_table": "condition_occurrence", "hpo_version": hpo.version,
                     "identity": b.identity.as_dict()}
        if a.sample_pct:
            meta_base["sample_pct"] = a.sample_pct      # a trial: never publish these

        run = run_usage(b, mondo, vocab, backend, hpo=hpo, meta_base=meta_base,
                        generated_utc=datetime.now(timezone.utc).strftime(
                            "%Y-%m-%dT%H:%M:%SZ"), sample_pct=a.sample_pct or None)
    finally:
        backend.close()
        print(f"[bq] run total: {backend.gb_billed:.1f} GB billed, "
              f"{backend.slot_hours:.2f} slot-hours")

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, payload in run.payloads.items():
        (out / name).write_text(json.dumps(payload))
    for name, df in run.node_tsvs.items():
        df.to_csv(out / name, sep="\t", index=False)
    (out / "mondo_usage_summary.md").write_text(run.summary_md)
    (out / "identity.json").write_text(json.dumps(b.identity.as_dict(), indent=2) + "\n")
    for line in run.log:
        print(line)
    print(run.summary_md)
    if a.compare_to == "0120":
        eq = {"reference_0120": REFERENCE_0120, "ours": run.equivalence}
        (out / "equivalence.json").write_text(json.dumps(eq, indent=2) + "\n")
        for k, ref in REFERENCE_0120.items():
            print(f"[equivalence] {k}: ours {json.dumps(run.equivalence.get(k), ensure_ascii=False)} | "
                  f"0120 {json.dumps(ref)}")
    print(f"[usage] done in {time.time() - t0:.0f}s; wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
