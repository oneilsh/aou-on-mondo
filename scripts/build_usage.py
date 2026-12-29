#!/usr/bin/env python3
"""Build the Mondo usage dashboard payloads on the workbench (BigQuery, no Spark).

For each strategy (a guard setting), builds the ladder (`build_mapping`, `source_climb`
rungs plus HPO), counts diagnoses per (term, source code) over `condition_occurrence` in
one BigQuery query (`aou_mondo.counting`, `aou_mondo.vocab.BigQueryUsage`), and assembles
the payloads in the CHARMPheno driver's 0122 format (`aou_mondo.usage_run`). Plans:
docs/superpowers/plans/2026-12-14-usage-dashboard-phase-1.md and -phase-2.md.

Outputs, per strategy (in --out, or in --out/<strategy>/ with --strategies):
  mondo_usage.json, hpo_usage.json      the dashboard payloads (cells at AoU bin midpoints;
                                        `assert_cells_safe` checked)
  mondo_usage_nodes.tsv, hpo_usage_nodes.tsv
  mondo_usage_summary.md                the disclosure-safe summary (counts of terms;
                                        person figures suppressed under the floor)
  identity.json                         the mapping identity tuple
  equivalence.json                      (--compare-to 0120) the figures to check against
                                        CHARMPheno exp 0120 run 2 / 0122

And in --out:
  review.json                           (strategy aou_mondo counted, with flags) the link-
                                        review queue: flagged links and their impact
                                        (`aou_mondo.review`; tripwire checked)
  review.html                           the page with the release payload and the queue
                                        embedded, for triage on the workbench
  dashboard_payloads.zip                (one strategy) mondo_usage.json and hpo_usage.json
                                        zipped, for one download; not review.json (a
                                        workbench tool), never review.html
  strategies.json                       (several strategies) figures side by side

`--focus-terms MONDO:...,...` prints, per strategy, each Mondo label's links, the OHDSI
standard concepts it shares with other labels, and its published count (`[focus]`); with
strategies aou_mondo and aou_mondo_v5, `[returned]` lines list the Mondo labels guards-v6
brought back (issue #1). Console only: the focus lines carry concept names.

`--guards off` alone is phase 1's equivalence configuration (handoff step 3).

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

from collections import Counter  # noqa: E402

from aou_mondo import review as R  # noqa: E402
from aou_mondo.build import GUARD_SETTINGS, GUARDS_OFF, Guards, build_mapping  # noqa: E402
from aou_mondo.identity import HPO_VERSION, MONDO_VERSION  # noqa: E402
from aou_mondo.ladder import COUNT_SPACES  # noqa: E402
from aou_mondo.ontology import load_mondo  # noqa: E402
from aou_mondo.usage_run import (HpoAxis, focus_lines, returned_lines,  # noqa: E402
                                 run_usage)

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

# The link sets the dashboard compares (spec "A link set (strategy)").
STRATEGIES = {"aou_mondo": Guards(), "aou_mondo_guards_off": GUARDS_OFF,
              "aou_mondo_v2": GUARD_SETTINGS["guards_v2_equivalent"],
              # guards-v5: mondo2omop's disease filter, before guards-v6 (issue #1)
              "aou_mondo_v5": GUARD_SETTINGS["guards_v5_equivalent"]}

# The files the dashboard publishes, zipped together by a run that writes them at the top
# of --out (one strategy). Not review.json (the review queue is a workbench tool, issue #10)
# and never review.html (it carries concept names).
PUBLISHED_PAYLOADS = ("mondo_usage.json", "hpo_usage.json")

_FLAGS = ("hpo_first_only",)
_KNOWN = {"out_dir": "out", "cdr": "cdr", "billing": "billing", "guards": "guards",
          "mondo_version": "mondo_version", "mondo_cache": "mondo_cache",
          "hpo_version": "hpo_version", "hpo_source": "hpo_source",
          "hpo_first_only": "hpo_first_only",
          "compare_to": "compare_to", "sample_pct": "sample_pct", "max_gb": "max_gb",
          "timeout_min": "timeout_min", "strategies": "strategies",
          "focus_terms": "focus_terms"}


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


def load_hpo(version, source="mapping_commons"):
    """The SNOMED -> HPO mapping set (`source`, `hpo.HPO_SOURCES`) and the HPO axis: the
    hierarchy from `hp.obo` `version`, the SNOMED codes from the mapping set (first HPO
    phenotype per code)."""
    from aou_mondo.hpo import (VOCAB_OF_SSSOM_PREFIX, hpo_data_version, hpo_snomed_sssom,
                               load_hpo_obo, parse_hpo_dag)
    text = load_hpo_obo(version, "data/hpo")
    labels, parents = parse_hpo_dag(text)
    sssom = hpo_snomed_sssom(source, hpo_version=version)
    by_snomed: dict = {}
    for hp_id, hp_label, obj in zip(sssom["subject_id"], sssom["subject_label"],
                                    sssom["object_id"]):
        prefix, _, code = str(obj).partition(":")
        if VOCAB_OF_SSSOM_PREFIX.get(prefix.upper()) == "SNOMED":
            by_snomed.setdefault(code, (str(hp_id), str(hp_label)))
    return sssom, HpoAxis(labels=labels, parents=parents, by_snomed=by_snomed,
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
    ap.add_argument("--guards", choices=sorted(GUARD_SETTINGS) + ["on", "off"], default="on",
                    help="the one strategy counted when --strategies is not given")
    ap.add_argument("--strategies", default=None,
                    help="comma-separated strategies to count, each into <out>/<name>/ "
                         f"(known: {', '.join(STRATEGIES)})")
    ap.add_argument("--mondo-version", default=MONDO_VERSION)
    ap.add_argument("--mondo-cache", default="data/mondo")
    ap.add_argument("--hpo-version", default=HPO_VERSION)
    ap.add_argument("--hpo-source", default="mapping_commons", choices=["mapping_commons", "obo"],
                    help="SNOMED -> HPO xrefs: the pinned mapping commons file or the hp.obo xrefs")
    ap.add_argument("--hpo-first-only", action="store_true",
                    help="one HPO term per SNOMED code (reproduces charmpheno:main exp 0120)")
    ap.add_argument("--compare-to", choices=["none", "0120"], default="none")
    ap.add_argument("--focus-terms", default=None,
                    help="comma-separated Mondo ids: print each one's links, shared OHDSI "
                         "standard concepts and published count per strategy ([focus])")
    ap.add_argument("--sample-pct", type=int, default=0,
                    help="count about this percent of persons (a trial run; 0 = all)")
    ap.add_argument("--max-gb", type=float, default=200.0,
                    help="refuse any query that would bill more than this many GB")
    ap.add_argument("--timeout-min", type=float, default=30.0,
                    help="BigQuery cancels a query that runs longer than this")
    a = ap.parse_args(argv)
    print(f"[usage] options: {vars(a)}")

    t0 = time.time()
    if a.strategies:
        names = [x.strip() for x in a.strategies.split(",") if x.strip()]
        unknown = [x for x in names if x not in STRATEGIES]
        if unknown:
            ap.error(f"unknown strategies {unknown}; known: {sorted(STRATEGIES)}")
        plan = [(x, STRATEGIES[x], True) for x in names]
    else:                                # phase 1: one strategy from --guards, in --out
        g = {"on": Guards(), "off": GUARDS_OFF}.get(a.guards) or GUARD_SETTINGS[a.guards]
        plan = [("aou_mondo" if a.guards == "on" else f"guards_{a.guards}", g, False)]
    vocab = make_vocab(a.cdr, a.billing)
    mondo = load_mondo(a.mondo_version, a.mondo_cache)
    if a.compare_to == "0120" and a.hpo_source != "obo":
        # exp 0120 read the hp.obo xrefs; the default source changed with issue #2
        print("[build] --compare-to 0120: HPO xrefs from hp.obo (as exp 0120), not "
              f"{a.hpo_source}")
        a.hpo_source = "obo"
    sssom, hpo = load_hpo(a.hpo_version, a.hpo_source)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    from aou_mondo.identity import cdr_label
    # published; never the dataset id. The run's date when the CDR gives no release date.
    cdr = cdr_label(vocab.cdr_release_date(), queried=stamp[:10])
    print(f"[usage] CDR: {cdr}")

    done = {}                            # strategy -> (build, run)
    backend = make_backend(a.cdr, a.billing, a.max_gb, a.timeout_min)
    try:
        for name, guards, subdir in plan:
            t1 = time.time()
            b = build_mapping(mondo, vocab, guards=guards,
                              rungs=COUNT_SPACES["source_climb_hpo"], hpo_sssom=sssom,
                              hpo_first_only=a.hpo_first_only,
                              climb_universe="condition_occurrence")
            print(f"[usage] {name}: ladder built in {time.time() - t1:.0f}s: "
                  f"{b.identity.key()}")
            meta_base = {"mondo_version": a.mondo_version,
                         "cdr": cdr,
                         "source_table": "condition_occurrence", "hpo_version": hpo.version,
                         "identity": b.identity.as_dict(), "strategy": name}
            if a.sample_pct:
                meta_base["sample_pct"] = a.sample_pct      # a trial: never publish these
            run = run_usage(b, mondo, vocab, backend, hpo=hpo, meta_base=meta_base,
                            generated_utc=stamp, sample_pct=a.sample_pct or None)
            _write_strategy(out / name if subdir else out, b, run)
            done[name] = (b, run)
    finally:
        backend.close()
        print(f"[bq] run total: {backend.gb_billed:.1f} GB billed, "
              f"{backend.slot_hours:.2f} slot-hours")

    first_build, first_run = done[plan[0][0]]
    for line in first_run.log:
        print(line)
    print(first_run.summary_md)

    # --- the review queue: flagged links of the guards-on build, with impact ------------
    if "aou_mondo" in done and len(done["aou_mondo"][0].flags):
        b_on, r_on = done["aou_mondo"]
        off = done.get("aou_mondo_guards_off")
        review = R.review_payload(
            b_on.flags, meta={"identity": b_on.identity.as_dict(), "generated_utc": stamp,
                              "cdr": cdr,
                              **({"sample_pct": a.sample_pct} if a.sample_pct else {})},
            release=(r_on.cells, b_on.ladder),
            unguarded=(off[1].cells, off[0].ladder) if off else None,
            guard_log=b_on.guard_log)
        R.assert_review_safe(review)
        (out / "review.json").write_text(json.dumps(review, ensure_ascii=False))
        # review.html stays on the workbench: it alone carries the concept names
        # (SNOMED CT text is licensed; review.json may be published and has none)
        page_payload = r_on.payloads["mondo_usage.json"]
        names = _concept_names(vocab, page_payload)
        print(f"[review] review.html: {len(names)} concept names (workbench only)")
        (out / "review.html").write_text(_inline_page(
            page_payload, R.with_concept_names(review, b_on.flags), names=names))
        rows = review["rows"]
        by = Counter((r["level"], r["review"]) for r in rows)
        print(f"[review] {len(rows)} flagged link rows: " + ", ".join(
            f"{lvl}/{rv} {n}" for (lvl, rv), n in sorted(by.items())))
        flagged = [r for r in rows if r["level"] == "flag" and r["impact"]]
        gone = Counter((r["review"], ",".join(r.get("removed_by") or ["?"])) for r in rows
                       if r.get("in_release") is False)
        print("[review] rows whose link is not in the release (state, removed by): " +
              (", ".join(f"{rv}/{g} {n}" for (rv, g), n in sorted(gone.items())) or "none"))
        print(f"[review] flag-level rows with codes riding on them: "
              f"{sum(1 for r in flagged if r['impact']['codes'])} of {len(flagged)}")

    # --- the publishable payloads, zipped for one download (never review.html) ----------
    publish = [f for f in PUBLISHED_PAYLOADS if (out / f).exists()]
    if publish:
        import zipfile
        zp = out / "dashboard_payloads.zip"
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            for f in publish:
                z.write(out / f, arcname=f)
        print(f"[usage] dashboard_payloads.zip: {', '.join(publish)} · "
              f"{zp.stat().st_size} bytes")

    # --- strategies side by side (counts of terms and codes; pooled persons floored) ---
    if len(done) > 1:
        cmp = {name: _strategy_stats(b, r) for name, (b, r) in done.items()}
        (out / "strategies.json").write_text(json.dumps(cmp, indent=2,
                                                        ensure_ascii=False) + "\n")
        for name, st in cmp.items():
            print(f"[strategy] {name}: " + json.dumps(st, ensure_ascii=False))

    # --- focus terms and the labels guards-v6 brought back (issue #1) ----------------
    nodes_of = {n: r.payloads["mondo_usage.json"]["nodes"] for n, (_b, r) in done.items()}
    if a.focus_terms:
        terms = [x.strip() for x in a.focus_terms.split(",") if x.strip()]
        for name, (b, _r) in done.items():
            for line in focus_lines(name, b, nodes_of[name], terms, mondo.label_of):
                print(line)
    if "aou_mondo" in done and "aou_mondo_v5" in done:
        for line in returned_lines("aou_mondo", done["aou_mondo"][0], nodes_of["aou_mondo"],
                                   "aou_mondo_v5", done["aou_mondo_v5"][0], mondo.label_of):
            print(line)

    if a.compare_to == "0120":
        eq = {"reference_0120": REFERENCE_0120, "ours": first_run.equivalence}
        (out / "equivalence.json").write_text(json.dumps(eq, indent=2) + "\n")
        for k, ref in REFERENCE_0120.items():
            print(f"[equivalence] {k}: ours "
                  f"{json.dumps(first_run.equivalence.get(k), ensure_ascii=False)} | "
                  f"0120 {json.dumps(ref)}")
    print(f"[usage] done in {time.time() - t0:.0f}s; wrote {out}")
    return 0


def payload_concept_ids(payload: dict) -> set:
    """Every concept id a payload shows: its identity table, each term's standard
    concepts, and each code's own, standard and climb-path concepts."""
    ids = {int(k) for k in (payload.get("concepts") or {})}
    for nd in payload.get("nodes", ()):
        ids.update(int(c) for c in nd.get("std_concepts") or ())
        for c in list(nd.get("codes") or ()) + list(nd.get("source_codes") or ()):
            for k in ("id", "std"):
                if c.get(k) is not None:
                    ids.add(int(c[k]))
            ids.update(int(x) for x in c.get("path") or ())
    return ids


def _concept_names(vocab, payload: dict) -> dict:
    """`{concept_id: name}` for the page's concepts. Licensed text (SNOMED CT): for the
    workbench-only review.html alone."""
    ids = payload_concept_ids(payload)
    if not ids or not hasattr(vocab, "names"):
        return {}
    df = vocab.names(sorted(ids))
    return {str(int(c)): str(n) for c, n in zip(df["concept_id"], df["concept_name"])
            if n is not None and n == n}


def _inline_page(payload: dict, review: dict, names: dict | None = None) -> str:
    """The dashboard page with the release payload and the review queue embedded: one
    file to open on the workbench (Jupyter: open it and choose "Trust HTML") for triage,
    without a server. The Mondo axis only (the HPO axis is fetched, not embedded).
    `names` ({concept_id: name}) fills the concept-names slot: licensed text, so the
    result never leaves the workbench."""
    page = (Path(__file__).resolve().parent.parent / "dashboard" / "index.html").read_text()

    def blob(d):                          # JSON inside <script>: no "</" may close it
        return json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    for tag, d in (("mondo-data", payload), ("review-data", review),
                   ("concept-names", names)):
        if d is None:
            continue
        old = f'<script id="{tag}" type="application/json">null</script>'
        if page.count(old) != 1:
            raise RuntimeError(f"dashboard/index.html: no single {tag} slot")
        page = page.replace(old, f'<script id="{tag}" type="application/json">'
                                 f'{blob(d)}</script>')
    return page


def _write_strategy(out: Path, b, run) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, payload in run.payloads.items():
        (out / name).write_text(json.dumps(payload))
    for name, df in run.node_tsvs.items():
        df.to_csv(out / name, sep="\t", index=False)
    (out / "mondo_usage_summary.md").write_text(run.summary_md)
    (out / "identity.json").write_text(json.dumps(b.identity.as_dict(), indent=2) + "\n")


def _strategy_stats(b, run) -> dict:
    """One strategy's comparable figures: counts of terms, codes and links, and the
    pooled persons-climbed figure as published (floored)."""
    eq = run.equivalence
    return {"guard_version": b.identity.guard_version, "guards": list(b.identity.guards),
            "mapped_terms": eq["mondo_mapped_terms"], "used_terms": eq["mondo_used_terms"],
            "reported_terms": eq["mondo_reported_terms"],
            "catalog_entries_by_step": eq["catalog_entries_by_step"],
            "standard_exact_links": sum(len(v) for v in b.ladder.standard_exact.values()),
            "climbed_codes": len(b.ladder.climbed),
            "flagged_links_in_release_by_review":
                b.report.get("flagged_links_in_release_by_review", {}),
            "hpo_used_terms": eq["hpo_used_terms"],
            "persons_climbed": eq["persons_climbed"]}

if __name__ == "__main__":
    sys.exit(main())
