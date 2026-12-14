# 2026-12-14 — HPO profile coverage in AoU (design)

**Status:** design, agreed in outline with the maintainer 2026-12-14; not built.
**Question:** for each Mondo disease with an HPO annotation profile, which profile phenotypes
are found among its patients in AoU, which are not, and why not (no mapping, or no data)?
This is separate from the HPO-exact rung (step 3), the fallback mapping that already counts
codes on the HPO axis.

## Source of the profiles

Ported from `charmpheno:claude/dismech-ribbon:analysis/cloud/hpoa_profile_survey.py`
(commit 3fa3cf8): `parse_hpoa`, `normalize_frequency`, `mondo_hpoa_keys`, `build_profiles`.

- `phenotype.hpoa` at the HPO pin (2026-06-23), aspect `P` only.
- Disease keys come from Mondo `xref`s: `OMIM:` and `DECIPHER:` as they are, and
  `Orphanet:` rewritten to `ORPHA:`.
- **NOT annotations are excluded** (agreed), and so are terms whose frequency resolves to 0
  ("Excluded"). If any source is positive, the term stays.
- Frequency is normalized (HP frequency term → range midpoint, n/m, or %) and pooled by max.
  It is kept per term so the annotated frequency can be compared with what's observed.
- The profile is the disease's own annotations. CHARMPheno's subtree union
  (`rollup_profiles`) is a later option.

## Mapping a profile term to codes

- **Mappable** means the HPO term, or any HPO descendant (true-path rule), has a SNOMED xref
  in hp.obo 2026-06-23. That SNOMED concept, or its 'Maps to' standard Condition concept,
  then realizes the term.
- **Not mappable** is recorded with a reason: no SNOMED xref, or a SNOMED xref that has no
  standard Condition concept.
- **condition_occurrence only** for now (agreed). Phenotypes recorded as measurements or
  observations (labs, LOINC) are out of scope. That is a likely follow-up, and probably
  needs its own mapping work.
- Open: whether SNOMED descendants of the realized concept should also count (more
  sensitive). Start with the HPO closure only, as CHARMPheno does, and keep it a switch.

## Who has the disease

- **Default cohort: "named".** A patient has disease m if they have a code reaching m at
  steps 1–2 (exact), per the ladder's `best` step.
- **The maintainer's reservation:** climbed codes (step 4) carry real information but blur
  the disease. So the query also counts a **climbed-only** cohort (patients reaching m only
  by climbing) as a second cohort, side by side. Both are banded before any comparison,
  following the egress rule "band both sides, then difference".

## What is counted (one BigQuery statement)

The statement reuses `COUNT_SQL`'s `hits` / `code_step` / `best` CTEs. Two more packed INT64
arrays go alongside `@lk`:

- `@hk`: standard concept → HPO term, packed as `concept_id·2^24 + hp_number`;
- `@pk`: profile pairs, packed as `mondo_number·2^24 + hp_number`.

| kind | key | value |
|---|---|---|
| `dz` | (m, cohort) | persons with the disease |
| `co` | (m, h, cohort), h in profile(m) | persons with the disease who also have a code realizing h |
| `base` | h | persons with a code realizing h, all of AoU (for enrichment) |
| `total` | — | persons (the existing `TOTAL_SQL`) |

The usual guard rails apply: collapse first, LEFT JOIN anti-joins, dry run, byte cap and
timeout, and a `--sample-pct` trial before the full run.

## What is published (counts-only, egress floor 20)

**Per (disease, profile term)**, one state:

- `unmapped` (with the reason);
- `not_seen` (0);
- `<20`;
- a `publish_cell` bin midpoint.

Also published per term: the annotated frequency.

**Enrichment.** Published only when both the `co` and `dz` cells are ≥20, and computed from
published bin midpoints only:

    (co / dz) / (base / total)

No fraction is ever derived from a suppressed cell.

**Per disease:**

- profile size;
- the number of mappable terms;
- the number of terms seen (states ≥ `<20`);
- the cohort size, banded.

Diseases whose cohort is under 20 get their ontology-only figures alone (profile size and
mappable terms).

**Payload:** `hpo_profiles.json`, checked by a tripwire in the style of `assert_cells_safe`
in the Pages workflow. **Page:** an "HPO profile" section in the term drawer that lists the
profile terms with their state, frequency and enrichment.

## Build pieces (for the plan)

1. `aou_mondo/hpoa.py`: pure parsing and profiles, ported with its origin recorded.
2. Realization: HPO closure → SNOMED → standard concepts, via `vocab.concepts` / `maps_to`.
3. `counting.PROFILE_SQL`, its parser, and a pandas reference, tested in DuckDB on synthetic
   frames. Backends gain `@hk` / `@pk`.
4. `aou_mondo/profiles.py`: payload assembly and its tripwire.
5. `scripts/build_profiles.py`: reuses the build_usage loaders; it does not recount
   diagnoses.
6. The drawer section, plus a synthetic sample.
7. An experiment, `make new-exp SLUG=hpo-profile-coverage`: a 1% trial first, then the full
   run.

No mapping changes: the guard version is unaffected. The HPOA version joins the run's
identity record.
