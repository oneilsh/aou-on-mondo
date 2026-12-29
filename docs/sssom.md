# The mapping as SSSOM files

Released files: [GitHub releases](https://github.com/oneilsh/aou-on-mondo/releases), one
per identity key; the current one is `mapping-guards-v6-2026-12-29-r2` (it supersedes
`mapping-guards-v6-2026-12-29`, whose HPO file lacked the `mondo` rows).

`scripts/build_mapping.py --sssom` writes the guarded release mapping as four
[SSSOM](https://mapping-commons.github.io/sssom/) files. This page explains what each file
holds and what every extra column means. Design: issue #2 and
[`docs/superpowers/specs/2026-12-28-sssom-export-design.md`](superpowers/specs/2026-12-28-sssom-export-design.md).

The files are vocabulary-only: codes, Mondo labels and HPO phenotypes, no counts and no
patient data. They carry no SNOMED CT text (no SNOMED labels); ICD-10-CM and ICD-9-CM codes
carry their labels.

## Scope

- **OHDSI standard concept → Mondo label** for every standard condition concept in the
  OMOP vocabulary release the build ran on (`subject_source_version` in each header;
  v5.0 30-AUG-24, the release All of Us CDR v9 ships). Check the release before using the
  files with other OMOP data: 'Maps to' and the SNOMED hierarchy change between releases.
- **Source code → Mondo label** only for the codes Mondo itself lists in a label's
  `same_as` cross-references (ICD-10-CM and SNOMED; Mondo's MeSH cross-references match
  nothing in the vocabulary). These rows take precedence over the standard-concept rows.
  Other source codes have no row of their own: map them to their standard concept with
  OMOP 'Maps to', then look that up.
- **Not limited to codes used in All of Us records.** What is All of Us-specific is the
  vocabulary release and our curation: the excluded and reviewed links were chosen by
  their impact on All of Us counts.

## The four files

| file | rows | rungs |
|---|---|---|
| `aou_mondo.sssom.tsv` | source code or OHDSI standard concept → Mondo label | `source_exact`, `standard_exact` |
| `aou_mondo_hpo.sssom.tsv` | every OHDSI standard concept with an HPO cross-reference → HPO phenotype, flagged by `ladder_resolution` | `hpo_exact` |
| `aou_mondo_climb.sssom.tsv` | OHDSI standard concept → Mondo label (broader) | `climb` |
| `aou_mondo_excluded.sssom.tsv` | links we reviewed and rejected (`predicate_modifier: Not`) | none |

In every file the **subject is the code** and the **object is the Mondo label or HPO
phenotype**. Every file's `mapping_set_version` is the mapping identity key: package,
Mondo, HPO source, OMOP vocabulary and guard versions, and the rungs and guards that were
on.

## One example, two rows

Say Mondo lists the ICD-10-CM code `xx.xxx` in the `same_as` cross-references of the Mondo
label `MONDO:mmmmmmm`, and OMOP's 'Maps to' takes that code to the OHDSI standard concept
SNOMED `yyyyyyy`. The main file then has two rows:

| subject_id | predicate_id | object_id | aou_rung | mapping_chain |
|---|---|---|---|---|
| `ICD10CM:xx.xxx` | `skos:exactMatch` | `MONDO:mmmmmmm` | `source_exact` | `MONDO:mmmmmmm same_as ICD10CM:xx.xxx` |
| `SCTID:yyyyyyy` | `skos:closeMatch` | `MONDO:mmmmmmm` | `standard_exact` | `MONDO:mmmmmmm same_as ICD10CM:xx.xxx >Maps to> SCTID:yyyyyyy` |

They answer different lookups:

- The first applies to a record whose **source code** is exactly `xx.xxx`.
- The second applies to any record whose **standard concept** is `yyyyyyy`, including
  records with other ICD codes that Mondo does not list but OMOP maps to `yyyyyyy`. Those
  codes get no row of their own: they are reached through their standard concept.

If Mondo also listed `SCTID:yyyyyyy` itself, the second row would be `skos:exactMatch`
(no hop), and `SCTID:yyyyyyy` would also have a `source_exact` row. A code with no exact
match appears only in the climb file, keyed by its standard concept.

## Applying the files to OMOP records

A `condition_occurrence` record has a source code and a standard concept. Take the first
of these that matches, and stop:

1. its source code against the `source_exact` rows;
2. its standard concept against the `standard_exact` rows;
3. its standard concept against the HPO file's `ladder_resolution = hpo` rows (an HPO
   phenotype, no Mondo label);
4. its standard concept against the climb file.

This is the ladder's own rule (`aou_mondo.ladder.CodeLadder.resolve`). A code never climbs
past an exact match, and a code the HPO file claims never climbs.

## Predicates and justifications

| rows | predicate | justification | why |
|---|---|---|---|
| `source_exact`; `standard_exact` when the standard concept is itself in `same_as` | `skos:exactMatch` | `semapv:UnspecifiedMatching` | Mondo's own `same_as`. Mondo's SSSOM at release 2026-06-02 gives the same justification for these xrefs. `mapping_provider` is the Mondo release. |
| `standard_exact` reached only through 'Maps to' | `skos:closeMatch` | `semapv:MappingChaining` | OMOP's 'Maps to' can land on a broader concept, and nothing in a row says when. The SSSOM predicate guide reserves `exactMatch` for "the same thing", and tools may merge on it; `closeMatch` is not transitive, so tools will not merge through it. |
| `hpo_exact` | `oboInOwl:hasDbXref` | `semapv:UnspecifiedMatching` | HPO's cross-references, never reviewed as mappings (see below). |
| `climb` | `skos:broadMatch` | `semapv:MappingChaining` | The Mondo label is broader than the code: it is the label of an ancestor in SNOMED's hierarchy. |
| exclusions | `skos:exactMatch` (a wrong xref) or `skos:closeMatch` (a too-broad 'Maps to'), with `predicate_modifier: Not` | `semapv:ManualMappingCuration` | Reviewed by the maintainers; `comment` says why. |

## Extension columns

Declared in each file's `extension_definitions`.

### aou_rung

Which step of the ladder produced the row: `source_exact`, `standard_exact`, `hpo_exact`,
`climb`. Rows name the rung, never a step number, so the ladder can change order without
renaming anything. Empty on exclusions.

### ladder_resolution

HPO file only. The file lists every OHDSI standard concept that an HPO phenotype lists as a
SNOMED CT cross-reference, not only those the ladder sends to HPO (issue #14). This column
says which way the ladder resolves the concept:

- `hpo`: the ladder's HPO step uses this row. The concept has no exact Mondo label.
- `mondo`: an exact Mondo label claims the concept first, so the ladder resolves it to the
  main file's `standard_exact` row; prefer that. The HPO match is listed for a phenotype
  view.

To apply the ladder, use only the `hpo` rows. For a fuller OMOP → HPO view, use all rows,
remembering they are HPO's deprecated, never-curated cross-references. The flag is per
standard concept: a record whose source code has a `source_exact` row resolves to Mondo
first either way.

### omop_concept_id

The OMOP `concept_id` of the subject, on every row: the join key for OMOP databases.
Subjects are written with their vocabulary's code where it is an identifier outside OMOP:
`SCTID:` for SNOMED CT and the Nebraska Lexicon (a SNOMED CT extension, so its codes are
SNOMED CT identifiers, though not in the International Edition), `ICD10CM:`. Any other
vocabulary (ICD-O-3, OMOP Extension) is written `OMOP:<concept_id>`, with its OMOP code in
`omop_concept_code`.

### omop_concept_code

OMOP's `concept_code` for a subject written `OMOP:<concept_id>`, so the code is readable
without looking it up; empty otherwise (a prefixed subject already carries its code).
These are mostly ICD-O-3 conditions, whose OMOP codes are histology–topography pairs built
by OMOP (`8140/3-C50.9`, or `NULL-C77.0` with no histology). They are not ICD-O-3
identifiers, which is why such subjects get no `ICDO3:` prefix.

### mapping_chain

How the row was reached, as text:

- `MONDO:x same_as ICD10CM:y`: a code in the Mondo label's cross-references.
- `MONDO:x same_as ICD10CM:y >Maps to> SCTID:z`: through OMOP 'Maps to'. When several
  source codes reach the same standard concept for the same Mondo label, the routes are
  joined with ` | `.
- `SCTID:a >is_a> SCTID:b >is_a> SCTID:c >standard_exact> MONDO:x` (climb): the `Is a`
  path from the code up to the concept whose exact link it borrows. That last concept's own
  row is in the main file. A standard condition outside SNOMED (mostly ICD-O-3 cancer
  concepts, written `OMOP:<concept_id>`) starts its path there and joins SNOMED at its
  first parent.

Empty on HPO rows, and on a climb row whose path the vocabulary's `Is a` edges do not
realise (rare; the run log counts them).

### climb_distance

Climb rows: how many SNOMED `Is a` steps the code went up before it reached a concept with
a Mondo label (OMOP's `min_levels_of_separation`). 1 means its parent: a near miss for an
exact match. 5 lands on something much broader. Sort by it to review the climb.

### chain_ambiguous

Climb rows: `true` when SNOMED gives more than one equally short path. One is written (the
lowest concept id at each step).

### hierarchy_flag

A caution on rows that use a `standard_exact` link: the verdict of the
**hierarchy-consistency test** on that link.

The test asks: how many other Mondo labels have an exact concept of their own that SNOMED
places strictly under the link's OHDSI standard concept, while Mondo does **not** place
them under the row's Mondo label? Those are the **unrelated** labels. A link to the
disease's own concept has few. A link that 'Maps to' a broad concept has many, and codes
under that concept with no exact label of their own would climb to the row's label.

- `flag`: 10 or more unrelated Mondo labels: the link may be over-broad.
- `near`: 3 to 9.
- empty: fewer than 3, or the test does not apply.

The case that motivated it: the Mondo label *gastrointestinal tularemia* lists ICD-10-CM
A21.3, and OMOP maps A21.3 to a general concept for disorders of the gastrointestinal
tract. SNOMED places many unrelated Mondo labels (other digestive diseases) under that
concept, so the link is flagged: through it, digestive diagnoses with no Mondo label
of their own would climb to tularemia. That link was reviewed and excluded (it is in the
exclusions file).

A climb row inherits the flag of the link its chain ends at. Where a code could climb
through several links to the same Mondo label, the chain goes through the
highest-scoring one, so the flag and the chain always describe the same link.

### link_review

Alongside `hierarchy_flag`: whether anyone has looked at the link.

- `declared`: the link is Mondo's own SNOMED `same_as` (Mondo asserts it).
- `kept`: reviewed by the maintainers and kept (`REVIEWED_KEEP_MAPS_TO` in
  `aou_mondo/guards.py`).
- `pending`: flagged and not yet reviewed.

A reviewed and rejected link is not in the main file; it is in the exclusions file.

## The HPO file

The HPO step's SNOMED cross-references were **removed from HPO on 2026-09-01**
(obophenotype/human-phenotype-ontology#11730) and were never reviewed as mappings. We read
them from the Monarch mapping commons file `hp-snomed-xref.sssom.tsv`, pinned at commit
`0707f87` (ADR `2026-12-28-hpo-snomed-xrefs-from-mapping-commons`). **This step cannot be
rerun on a current HPO release.** The HPO hierarchy is HPO 2026-06-23.

## Attribution and licences

- **Mondo** (CC BY 4.0): the Mondo labels and their `same_as` cross-references.
- **HPO**: the HPO file carries HPO's licence (https://hpo.jax.org/app/license). Using
  HPO means citing Köhler S et al., "The Human Phenotype Ontology project: linking
  molecular biology and disease through phenotype data", Nucleic Acids Res 2014;42(D1):
  D966–D974, and giving the HPO version.
- **OMOP vocabularies** (OHDSI): the 'Maps to' and `Is a` relationships. SNOMED CT codes
  appear as identifiers only.
- The Mondo, climb and exclusions files carry no licence of their own for now.
