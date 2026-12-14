"""Counting diagnoses on the ladder: the links, the SQL, and a pandas reference.

Replaces the Spark tiers of `charmpheno:main:analysis/cloud/mondo_usage_cloud.py`
(`source_climb` branch and `catalog_steps_df` / `code_std_df` / `rolled_up_only_persons`,
commit 7f7883c). Plan: docs/superpowers/plans/2026-12-14-usage-dashboard-phase-1.md.

A condition row resolves by its (source, standard) concept pair, as `CodeLadder.resolve`
does: a source-keyed link (step 1) wins; otherwise the standard-keyed links apply (steps 2
to 4; the ladder's tables are already disjoint by precedence). The row's **origin** is its
source concept, or its standard concept when no source concept was recorded (null or 0).

A **cell** is one (axis, target, origin): the distinct persons with a row through that
origin resolving to that target. Its **step** is the lowest step among those rows (a code
reaching a term directly on some rows and by climbing on others is a direct code there),
and its **std** is the standard concept those rows went through at that step, the one with
the most persons (tie: lowest id), with `multi_std` when there were several.

The SQL is plain enough to run unchanged on BigQuery and DuckDB (the tests). `{t:name}`
placeholders are filled by the backend with a table reference: a CDR table
(`condition_occurrence`, `person`, `concept`) or a temp table (`links`, `hits`).
Everything here is pure; nothing patient-level is returned except per-cell and per-concept
counts, which stay on the workbench until they pass through `publish_cell`.
"""
from __future__ import annotations

import pandas as pd

LINK_COLUMNS = ["key_kind", "concept_id", "axis", "target", "step"]


def fill_tables(sql: str, table) -> str:
    """Replace each `{t:name}` placeholder with `table(name)`."""
    import re
    return re.sub(r"\{t:([a-z_]+)\}", lambda m: table(m.group(1)), sql)


def link_rows(ladder) -> pd.DataFrame:
    """The ladder as link rows `(key_kind, concept_id, axis, target, step)`: `source` rows
    for rung 1, `standard` rows for rungs 2 to 4, only for rungs switched on."""
    r = ladder.rungs
    rows = []
    if r.source_exact:
        rows += [("source", c, "mondo", t, 1) for c, ts in ladder.source_exact.items()
                 for t in ts]
    if r.standard_exact:
        rows += [("standard", c, "mondo", t, 2) for c, ts in ladder.standard_exact.items()
                 for t in ts]
    if r.hpo_exact:
        rows += [("standard", c, "hpo", t, 3) for c, ts in ladder.hpo_exact.items()
                 if c not in ladder.standard_exact for t in ts]
    if r.climb:
        rows += [("standard", c, "mondo", t, 4) for c, ts in ladder.climbed.items()
                 if c not in ladder.standard_exact and c not in ladder.hpo_exact for t in ts]
    df = pd.DataFrame(rows, columns=LINK_COLUMNS)
    return df.astype({"concept_id": "int64", "step": "int64"}).sort_values(
        LINK_COLUMNS).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# SQL                                                                          #
# --------------------------------------------------------------------------- #
COND_SQL = """
    SELECT person_id, condition_source_concept_id AS src, condition_concept_id AS std
    FROM {t:condition_occurrence}
    WHERE condition_source_concept_id IS NOT NULL OR condition_concept_id IS NOT NULL"""

# Every (row, target) attribution: the temp table `hits`.
HITS_SQL = f"""
    WITH cond AS ({COND_SQL}),
    src_ids AS (SELECT DISTINCT concept_id FROM {{t:links}} WHERE key_kind = 'source')
    SELECT c.person_id, c.src AS origin, l.axis, l.target, l.step, c.std AS k_std
    FROM cond c JOIN {{t:links}} l ON l.key_kind = 'source' AND l.concept_id = c.src
    UNION ALL
    SELECT c.person_id,
           CASE WHEN c.src IS NOT NULL AND c.src <> 0 THEN c.src ELSE c.std END AS origin,
           l.axis, l.target, l.step, c.std AS k_std
    FROM cond c JOIN {{t:links}} l ON l.key_kind = 'standard' AND l.concept_id = c.std
    WHERE c.src IS NULL OR c.src NOT IN (SELECT concept_id FROM src_ids)"""

# One row per cell: (axis, target, origin, step, n, std, n_std).
CELLS_SQL = """
    WITH steps AS (
      SELECT axis, target, origin, MIN(step) AS step, COUNT(DISTINCT person_id) AS n
      FROM {t:hits} GROUP BY axis, target, origin),
    by_std AS (
      SELECT h.axis, h.target, h.origin, h.k_std, COUNT(DISTINCT h.person_id) AS np
      FROM {t:hits} h JOIN steps s
        ON h.axis = s.axis AND h.target = s.target AND h.origin = s.origin
       AND h.step = s.step
      WHERE h.k_std IS NOT NULL
      GROUP BY h.axis, h.target, h.origin, h.k_std),
    ranked AS (
      SELECT axis, target, origin, k_std,
             ROW_NUMBER() OVER (PARTITION BY axis, target, origin
                                ORDER BY np DESC, k_std ASC) AS rn,
             COUNT(*) OVER (PARTITION BY axis, target, origin) AS n_std
      FROM by_std)
    SELECT s.axis, s.target, s.origin, s.step, s.n, r.k_std AS std, r.n_std
    FROM steps s LEFT JOIN ranked r
      ON r.axis = s.axis AND r.target = s.target AND r.origin = s.origin AND r.rn = 1"""

# Cohort-wide figures: single distinct-person counts (never sums of cells).
SURVEY_SQL = {
    # distinct persons with a row at each step, by axis (the driver's tier persons)
    "persons_by_step": """
        SELECT axis, step, COUNT(DISTINCT person_id) AS n FROM {t:hits} GROUP BY axis, step""",
    # distinct persons on any target, by axis
    "persons_by_axis": """
        SELECT axis, COUNT(DISTINCT person_id) AS n FROM {t:hits} GROUP BY axis""",
    # distinct persons reaching >= 1 Mondo term ONLY through codes whose step there is 4
    "persons_rolled_up_only": """
        WITH steps AS (
          SELECT target, origin, MIN(step) AS step FROM {t:hits}
          WHERE axis = 'mondo' GROUP BY target, origin),
        per AS (
          SELECT h.person_id, h.target, MIN(s.step) AS best
          FROM {t:hits} h JOIN steps s ON h.target = s.target AND h.origin = s.origin
          WHERE h.axis = 'mondo' GROUP BY h.person_id, h.target)
        SELECT COUNT(DISTINCT person_id) AS n FROM per WHERE best = 4""",
    "persons_coded": f"""
        WITH cond AS ({COND_SQL}) SELECT COUNT(DISTINCT person_id) AS n FROM cond""",
    "persons_total": """
        SELECT COUNT(DISTINCT person_id) AS n FROM {t:person}""",
    # distinct source codes of rows no rung resolved, by vocabulary (identity counts)
    "unmatched_codes_by_vocab": f"""
        WITH cond AS ({COND_SQL}),
        src_ids AS (SELECT DISTINCT concept_id FROM {{t:links}} WHERE key_kind = 'source'),
        std_ids AS (SELECT DISTINCT concept_id FROM {{t:links}} WHERE key_kind = 'standard'),
        unm AS (
          SELECT DISTINCT c.src FROM cond c
          WHERE (c.src IS NULL OR c.src NOT IN (SELECT concept_id FROM src_ids))
            AND (c.std IS NULL OR c.std NOT IN (SELECT concept_id FROM std_ids)))
        SELECT k.vocabulary_id, COUNT(DISTINCT u.src) AS codes
        FROM unm u LEFT JOIN {{t:concept}} k ON k.concept_id = u.src
        GROUP BY k.vocabulary_id""",
    # distinct persons per standard concept (the HPO probe ranks and sums these; never
    # emitted per concept)
    "persons_by_std": f"""
        WITH cond AS ({COND_SQL})
        SELECT std, COUNT(DISTINCT person_id) AS np FROM cond
        WHERE std IS NOT NULL AND std <> 0 GROUP BY std""",
}


# --------------------------------------------------------------------------- #
# Pandas reference (the specification the SQL is tested against)              #
# --------------------------------------------------------------------------- #
def hits_frame(cond: pd.DataFrame, links: pd.DataFrame) -> pd.DataFrame:
    """`HITS_SQL` in pandas. `cond`: condition_occurrence columns `person_id`,
    `condition_source_concept_id`, `condition_concept_id` (None for null)."""
    c = cond.rename(columns={"condition_source_concept_id": "src",
                             "condition_concept_id": "std"})
    c = c[c["src"].notna() | c["std"].notna()]
    src_l = links[links["key_kind"] == "source"]
    std_l = links[links["key_kind"] == "standard"]
    src_ids = set(src_l["concept_id"])
    out = []
    for p, s, d in zip(c["person_id"], c["src"], c["std"]):
        s = None if pd.isna(s) else int(s)
        d = None if pd.isna(d) else int(d)
        if s is not None and s in src_ids:
            out += [(p, s, a, t, st, d) for a, t, st in
                    src_l.loc[src_l["concept_id"] == s, ["axis", "target", "step"]].values]
            continue
        origin = s if s not in (None, 0) else d
        if d is not None:
            out += [(p, origin, a, t, st, d) for a, t, st in
                    std_l.loc[std_l["concept_id"] == d, ["axis", "target", "step"]].values]
    return pd.DataFrame(out, columns=["person_id", "origin", "axis", "target", "step",
                                      "k_std"])


def cells_frame(hits: pd.DataFrame) -> pd.DataFrame:
    """`CELLS_SQL` in pandas."""
    rows = []
    for (a, t, o), g in hits.groupby(["axis", "target", "origin"]):
        step = int(g["step"].min())
        at = g[(g["step"] == step) & g["k_std"].notna()]
        np_ = at.groupby("k_std")["person_id"].nunique()
        if len(np_):
            best = sorted(np_.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            std, n_std = int(best), len(np_)
        else:
            std, n_std = None, None
        rows.append((a, t, int(o), step, int(g["person_id"].nunique()), std, n_std))
    return pd.DataFrame(rows, columns=["axis", "target", "origin", "step", "n", "std",
                                       "n_std"])


# --------------------------------------------------------------------------- #
# Cells -> per-term catalog                                                    #
# --------------------------------------------------------------------------- #
def source_catalog(cells: pd.DataFrame, identity: dict, *, paths_of=None,
                   min_cell: int | None = None) -> tuple[dict, dict]:
    """Per-term catalog of originating codes, as the driver's `assemble_axis` builds it,
    from one axis's cells. `identity`: `{concept_id: (vocabulary_id, concept_code)}`;
    `paths_of`: `{(std, term): (chain | None, ambiguous)}` for climbed pairs.

    Returns `(source_codes_of, concept_ids)`: `{term: {"list": [rec], "n": k}}`, where each
    rec carries `id, vocab, code, step` and the PUBLISHED cell `n` (`publish_cell`), plus
    `std` / `multi_std` (steps 2 to 4) and `path` / `path_ambiguous` (step 4); and the set
    of concepts the recs reference (for the payload's `concepts` table)."""
    from aou_mondo.disclosure import EGRESS_FLOOR, publish_cell
    min_cell = EGRESS_FLOOR if min_cell is None else min_cell
    out: dict = {}
    concept_ids: set = set()
    for r in cells.sort_values(["target", "origin"]).itertuples(index=False):
        cid, step, mid = int(r.origin), int(r.step), str(r.target)
        vocab, code = identity.get(cid, ("?", str(cid)))
        rec = {"id": cid, "vocab": str(vocab), "code": str(code), "step": step,
               "n": publish_cell(int(r.n), min_cell)}
        std = None if pd.isna(r.std) else int(r.std)
        if step > 1 and std is not None:
            rec["std"] = std
            concept_ids.add(std)
            if not pd.isna(r.n_std) and int(r.n_std) > 1:
                rec["multi_std"] = True
        if step == 4 and std is not None:
            chain, amb = (paths_of or {}).get((std, mid), (None, False))
            rec["path"] = chain
            if chain:
                concept_ids.update(chain)
                rec.pop("std", None)                  # == path[0]
            if amb:
                rec["path_ambiguous"] = True
        ent = out.setdefault(mid, {"list": [], "n": 0})
        ent["list"].append(rec)
        ent["n"] += 1
    return out, concept_ids


def climb_path_pairs(ladder) -> list[tuple]:
    """`(std, term, anc, levels)` for every climbed (standard concept, term) pair: the
    mapped SNOMED ancestor carrying that term at the nearest distance (tie: lowest id),
    the input of `usage.build_climb_paths` (the driver's `collect_climb_paths`)."""
    out = []
    for c, ts in ladder.climbed.items():
        lev, ancs = ladder.climb_via.get(c, (None, []))
        for t in ts:
            carrying = sorted(a for a in ancs if t in ladder.standard_exact.get(a, ()))
            if carrying and lev is not None:
                out.append((int(c), str(t), carrying[0], int(lev)))
    return out
