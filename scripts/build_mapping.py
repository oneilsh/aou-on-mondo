#!/usr/bin/env python3
"""Build the guarded Mondo code ladder against the CDR's vocabulary (BigQuery) and write
it to a run directory.

Runs on an AoU workbench Jupyter VM (no Spark): BigQuery does the joins, pandas the rest
(ADR 2026-12-14-bigquery-and-pandas-not-spark). Reads `WORKSPACE_CDR` and `GOOGLE_PROJECT` from the environment unless given.

Outputs (all vocabulary-only: concept ids and Mondo / HPO ids, no patient data):
  <out>/<label>/ladder_source.tsv     source_concept_id -> Mondo term (rung 1)
  <out>/<label>/ladder_standard.tsv   standard_concept_id -> term (rungs 2-4) + climb provenance
                                      + the hierarchy flag each row inherits
  <out>/<label>/guard_log.tsv         every mapping row a guard dropped
  <out>/<label>/flags.tsv             every exact row the hierarchy test scored >= 3, with
                                      its level (flag / near) and review state
  <out>/<label>/identity.json         the mapping identity tuple
  <out>/<label>/report.json           counts of codes and terms
  <out>/guard_comparison.json         (--compare-guards) codes moved by each guard alone
                                      and by all of them, against guards off, and
                                      guards on against the guards-v2 behavior
  <out>/guards_on/sssom/*.sssom.tsv   (--sssom) the guards-on build as four SSSOM files
                                      (aou_mondo, _hpo, _climb, _excluded; issue #2, docs/sssom.md).
                                      Their sizes, raw and gzipped, go to the log: nothing
                                      is published by this script.

`--compare-hpo-source` builds once more with the hp.obo 2026-06-23 HPO xrefs and logs
how the HPO step and the standard codes change against `--hpo-source`.

`--universe` bounds which standard concepts are climbed: `all` (every standard Condition
concept, the default: a vocabulary-only table), or `condition_occurrence` /
`condition_era` (the concepts in use there; reads only DISTINCT concept ids).

Usually run through the experiment runner (`make aou-run SLUG=<slug>`), which passes
`--config <run dir>/config.yaml`: every key there that matches an option below (with
underscores) sets it, and `out_dir` sets `--out`. Options given on the command line win.

Example, by hand:
  python scripts/build_mapping.py --out /tmp/my-build --compare-guards
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dataclasses import replace  # noqa: E402

from aou_mondo.build import (GUARD_COMPARISONS, GUARD_SETTINGS, GUARDS_OFF,  # noqa: E402
                             HIERARCHY_MODES, Guards, build_mapping, mapping_stats)
from aou_mondo.identity import HPO_VERSION, MONDO_VERSION  # noqa: E402
from aou_mondo.ladder import COUNT_SPACES, compare_ladders  # noqa: E402
from aou_mondo.ontology import load_mondo  # noqa: E402


def write_build(b, d: Path):
    d.mkdir(parents=True, exist_ok=True)
    src, std = b.ladder.tables()
    src.to_csv(d / "ladder_source.tsv", sep="\t", index=False)
    std.to_csv(d / "ladder_standard.tsv", sep="\t", index=False)
    b.guard_log.to_csv(d / "guard_log.tsv", sep="\t", index=False)
    b.flags.to_csv(d / "flags.tsv", sep="\t", index=False)
    (d / "identity.json").write_text(json.dumps(b.identity.as_dict(), indent=2) + "\n")
    (d / "report.json").write_text(json.dumps(b.report, indent=2, default=str) + "\n")
    print(f"[build] {d}: {len(src)} source rows, {len(std)} standard rows, "
          f"{len(b.guard_log)} guard drops, {len(b.flags)} flag rows")


def write_sssom_files(b, vocab, mondo, hpo, a, d: Path):
    """The SSSOM export of build `b` (issue #2): vocabulary lookups, the four files, and
    their sizes and row counts in the log."""
    import gzip
    from collections import Counter
    from datetime import datetime, timezone

    from aou_mondo import guards as G
    from aou_mondo.sssom import LABELLED_VOCABULARIES, export_sssom, write_sssom
    lad = b.ladder
    isa = vocab.export_isa_edges()
    cond = vocab.export_concepts()
    identities = {int(i): (str(v), str(k)) for i, v, k in
                  zip(cond["concept_id"], cond["vocabulary_id"], cond["concept_code"])}
    need = (set(lad.source_exact) | set(lad.standard_exact) | set(lad.hpo_exact)
            | set(lad.climbed) | {int(k[3]) for k in G.EXCLUDED_MAPS_TO})
    missing = sorted(need - set(identities))
    if missing:
        extra = vocab.identities(missing)
        identities.update({int(i): (str(v), str(k)) for i, v, k in zip(
            extra["concept_id"], extra["vocabulary_id"], extra["concept_code"])})
    icd_ids = [c for c in need if identities.get(c, ("",))[0] in LABELLED_VOCABULARIES]
    names = vocab.names(icd_ids) if icd_ids else None
    icd_names = ({} if names is None else
                 {int(i): str(n) for i, n in zip(names["concept_id"], names["concept_name"])})
    hpo_labels = ({} if hpo is None else
                  {str(i): str(n) for i, n in zip(hpo["subject_id"], hpo["subject_label"])})
    files, report = export_sssom(
        b, identities, icd_names, isa.itertuples(index=False, name=None), mondo.label_of,
        hpo_labels, mondo_version=str(mondo.version), release_tag=a.release_tag,
        mapping_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    for f in files:
        p = write_sssom(f, d)
        raw = p.read_bytes()
        print(f"[sssom] {f.name}: {len(f.rows)} rows · {len(raw)} bytes · "
              f"{len(gzip.compress(raw))} bytes gzipped")
        by = Counter(f"{r or 'excluded'} {pr}" for r, pr in
                     zip(f.rows["aou_rung"], f.rows["predicate_id"]))
        print(f"[sssom] {f.name} by rung and predicate: {json.dumps(dict(sorted(by.items())))}")
        lr = f.rows["ladder_resolution"]
        if lr.ne("").any():
            print(f"[sssom] {f.name} by ladder_resolution: "
                  f"{json.dumps(dict(sorted(Counter(lr).items())))}")
    print(f"[sssom] chains: {report['chains']} · ambiguous {report['ambiguous']} · "
          f"not realised {report['unrealised']}")
    for k in report["excluded_survivors"]:
        print(f"[sssom] excluded link survives via another source code: {list(k)}")
    print(f"[sssom] wrote {d}")


_FLAGS = ("compare_guards", "hpo_first_only", "sssom", "compare_hpo_source",
          "flag_neighbourhood")


def config_argv(path) -> list[str]:
    """A runner config (YAML) as command-line options: `out_dir` -> `--out`, every
    other known key -> `--key-name value`, booleans as bare flags."""
    import yaml
    cfg = yaml.safe_load(Path(path).read_text()) or {}
    known = {"out_dir": "out", "cdr": "cdr", "billing": "billing", "space": "space",
             "universe": "universe", "mondo_version": "mondo_version",
             "mondo_cache": "mondo_cache", "hpo_version": "hpo_version",
             "hpo_source": "hpo_source",
             "hierarchy_min_unrelated": "hierarchy_min_unrelated",
             "hierarchy_mode": "hierarchy_mode", "guards": "guards",
             "compare_guards": "compare_guards", "hpo_first_only": "hpo_first_only",
             "sssom": "sssom", "release_tag": "release_tag",
             "compare_hpo_source": "compare_hpo_source",
             "flag_neighbourhood": "flag_neighbourhood"}
    out = []
    for key, opt in known.items():
        if key not in cfg or cfg[key] is None:
            continue
        flag = "--" + opt.replace("_", "-")
        if opt in _FLAGS:
            out += [flag] if cfg[key] else []
        else:
            out += [flag, str(cfg[key])]
    return out


def write_flag_neighbourhood(build, vocab, folder: Path) -> Path:
    """The provenance view's flag neighbourhoods as gzipped JSON, with the identity, and
    their size in the run log (issue: provenance view)."""
    import gzip
    from aou_mondo.flag_neighbourhood import flag_neighbourhoods, size_report
    t = time.time()
    nb = flag_neighbourhoods(build, vocab)
    nb = {"identity": {**build.identity.as_dict(), "key": build.identity.key()}, **nb}
    raw = json.dumps(nb, separators=(",", ":")).encode()
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / "flag_neighbourhood.json.gz"
    p.write_bytes(gzip.compress(raw, 9))
    print("[neighbourhood] " + json.dumps(size_report(nb))
          + f"; json bytes {len(raw)}, gz bytes {p.stat().st_size}; {time.time() - t:.0f}s")
    return p


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--config" in argv:
        i = argv.index("--config")
        argv = config_argv(argv[i + 1]) + argv[:i] + argv[i + 2:]
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--cdr", default=None, help="project.dataset (default $WORKSPACE_CDR)")
    ap.add_argument("--billing", default=None, help="default $GOOGLE_PROJECT")
    ap.add_argument("--space", default="source_climb", choices=sorted(COUNT_SPACES))
    ap.add_argument("--universe", default="all",
                    choices=["all", "condition_occurrence", "condition_era"])
    ap.add_argument("--mondo-version", default=MONDO_VERSION)
    ap.add_argument("--mondo-cache", default="data/mondo")
    ap.add_argument("--hpo-version", default=HPO_VERSION)
    ap.add_argument("--hpo-source", default="mapping_commons", choices=["mapping_commons", "obo"],
                    help="SNOMED -> HPO xrefs: the pinned mapping commons file or the hp.obo xrefs")
    ap.add_argument("--hpo-first-only", action="store_true",
                    help="one HPO term per SNOMED code (reproduces charmpheno:main exp 0120)")
    ap.add_argument("--hierarchy-min-unrelated", type=int, default=None)
    ap.add_argument("--hierarchy-mode", choices=HIERARCHY_MODES, default="flag",
                    help="flag (guards-v3) or drop (the guards-v2 behavior), for --guards on")
    ap.add_argument("--guards", choices=["on", "off"], default="on")
    ap.add_argument("--compare-guards", action="store_true",
                    help="build with guards off, each guard alone, the guards-v2 "
                         "behavior and all on; write the comparisons")
    ap.add_argument("--sssom", action="store_true",
                    help="write the guards-on build as SSSOM files (issue #2)")
    ap.add_argument("--release-tag", default="unreleased",
                    help="the GitHub release tag in the files' mapping_set_id")
    ap.add_argument("--compare-hpo-source", action="store_true",
                    help="also build with the hp.obo HPO xrefs and log the difference")
    ap.add_argument("--flag-neighbourhood", action="store_true",
                    help="write flag_neighbourhood.json.gz: the SNOMED concepts beneath each "
                         "flagged concept (ids only), and log its size")
    a = ap.parse_args(argv)
    if (a.sssom or a.compare_hpo_source) and a.guards != "on" and not a.compare_guards:
        ap.error("--sssom and --compare-hpo-source use the guards-on build")
    if a.compare_hpo_source and not COUNT_SPACES[a.space].hpo_exact:
        ap.error("--compare-hpo-source needs a --space with the HPO rung")
    print(f"[build] options: {vars(a)}")

    from aou_mondo.vocab import BigQueryVocab
    t0 = time.time()
    vocab = BigQueryVocab(a.cdr, a.billing)
    mondo = load_mondo(a.mondo_version, a.mondo_cache)
    rungs = COUNT_SPACES[a.space]
    hpo = None
    if rungs.hpo_exact:
        from aou_mondo.hpo import hpo_snomed_sssom
        hpo = hpo_snomed_sssom(a.hpo_source, hpo_version=a.hpo_version)
    on = Guards(hierarchy_mode=a.hierarchy_mode)
    if a.hierarchy_min_unrelated is not None:
        on = replace(on, hierarchy_min_unrelated=a.hierarchy_min_unrelated)
    universe = None if a.universe == "all" else a.universe
    kw = dict(rungs=rungs, hpo_sssom=hpo, hpo_first_only=a.hpo_first_only,
              climb_universe=universe)
    out = Path(a.out)
    if a.compare_guards:
        settings = [(k, replace(g, hierarchy_min_unrelated=on.hierarchy_min_unrelated))
                    for k, g in GUARD_SETTINGS.items()]
    else:
        settings = [(f"guards_{a.guards}", on if a.guards == "on" else GUARDS_OFF)]
    builds = {}
    for label, g in settings:
        builds[label] = b = build_mapping(mondo, vocab, guards=g, **kw)
        write_build(b, out / label)
        print(f"[build] {label}: " + json.dumps(
            {k: v for k, v in b.report.items() if isinstance(v, int)}))
    if a.compare_guards:
        comparison = {}
        pairs = ([("guards_off", lb) for lb in builds if lb != "guards_off"]
                 + list(GUARD_COMPARISONS))
        for before, after in pairs:
            d = compare_ladders(builds[before].ladder, builds[after].ladder)
            changed = d.pop("changed")
            d["changed_codes"] = {str(c): [list(x) if x else None for x in v]
                                  for c, v in changed.items()}
            key = after if before == "guards_off" else f"{after}_vs_{before}"
            comparison[key] = d
            print(f"[compare] {after} vs {before}, standard codes: " + json.dumps(
                {k: d[k] for k in ("unchanged", "retargeted", "lost", "gained")}))
        (out / "guard_comparison.json").write_text(json.dumps(comparison, indent=2) + "\n")
    last = builds[settings[-1][0]]
    print(f"[flags] {settings[-1][0]}: " + json.dumps(
        {k: v for k, v in last.report.items() if k.startswith(("n_hierarchy", "hierarchy_",
                                                               "n_flagged", "flagged_"))}))
    # The review queue: flagged links nobody has reviewed, and SNOMED (declared) links,
    # whose remedy is an xref exclusion.
    f = last.flags
    for r in f[(f["level"] == "flag") & f["review"].isin(["pending", "declared"])
               & ~f["snomed_twin"].astype(bool)].itertuples():
        print(f"[flag] {r.review} {r.mondo_id} {r.mondo_label} | {r.source_vocabulary_id} "
              f"{r.source_concept_code} -> {r.standard_concept_id} {r.standard_concept_name}"
              f" (unrelated {r.n_unrelated})")
    st = mapping_stats(last, mondo)
    (out / settings[-1][0] / "mapping_stats.json").write_text(json.dumps(st, indent=2) + "\n")
    for k, v in st.items():
        print(f"[stats] {k}: {json.dumps(v)}")
    if a.flag_neighbourhood:
        write_flag_neighbourhood(last, vocab, out / settings[-1][0])
    if a.sssom:
        write_sssom_files(builds["guards_on"], vocab, mondo, hpo, a,
                          out / "guards_on" / "sssom")
    if a.compare_hpo_source:
        from aou_mondo.hpo import hpo_snomed_sssom
        obo = build_mapping(mondo, vocab, guards=dict(settings)["guards_on"],
                            **{**kw, "hpo_sssom": hpo_snomed_sssom(
                                "obo", hpo_version=a.hpo_version)})
        new = builds["guards_on"]
        print(f"[hpo-source] hpo_exact codes: obo {len(obo.ladder.hpo_exact)} · "
              f"{a.hpo_source} {len(new.ladder.hpo_exact)}")
        d = compare_ladders(obo.ladder, new.ladder)
        print(f"[hpo-source] standard codes obo -> {a.hpo_source}: " + json.dumps(
            {k: d[k] for k in ("unchanged", "retargeted", "lost", "gained")}))
    print(f"[build] identity: {builds[settings[-1][0]].identity.key()}")
    print(f"[build] done in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
