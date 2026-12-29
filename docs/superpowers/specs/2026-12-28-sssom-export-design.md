# SSSOM export and the HPO source switch: design

Issue: [#2](https://github.com/oneilsh/aou-on-mondo/issues/2). Branch `feat/sssom-export`.
Status: approved (maintainer, 2026-12-28).

## Intent

External reviewers want to read and reuse the All of Us Mondo mapping with standard SSSOM
tools, and we want one mapping format across this work. At the same time the HPO step's
SNOMED cross-references should come from the Monarch mapping commons file
(`hp-snomed-xref.sssom.tsv`), the published home of the xrefs HPO removed on 2026-09-01,
and every published copy must say that the HPO step cannot be rerun on a current HPO
release.

## Goals

1. The release mapping (guards on, rung setting `source_climb_hpo`, climb universe `all`)
   as SSSOM files, written by `scripts/build_mapping.py` on the workbench.
2. The HPO step reads its SNOMED xrefs from the mapping commons file, pinned by commit and
   checksum. `hp.obo` 2026-06-23 stays the source of the HPO hierarchy.
3. The HPO statement in the HPO file's metadata, the README, the dashboard footer, the
   explainer and the ADR.
4. A column dictionary (`docs/sssom.md`) that explains every extension column, with
   `hierarchy_flag` and `link_review` explained by a worked example.
5. A sample of every file generated locally from the synthetic test fixture, so the
   maintainer can read the format before any workbench run.
6. A workbench run that writes the files to the run folder (they stay on the workbench),
   prints each file's size raw and gzipped and its rows by rung and predicate, and measures
   the HPO step before and after the source switch.

## Non-goals

- The Mondo request list (deferred; memory note), the dashboard payloads and the
  CHARMPheno page (issue #3), the injury question (issue #5).
- A licence of our own. The Mondo, climb and exclusions files carry no `license` field
  for now (maintainer, 2026-12-28; SSSOM 1.1 allows its absence). The HPO file carries
  HPO's, `https://hpo.jax.org/app/license`, as the mapping commons file does (maintainer,
  2026-12-28). The README states the attribution owed to Mondo (CC BY 4.0) and
  HPO (its own terms: cite, give the version, acknowledge).
- A numeric confidence column (decided).
- `record_id` / `derived_from` links between rows. `mapping_chain` carries the derivation
  as text instead.
- sssom-py as a runtime dependency.
- Publishing the files (a GitHub release). That waits until the maintainer has read the
  generated files and is comfortable with them (maintainer, 2026-12-28); it is then a
  rerun with the release tag set, and a separate step.

## Anti-goals

- Any SNOMED CT text in a published file: no `subject_label` for a SNOMED code, no SNOMED
  names in `comment`. ICD-10-CM and ICD-9-CM codes (US government, public domain) do get
  their `subject_label`, as in Mondo's own SSSOM (maintainer, 2026-12-28).
- Any count or patient-derived field. The files are vocabulary-only.
- Copying a file off the workbench before its size has been seen. If a file is too large
  for the egress limit, file a Large Download Exemption; never cut a file into pieces to
  stay under the limit.
- A predicate that claims more than we can stand behind: nothing reached through OMOP
  'Maps to' is published as `exactMatch`.

## Constraints

- `aou_mondo` stays pure Python and light (`--py-files`); the export module imports
  without BigQuery or Spark and is tested on the synthetic fixtures.
- The mapping identity tuple goes into every file (`mapping_set_version`).
- The HPO source change is a pin change: it needs an ADR and changes the identity's
  HPO-source version. It is not a guard change, so the guard version stays guards-v6.
- Wording rules (AGENTS.md): Mondo label, HPO phenotype, OHDSI standard concept, source
  code.

## Approaches

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | A pure `aou_mondo/sssom.py` builds the SSSOM frames from the `MappingBuild` plus concept identities and climb paths fetched on the workbench; it writes the YAML header and TSV itself. | Small, testable, no new runtime dependency. We must keep the header valid ourselves, so a test validates it with sssom-py where installed. |
| B | Build and write with sssom-py (`MappingSetDataFrame`). | Validation for free, but it pulls linkml and rdflib into the workbench install and the package. |
| C | Build off the workbench from an Athena vocabulary download (`vocab.LocalVocab`). | No egress at all, but Athena serves only its current vocabulary, not CDR v9's, so the files would not be the AoU mapping. |

## Part A: the HPO SNOMED xrefs from the mapping commons

- **Pin** (`aou_mondo/hpo.py`): the commons file at commit
  `0707f878d80c50ba4897609e95a0729ef947c96f` (the commit that added it; unchanged since),
  path `mappings/hp-snomed-xref.sssom.tsv`, sha256
  `b0a4fa3b4ad05b5f13b52b808d915389fc990a028c533a3f45c9e2e43c73f115`, publication date
  2026-12-22. 4,584 SNOMED xrefs on 3,431 HPO phenotypes; prefix `SCTID`.
- **Loader** `load_hpo_snomed_sssom(cache_dir="data/hpo")`: downloads the raw file at that
  commit once, checks the sha256 (a mismatch raises), reads it with `read_sssom_tsv`, fills
  `mapping_set_version` with `monarch-mapping-commons@0707f87 (2026-12-22)` (the file has
  none of its own), and raises when it has zero `SCTID` rows.
- **Switch**: `hpo_snomed_sssom(source)` with `source` `mapping_commons` (the default) or
  `obo` (the `hp.obo` 2026-06-23 inline xrefs, kept for the before/after comparison). The
  four scripts that read HPO xrefs (`build_mapping`, `build_usage`, `hpo_claims`,
  `label_sizing`) take `--hpo-source` (config key `hpo_source`); those that read the HPO
  hierarchy keep reading `hp.obo` 2026-06-23.
- **Identity**: `hpo_source_version` becomes the commons string above. `HPO_VERSION`
  (2026-06-23) stays as the hierarchy pin.
- **Expected effect**: 12 xrefs on 8 HPO phenotypes are gone (they were removed from HPO
  between June and the snapshot; listed in issue #2). Codes that lose their HPO match may
  climb to a Mondo label instead. The run measures both.
- **Later**: the mapping commons' curated `hpo-snomed.sssom.tsv` as a third
  `--hpo-source` value: issue #6. Nothing is built for it now.
- **ADR** `hpo-snomed-xrefs-from-mapping-commons`: supersedes the xref half of the HPO pin;
  AGENTS.md's pin table gets a row for the xref source.

## Part B: the SSSOM export

### Files

Written by `build_mapping.py` with `--sssom` (config key `sssom: true`), for the
guards-on build only, to `<out>/guards_on/sssom/`:

| file | rows | rungs |
|---|---|---|
| `aou_mondo.sssom.tsv` | source code or OHDSI standard concept → Mondo label | `source_exact`, `standard_exact` |
| `aou_mondo_hpo.sssom.tsv` | OHDSI standard concept → HPO phenotype | `hpo_exact` |
| `aou_mondo_climb.sssom.tsv` | OHDSI standard concept → Mondo label | `climb` |
| `aou_mondo_excluded.sssom.tsv` | the curated exclusions, `predicate_modifier: Not` | (`EXCLUDED_MONDO_XREFS`, `EXCLUDED_MAPS_TO`) |

The climb rows (about 165k) are in their own file so a reviewer of the exact mappings gets
a small file, and so the climb file can be held back alone if its size is a problem. After
writing, the script prints each file's row count by rung and predicate, and its size raw
and gzipped, into the run's `summary.md`.

### Row rules

One row per (subject, object, rung). Subject = the code; object = the Mondo label or HPO
phenotype.

| rung | subject | predicate | mapping_justification | mapping_chain |
|---|---|---|---|---|
| `source_exact` | the source code in the Mondo label's `same_as` (ladder key: source concept) | `skos:exactMatch` | `semapv:UnspecifiedMatching` | `MONDO:x same_as ICD10CM:y` |
| `standard_exact`, no hop | the OHDSI standard concept, when it is itself the code in `same_as` | `skos:exactMatch` | `semapv:UnspecifiedMatching` | `MONDO:x same_as SCTID:y` |
| `standard_exact`, via 'Maps to' | the OHDSI standard concept reached through 'Maps to' | `skos:closeMatch` | `semapv:MappingChaining` | `MONDO:x same_as ICD10CM:y >Maps to> SCTID:z`; several source codes joined by ` \| ` |
| `hpo_exact` | the OHDSI standard concept (SNOMED) | `oboInOwl:hasDbXref` | `semapv:UnspecifiedMatching` | empty |
| `climb` | the climbed OHDSI standard concept | `skos:broadMatch` | `semapv:MappingChaining` | `SCTID:a >is_a> SCTID:b >is_a> SCTID:c >standard_exact> MONDO:x` (the full SNOMED path) |

- A standard-exact row is `exactMatch` when any of its source rows has no hop, else
  `closeMatch`. Rationale (SSSOM predicate guide and chaining rules): 'Maps to' can land
  on a broader concept and nothing in the row says when, so the row is not asserted exact;
  `closeMatch` is non-transitive, so tools will not merge through it.
- A SNOMED code in `same_as` that is itself standard appears twice, once per rung
  (`source_exact` and `standard_exact`), because the ladder keys the two rungs differently
  (record's source concept vs standard concept). `aou_rung` tells them apart.
- `mapping_provider` is the Mondo release IRI on rows from Mondo's `same_as` (source-exact
  and no-hop standard-exact). The justification `semapv:UnspecifiedMatching` is Mondo's
  own: at tag `v2026-06-02`, Mondo's `src/ontology/mappings/mondo.sssom.tsv` gives it for
  all 9,117 SNOMED and 2,038 ICD-10-CM `exactMatch` rows.
- Climb chains are the full SNOMED path, in SNOMED codes (maintainer, 2026-12-28). The
  precedent we found: Monarch publishes SNOMED ids freely (Mondo's SNOMED mapping set,
  CC0) and omits SNOMED labels; we found no Monarch file that publishes SNOMED hierarchy,
  either way. Each chain is a short path, and only paths from codes to their nearest
  mapped ancestor are written.
- How the chains are computed: the dashboard's `vocab.climb_structure` passes every climbed concept as a
  query parameter, which at universe `all` (about 130k concepts, a larger closure) nears
  BigQuery's request-size limit. So the export uses one new vocabulary query instead: every
  SNOMED `Is a` edge between standard Condition concepts (one read of
  `concept_relationship`, a few hundred thousand rows of two ids), and the paths are
  computed locally by a pure function that reuses `usage.shortest_climb_chain`'s rule
  (lowest concept id at each choice). `climb_structure` and the dashboard are left as they
  are. The script prints the query's dry-run bytes. Where SNOMED gives two equally short
  paths, one is written and `chain_ambiguous` is `true`; where the edges do not realise the
  distance, the chain is empty and the row is counted in the summary.
- The anchor of a climbed row's chain is chosen so that the chain and `hierarchy_flag`
  describe the same link: among the anchors that carry the row's Mondo label at the climb
  distance, the one with the highest hierarchy score, then the lowest concept id. The flag
  is therefore the one `CodeLadder.flag_of` already gives (`ladder_standard.tsv` agrees).
  (Builder check; agent's call.)

### Columns

Standard: `subject_id`, `subject_label` (ICD-10-CM and ICD-9-CM codes only), `predicate_id`, `predicate_modifier` (excluded file only),
`object_id`, `object_label` (Mondo / HPO label), `mapping_justification`,
`mapping_provider`, `comment` (excluded file: the reason).

Extensions (declared in `extension_definitions`; each `property` is
`https://github.com/oneilsh/aou-on-mondo/blob/HEAD/docs/sssom.md#<slot>`):

- `aou_rung`: `source_exact`, `standard_exact`, `hpo_exact`, `climb`.
- `omop_concept_id`: the OMOP id of the subject.
- `mapping_chain`: as above.
- `climb_distance`: climb rows; SNOMED is-a steps to the concept whose link was borrowed.
- `chain_ambiguous`: climb rows; `true` when SNOMED gives more than one shortest path.
- `hierarchy_flag`: `flag`, `near` or empty, for rows using a standard-exact link (a
  climbed row inherits the highest-scoring flag among the links it climbed through,
  `CodeLadder.flag_of`).
- `link_review`: `declared`, `kept`, `pending`, or empty, alongside `hierarchy_flag`.

### CURIEs

SNOMED → `SCTID` with IRI `http://snomed.info/id/` (as Mondo's own SSSOM files), ICD-10-CM → `ICD10CM`, ICD-9-CM → `ICD9CM`, Mondo
→ `MONDO`, HPO → `HP`. A standard concept in any other vocabulary (e.g. OMOP Extension) →
`OMOP:<concept_id>` with `OMOP: https://athena.ohdsi.org/search-terms/terms/`.

### Metadata (every file)

`curie_map`; `mapping_set_id`
`https://github.com/oneilsh/aou-on-mondo/releases/download/<tag>/<file>` (`--release-tag`,
default `unreleased`); `mapping_set_version` = the identity key; `mapping_set_title`;
`mapping_set_description`; `mapping_date` (build date); `subject_source` /
`object_source`; `see_also` (this repository; for the HPO file also HPO PR #11730 and the
commons file); `extension_definitions`. The HPO file's description says: its xrefs were
removed from HPO on 2026-09-01, were never reviewed as mappings, are taken from the pinned
mapping commons file, and the step cannot be rerun on a current HPO release.

### The exclusions file

`EXCLUDED_MONDO_XREFS` and `EXCLUDED_MAPS_TO` become dicts `{key: reason}` (same keys, so
no identity change), with a one-line reason per entry written without SNOMED text. An
agent drafts the reasons from the existing comments; the maintainer reviews them.

- an excluded xref: subject the source code, `skos:exactMatch`, `predicate_modifier: Not`,
  object the Mondo label, justification `semapv:ManualMappingCuration`, mapping_chain
  `MONDO:x same_as <code>`;
- an excluded 'Maps to': subject the OHDSI standard concept, `skos:closeMatch`, `Not`,
  object the Mondo label, `semapv:ManualMappingCuration`, chain
  `MONDO:x same_as <code> >Maps to> <standard>`.

An excluded 'Maps to' is keyed by its source code. If the same (OHDSI standard concept,
Mondo label) link survives in the release through another source code, no `Not` row is
written for it (the files would otherwise contradict each other); such links are listed in
the run summary for review. (Builder check; agent's call.)

## Docs

- `docs/sssom.md`: the column dictionary (one anchor per extension slot); the hierarchy
  test explained with a worked example; how the files relate to the ladder.
- README: outputs, where releases live, the HPO statement, Mondo and HPO attribution.
- AGENTS.md: the pin table (HPO xref source row), outputs.
- Explainer (`docs/explainers/2026-12-16-mondo-mapping-diagram.html`) and its README: the
  HPO step's source, the HPO statement, a link to the SSSOM files.
- Dashboard footer: HPO statement and HPO acknowledgement (HPO's terms).
- ADR (Part A). The experiment folder for the run.

## The workbench run

Experiment `sssom-export`: `build_mapping.py`, `space: source_climb_hpo`, `universe: all`,
`guards: "on"`, `sssom: true`, `compare_hpo_source: true`. The last option also builds once
with `--hpo-source obo` and prints the HPO rung's code counts and `compare_ladders` between
the two. All vocabulary queries; nothing patient-level.

The run comes after the code, the docs and the synthetic sample. Its files stay in the
run folder on the workbench, where the maintainer can read them; nothing is copied off.
Publishing is a later rerun with `--release-tag` set (so `mapping_set_id` is final), after
the PR is merged (so the `docs/sssom.md` anchors resolve), and after the sizes are known to
be safe to egress. A problem is fixed by rerunning, never by editing the files.

## Left to the builder (calls made here, correct me)

- Exact wording of titles and descriptions.
- Where in `build_mapping.py` the identities / climb-structure queries are issued (only
  when `--sssom` is on).
