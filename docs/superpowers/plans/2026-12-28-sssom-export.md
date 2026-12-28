# SSSOM Export and HPO Source Switch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Write the guarded release mapping as four SSSOM files, and read the HPO step's SNOMED xrefs from the pinned Monarch mapping commons file.

**Architecture:** A pure module `aou_mondo/sssom.py` turns a `MappingBuild` plus vocabulary lookups (concept identities, ICD names, SNOMED `Is a` edges) into SSSOM frames and writes them with a hand-written YAML header. `aou_mondo/hpo.py` gains a pinned, checksummed loader for the commons file and a source switch. `scripts/build_mapping.py` fetches the lookups on the workbench and writes the files into the run folder; nothing is published.

**Tech Stack:** Python 3.10+, pandas, pytest, BigQuery (workbench only), sssom-py (optional test extra, validation only).

**Spec:** `docs/superpowers/specs/2026-12-28-sssom-export-design.md` (issue #2). Read it first.

## Global Constraints

- `aou_mondo` imports with pandas only: no pyyaml, sssom-py, BigQuery or Spark at import time (`--py-files`). YAML headers are emitted by hand.
- No SNOMED CT text in any SSSOM file: no `subject_label` for a SNOMED code, no SNOMED concept name in `comment`. ICD-10-CM and ICD-9-CM codes get `subject_label`.
- No count or patient-derived field in any SSSOM file.
- Guard version stays `guards-v6`; the HPO source changes the identity's `hpo_source_version` only.
- Pinned commons file: repo `monarch-initiative/monarch-mapping-commons`, commit `0707f878d80c50ba4897609e95a0729ef947c96f`, path `mappings/hp-snomed-xref.sssom.tsv`, sha256 `b0a4fa3b4ad05b5f13b52b808d915389fc990a028c533a3f45c9e2e43c73f115`, publication date `2026-12-22`. HPO-source version string: `monarch-mapping-commons@0707f87 (2026-12-22)`.
- HPO hierarchy pin stays `hp.obo` 2026-06-23 (`HPO_VERSION`).
- Wording (AGENTS.md): "Mondo label", "HPO phenotype", "OHDSI standard concept", "source code"; never "own code" or a bare "term".
- Rung names in files: `source_exact`, `standard_exact`, `hpo_exact`, `climb` (the ladder's `via` "climbed" is written as `climb`).
- Every commit ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests: `.venv/bin/python -m pytest -q` (166 pass at the start). `make zip` and `make build PY=.venv/bin/python` stay green.

## Review Focus

1. A subject concept whose vocabulary has no CURIE prefix (e.g. OMOP Extension), or whose identity the lookup lacks: expect `OMOP:<concept_id>`, never a crash or an empty `subject_id`. Test in Task 5.
2. A climbed code whose `Is a` edges do not realise its climb distance: expect an empty `mapping_chain`, the row still written, and the case counted. Test in Task 4.
3. A label or description containing `:`, `#`, quotes or a tab: expect a header that still parses as YAML and a TSV row that round-trips (tabs and newlines in labels replaced by a space). Test in Task 7.
4. A cached commons file that is truncated or edited: expect a `ValueError` naming the path and both checksums, never a silent partial HPO rung. Test in Task 1.
5. A (standard concept, Mondo label) pair reached both directly and through 'Maps to': expect one `exactMatch` row whose chain lists every route. Test in Task 5.

---

## File structure

| file | change |
|---|---|
| `aou_mondo/hpo.py` | commons pin, `parse_commons_sssom`, `load_hpo_snomed_sssom`, `hpo_snomed_sssom` |
| `aou_mondo/identity.py` | `HPO_XREF_SOURCE` |
| `aou_mondo/guards.py` | `EXCLUSION_REASONS` |
| `aou_mondo/vocab.py` | `standard_condition_concepts`, `condition_isa_edges` on both vocab classes |
| `aou_mondo/sssom.py` (new) | chains, rows, metadata, writer, `export_sssom` |
| `aou_mondo/__init__.py` | list `sssom` |
| `scripts/build_mapping.py`, `build_usage.py`, `hpo_claims.py`, `label_sizing.py` | `--hpo-source`; build_mapping also `--sssom`, `--release-tag`, `--compare-hpo-source` |
| `scripts/sssom_sample.py` (new) | the synthetic sample |
| `tests/synthetic.py` | `HPO_COMMONS_SSSOM` constant (append only; existing fixtures unchanged) |
| `tests/test_hpo.py`, `test_guards.py`, `test_vocab*.py`, `test_sssom.py` (new), `test_build_script.py`, `test_build_usage.py`, `test_labels.py` | tests |
| `pyproject.toml` | extra `validate = ["sssom>=0.4.23"]` |
| docs | ADR, `docs/sssom.md`, README, AGENTS.md, explainer + README, dashboard footer + README, experiment folder |

---

### Task 1: HPO SNOMED xrefs from the mapping commons file

**Files:**
- Modify: `aou_mondo/hpo.py`, `aou_mondo/identity.py`, `tests/synthetic.py`
- Test: `tests/test_hpo.py`

**Interfaces:**
- Produces:
  - `identity.HPO_XREF_SOURCE = "monarch-mapping-commons@0707f87 (2026-12-22)"`
  - `hpo.COMMONS_PIN: dict` with keys `repo`, `commit`, `path`, `sha256`, `publication_date` (values from Global Constraints)
  - `hpo.HPO_SOURCES = ("mapping_commons", "obo")`
  - `hpo.parse_commons_sssom(text: str) -> pd.DataFrame`: columns at least `subject_id, subject_label, predicate_id, object_id, mapping_justification, mapping_set_version`; `mapping_set_version` filled with `HPO_XREF_SOURCE`; raises `ValueError` when no `object_id` starts with `SCTID:`.
  - `hpo.load_hpo_snomed_sssom(cache_dir="data/hpo") -> pd.DataFrame`: caches `<cache_dir>/0707f87_hp-snomed-xref.sssom.tsv` from `https://raw.githubusercontent.com/<repo>/<commit>/<path>`, verifies sha256 before parsing.
  - `hpo.hpo_snomed_sssom(source="mapping_commons", *, hpo_version=HPO_VERSION, cache_dir="data/hpo") -> pd.DataFrame`: `mapping_commons` → `load_hpo_snomed_sssom`; `obo` → `xrefs_to_sssom(load_hpo_obo(hpo_version, cache_dir))`; anything else raises `ValueError`.
  - `synthetic.HPO_COMMONS_SSSOM: str`: a commons-format file (the real header's `curie_map`, `mapping_set_id`, `license` lines, then the column row) with one row `HP:0002917	Hypomagnesemia	oboInOwl:hasDbXref	SCTID:190855004	semapv:UnspecifiedMatching	` (the same match as `HPO_OBO`).

- [ ] **Step 1: Write the failing tests** in `tests/test_hpo.py`:

```python
def test_parse_commons_sssom_reads_the_pinned_format():
    df = h.parse_commons_sssom(W.HPO_COMMONS_SSSOM)
    assert set(df["mapping_set_version"]) == {"monarch-mapping-commons@0707f87 (2026-12-22)"}
    assert h.hpo_by_code(df) == {"190855004": {"HP:0002917"}}
    assert h.sssom_version(df) == "monarch-mapping-commons@0707f87 (2026-12-22)"

def test_parse_commons_sssom_refuses_a_file_without_snomed_rows():
    text = W.HPO_COMMONS_SSSOM.replace("SCTID:190855004", "UMLS:C0151723")
    with pytest.raises(ValueError, match="SNOMED"):
        h.parse_commons_sssom(text)

def test_load_hpo_snomed_sssom_refuses_a_cached_file_with_the_wrong_checksum(tmp_path):
    (tmp_path / "0707f87_hp-snomed-xref.sssom.tsv").write_text(W.HPO_COMMONS_SSSOM)
    with pytest.raises(ValueError, match="sha256") as e:
        h.load_hpo_snomed_sssom(tmp_path)
    assert "0707f87_hp-snomed-xref.sssom.tsv" in str(e.value)
    assert h.COMMONS_PIN["sha256"] in str(e.value)

def test_hpo_snomed_sssom_switches_source(monkeypatch):
    monkeypatch.setattr(h, "load_hpo_obo", lambda *a, **k: W.HPO_OBO)
    monkeypatch.setattr(h, "load_hpo_snomed_sssom",
                        lambda *a, **k: h.parse_commons_sssom(W.HPO_COMMONS_SSSOM))
    assert h.sssom_version(h.hpo_snomed_sssom("obo")) == "hp/releases/2026-06-23"
    assert h.sssom_version(h.hpo_snomed_sssom()) == "monarch-mapping-commons@0707f87 (2026-12-22)"
    with pytest.raises(ValueError):
        h.hpo_snomed_sssom("curated")
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_hpo.py -q`. Expected: the four new tests fail (missing names).
- [ ] **Step 3: Implement** the Interfaces above. `parse_commons_sssom` uses `read_sssom_tsv(io.StringIO(text))`. A checksum mismatch message names the cached path, the expected and the actual sha256, and says to delete the file to download again. Update the `hpo.py` docstring: the baseline xref source is now the commons file; `hp.obo` 2026-06-23 stays for the hierarchy and as the `obo` comparison source.
- [ ] **Step 4: Run** `.venv/bin/python -m pytest tests/test_hpo.py -q`. Expected: PASS.
- [ ] **Step 5: Check the real file** once: `.venv/bin/python -c "from aou_mondo.hpo import load_hpo_snomed_sssom as l; d=l(); print(len(d), d.subject_id.nunique())"`. Expected: `4584 3431`.
- [ ] **Step 6: Commit** `hpo: read SNOMED xrefs from the pinned mapping commons file`.

### Task 2: The `--hpo-source` switch in the four scripts, and the ADR

**Files:**
- Modify: `scripts/build_mapping.py`, `scripts/build_usage.py`, `scripts/hpo_claims.py`, `scripts/label_sizing.py`, `experiments/_defaults.yaml`, `AGENTS.md` (pin table)
- Create: `docs/decisions/2026-12-28-hpo-snomed-xrefs-from-mapping-commons.md` (`PATH="$PWD/.venv/bin:$PATH" make new-decision SLUG=hpo-snomed-xrefs-from-mapping-commons`), index it in `docs/decisions/README.md`
- Test: `tests/test_build_script.py`, `tests/test_build_usage.py`, `tests/test_labels.py`

**Interfaces:**
- Consumes: `hpo.hpo_snomed_sssom`, `hpo.HPO_SOURCES` (Task 1).
- Produces: option `--hpo-source {mapping_commons,obo}` (default `mapping_commons`, config key `hpo_source`) in all four scripts. `build_usage.load_hpo(version, source)` builds `HpoAxis.by_snomed` (`{code: (hp_id, hp_label)}`, first row per code) from the chosen SSSOM frame's `subject_id`/`subject_label`; the HPO hierarchy (`labels`, `parents`, `version`) still comes from `hp.obo`.

- [ ] **Step 1: Write the failing tests.** In `tests/test_build_usage.py` and `tests/test_labels.py`, wherever `aou_mondo.hpo.load_hpo_obo` is monkeypatched, also patch `aou_mondo.hpo.load_hpo_snomed_sssom` to `lambda *a, **k: aou_mondo.hpo.parse_commons_sssom(W.HPO_COMMONS_SSSOM)`. `tests/test_build_script.py`'s `_script` patches neither today: add both patches there (`load_hpo_obo` → `W.HPO_OBO`). Add to `tests/test_build_script.py`:

```python
def test_hpo_source_reaches_the_identity(monkeypatch, tmp_path):
    mod = _script(monkeypatch)   # _script patches both HPO loaders
    for src, want in (("mapping_commons", "monarch-mapping-commons@0707f87 (2026-12-22)"),
                      ("obo", "hp/releases/2026-06-23")):
        assert mod.main(["--out", str(tmp_path / src), "--space", "source_climb_hpo",
                         "--hpo-source", src]) == 0
        ident = json.loads((tmp_path / src / "guards_on" / "identity.json").read_text())
        assert ident["hpo_source_version"] == want
```

and extend `test_runner_config_sets_options_and_the_command_line_wins` with `hpo_source: obo` in the config. In `config_argv`'s known-keys map put `hpo_source` right after `hpo_version`, so the expected argv becomes `["--out", f"{tmp_path}/o", "--space", "era", "--hpo-source", "obo", "--hierarchy-min-unrelated", "3", "--compare-guards"]`.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_build_script.py tests/test_build_usage.py tests/test_labels.py -q`. Expected: the new test and the config test fail.
- [ ] **Step 3: Implement** the option in the four scripts (config key `hpo_source` added to each script's known-keys map where it has one). Add `hpo_source: mapping_commons` to `experiments/_defaults.yaml` with a comment. Write the ADR (Status: Proposed): context (HPO PR #11730 removed the xrefs 2026-09-01; the commons file is their published home, a strict subset of `hp.obo` 2026-06-23 missing 12 xrefs on 8 HPO phenotypes, listed in issue #2); decision (the pin, checksum, the string); consequences (identity's HPO-source version changes, guard version does not; `obo` kept for comparison; issue #6 for the curated file; the HPO step cannot be rerun on a current HPO release). Supersedes the xref half of the HPO pin. In AGENTS.md's pin table add a row `HPO SNOMED xrefs | monarch-mapping-commons hp-snomed-xref.sssom.tsv @ 0707f87 (ADR 2026-12-28-hpo-snomed-xrefs-from-mapping-commons)` and reword the HPO row to "2026-06-23 (the HPO hierarchy)".
- [ ] **Step 4: Run** the full suite `.venv/bin/python -m pytest -q`. Expected: all pass.
- [ ] **Step 5: Commit** `scripts: --hpo-source (mapping commons by default); ADR for the HPO xref pin`.

### Task 3: Reasons for the curated exclusions

**Files:**
- Modify: `aou_mondo/guards.py`
- Test: `tests/test_guards.py`

**Interfaces:**
- Produces: `guards.EXCLUSION_REASONS: dict[tuple, str]`, keyed exactly like the entries of `EXCLUDED_MONDO_XREFS` (3-tuples) and `EXCLUDED_MAPS_TO` (4-tuples). The two frozensets are unchanged, so the guard version does not change.

- [ ] **Step 1: Write the failing test:**

```python
def test_every_curated_exclusion_has_one_reason():
    keys = set(G.EXCLUDED_MONDO_XREFS) | set(G.EXCLUDED_MAPS_TO)
    assert set(G.EXCLUSION_REASONS) == keys
    for k, r in G.EXCLUSION_REASONS.items():
        assert r and "\t" not in r and "\n" not in r and len(r) <= 200
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_guards.py -q`. Expected: FAIL (no `EXCLUSION_REASONS`).
- [ ] **Step 3: Draft one reason per entry** from the comment above it: say what is wrong in words ("subtype mapped to its class", "body-region context, not the disease"), naming the Mondo label and, for ICD-10-CM codes, the ICD name if useful. **Never** quote a SNOMED concept name (the comments do; the reasons must not). Keep the comments as they are.
- [ ] **Step 4: Run** the test. Expected: PASS.
- [ ] **Step 5: Commit** `guards: a published reason for each curated exclusion (for maintainer review)`. The PR description lists all 23 reasons for the maintainer to review.

### Task 4: SNOMED `Is a` edges and climb chains

**Files:**
- Modify: `aou_mondo/vocab.py` (protocol, `FrameVocab`, `BigQueryVocab`)
- Create: `aou_mondo/sssom.py` (this task adds only the chain part)
- Test: `tests/test_sssom.py` (new), and the vocab test file that covers `FrameVocab`

**Interfaces:**
- Produces:
  - `VocabSource.standard_condition_concepts() -> pd.DataFrame` (`concept_id, vocabulary_id, concept_code`; every standard concept with `domain_id = 'Condition'`), no parameters.
  - `VocabSource.condition_isa_edges() -> pd.DataFrame` (`concept_id_1` child, `concept_id_2` parent; `relationship_id = 'Is a'`, both ends standard Condition concepts), no parameters. `BigQueryVocab` runs each query as a dry run first and writes `[vocab] <name> dry run: <GB> GB` to stderr.
  - `sssom.ClimbChain(NamedTuple)`: `anchor: int`, `distance: int`, `chain: tuple[int, ...] | None`, `ambiguous: bool`.
  - `sssom.climb_chains(ladder: CodeLadder, isa_edges) -> dict[tuple[int, str], ClimbChain]`: one entry per climbed (standard concept, Mondo label) pair; `isa_edges` is an iterable of `(child, parent)`.

Anchor rule: among `ladder.climb_via[std][1]` the anchors whose `standard_exact` set holds the Mondo label, take the one with the highest `link_flags[(anchor, label)][0]` (no flag = -1), then the lowest concept id. `distance = climb_via[std][0]`.

Path rule (the signature does not determine it):

```text
layers: L0 = {std}; L(k+1) = parents of L(k) not seen in an earlier layer, for k < distance
if anchor not in L(distance): chain None, ambiguous False
on(distance) = {anchor}; on(k) = {x in L(k) : parents(x) ∩ on(k+1) non-empty}
walk from std: at step k pick the lowest-id parent in on(k+1); ambiguous if any step had >1
```

- [ ] **Step 1: Write the failing tests** in `tests/test_sssom.py`, on small hand-built ladders (a `CodeLadder` with `climbed`, `climb_via`, `standard_exact`, `link_flags` set directly) and edge lists:

```python
def test_two_step_chain():          # 10 -> 20 -> 30, anchor 30 at distance 2
    assert chains[(10, "MONDO:1")] == S.ClimbChain(30, 2, (10, 20, 30), False)

def test_diamond_is_ambiguous_and_takes_the_lowest_id():  # 10->21->30, 10->22->30
    assert chains[(10, "MONDO:1")] == S.ClimbChain(30, 2, (10, 21, 30), True)

def test_edges_that_do_not_realise_the_distance_give_no_chain():  # distance 2, edge 10->30 only
    assert chains[(10, "MONDO:1")] == S.ClimbChain(30, 2, None, False)

def test_the_anchor_is_the_highest_scoring_flagged_link():
    # climb_via {10: (1, [30, 31])}, both carry MONDO:1, link_flags {(31, "MONDO:1"): (12, "flag", "pending")}
    assert chains[(10, "MONDO:1")].anchor == 31

def test_frame_vocab_condition_isa_edges_and_concepts():
    v = W.vocab()
    e = v.condition_isa_edges()
    assert (W.C_SKIN_TIE, W.C_PYO) in set(zip(e.concept_id_1, e.concept_id_2))
    assert set(v.standard_condition_concepts().concept_id) >= {W.C_PPCM, W.C_HYPOMG}
```

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_sssom.py -q`. Expected: FAIL (no module).
- [ ] **Step 3: Implement** the Interfaces. `aou_mondo/sssom.py` gets a module docstring (purpose; spec path; pure). Add `sssom` to `aou_mondo/__init__.py`'s module list.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `sssom: climb chains from SNOMED Is a edges; vocab: condition concepts and edges`.

### Task 5: Rows of the main file (`source_exact`, `standard_exact`)

**Files:**
- Modify: `aou_mondo/sssom.py`
- Test: `tests/test_sssom.py`

**Interfaces:**
- Consumes: `MappingBuild` (`ladder`, `mapping`, `source_xrefs`), `CodeLadder.flag_of`.
- Produces:
  - `sssom.CURIE_PREFIX = {"SNOMED": "SCTID", "ICD10CM": "ICD10CM", "ICD9CM": "ICD9CM", "MeSH": "MESH"}`; `sssom.CURIE_MAP` (`SCTID: http://snomed.info/id/`, `ICD10CM: http://purl.bioontology.org/ontology/ICD10CM/`, `ICD9CM: http://purl.bioontology.org/ontology/ICD9CM/`, `MESH: http://id.nlm.nih.gov/mesh/`, `MONDO: http://purl.obolibrary.org/obo/MONDO_`, `HP: http://purl.obolibrary.org/obo/HP_`, `OMOP: https://athena.ohdsi.org/search-terms/terms/`, `skos`, `semapv`, `oboInOwl`).
  - `sssom.curie(concept_id: int, identities: dict[int, tuple[str, str]]) -> str`: `PREFIX:code` when the vocabulary has a prefix, else `OMOP:<concept_id>` (also when the id is missing from `identities`).
  - `sssom.ROW_COLUMNS = ["subject_id", "subject_label", "predicate_id", "predicate_modifier", "object_id", "object_label", "mapping_justification", "mapping_provider", "comment", "aou_rung", "omop_concept_id", "mapping_chain", "climb_distance", "chain_ambiguous", "hierarchy_flag", "link_review"]`. Every row frame has exactly these columns; empty cells are `""`.
  - `sssom.mapping_rows(build, identities, icd_names: dict[int, str], mondo_label_of: dict[str, str], mondo_version: str) -> pd.DataFrame`.

Row rules are the spec's table ("Row rules"). Specifics:
- `subject_label`: `icd_names[concept_id]` for ICD-10-CM / ICD-9-CM subjects, else `""`.
- `mapping_provider`: `http://purl.obolibrary.org/obo/mondo/releases/<mondo_version>/mondo.owl` on `source_exact` rows and no-hop `standard_exact` rows, else `""`.
- `standard_exact` routes come from `build.mapping` rows with that (`standard_concept_id`, `mondo_id`): a route with `concept_id == standard_concept_id` is no hop (`MONDO:x same_as SCTID:y`), else `MONDO:x same_as <source curie> >Maps to> <standard curie>`. Routes sorted, joined by ` | `. Any no-hop route makes the row `skos:exactMatch` + `semapv:UnspecifiedMatching`; otherwise `skos:closeMatch` + `semapv:MappingChaining`.
- `hierarchy_flag`, `link_review` from `ladder.flag_of(std, mondo)` (level, review) on `standard_exact` rows.
- Rows sorted by `aou_rung`, `subject_id`, `object_id`.

- [ ] **Step 1: Write the failing tests** on the synthetic world, built as `build_mapping(W.mondo(), W.vocab(), guards=Guards(hierarchy_min_unrelated=3), rungs=COUNT_SPACES["source_climb_hpo"], hpo_sssom=parse_commons_sssom(W.HPO_COMMONS_SSSOM))`, with `identities` and `icd_names` from `W.vocab_frames()[0]`:

```python
def test_icd_source_exact_row_has_its_label():
    r = row(rows, "source_exact", "ICD10CM:A21.3", W.TUL)
    assert (r.predicate_id, r.subject_label, r.mapping_justification) == \
        ("skos:exactMatch", "icd A21.3", "semapv:UnspecifiedMatching")
    assert r.mapping_chain == "MONDO:0000020 same_as ICD10CM:A21.3"

def test_maps_to_only_link_is_a_close_match_with_its_chain_and_flag():
    r = row(rows, "standard_exact", "SCTID:s5000", W.TUL)
    assert (r.predicate_id, r.mapping_justification) == ("skos:closeMatch", "semapv:MappingChaining")
    assert r.mapping_chain == "MONDO:0000020 same_as ICD10CM:A21.3 >Maps to> SCTID:s5000"
    assert (r.hierarchy_flag, r.link_review) == ("flag", "pending")
    assert r.subject_label == ""

def test_a_pair_reached_directly_and_through_maps_to_is_exact_and_lists_both_routes():
    r = row(rows, "standard_exact", "SCTID:s1001", W.PPCM)
    assert r.predicate_id == "skos:exactMatch"
    assert r.mapping_chain == ("MONDO:0000010 same_as ICD10CM:O90.3 >Maps to> SCTID:s1001"
                               " | MONDO:0000010 same_as SCTID:s1001")

def test_a_standard_snomed_same_as_code_appears_once_per_rung():
    assert row(rows, "source_exact", "SCTID:s1001", W.PPCM).predicate_id == "skos:exactMatch"

def test_unknown_vocabulary_falls_back_to_omop_curie():
    assert S.curie(42, {42: ("OMOP Extension", "OMOP123")}) == "OMOP:42"
    assert S.curie(43, {}) == "OMOP:43"

def test_no_snomed_text_in_rows():
    names = {n for n in W.vocab_frames()[0].concept_name if n.startswith("concept ")}
    assert not names & set(rows.to_numpy().ravel())
```

(`row(df, rung, subject, object)` is a local helper returning the single matching row.)

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_sssom.py -q`. Expected: the new tests fail.
- [ ] **Step 3: Implement** `curie`, `CURIE_*`, `ROW_COLUMNS`, `mapping_rows`.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `sssom: rows for the source-exact and standard-exact rungs`.

### Task 6: Rows of the HPO, climb and exclusions files

**Files:**
- Modify: `aou_mondo/sssom.py`
- Test: `tests/test_sssom.py`

**Interfaces:**
- Consumes: `climb_chains`, `ClimbChain` (Task 4); `curie`, `ROW_COLUMNS` (Task 5); `guards.EXCLUSION_REASONS` (Task 3).
- Produces:
  - `sssom.hpo_rows(build, identities, hpo_label_of: dict[str, str]) -> pd.DataFrame`: `oboInOwl:hasDbXref`, `semapv:UnspecifiedMatching`, empty chain.
  - `sssom.climb_rows(build, identities, chains: dict, mondo_label_of) -> pd.DataFrame`: `skos:broadMatch`, `semapv:MappingChaining`; chain `SCTID:a >is_a> SCTID:b ... >standard_exact> MONDO:x` from `ClimbChain.chain` (empty when `None`); `climb_distance` = `ClimbChain.distance`; `chain_ambiguous` `"true"`/`"false"`; `hierarchy_flag`/`link_review` from `link_flags[(anchor, mondo)]`.
  - `sssom.excluded_rows(identities, mondo_label_of, released: set[tuple[int, str]], *, xrefs=G.EXCLUDED_MONDO_XREFS, maps_to=G.EXCLUDED_MAPS_TO, reasons=G.EXCLUSION_REASONS) -> tuple[pd.DataFrame, list[tuple]]`: per the spec's "The exclusions file"; `predicate_modifier` `Not`, justification `semapv:ManualMappingCuration`, `comment` = the reason, `aou_rung` empty (an exclusion belongs to no rung). An excluded xref's subject is `CURIE_PREFIX[vocab]:code` straight from the key. An excluded 'Maps to' whose `(standard_concept_id, mondo_id)` is in `released` gets no row; those keys are returned as the second value.

- [ ] **Step 1: Write the failing tests** (same synthetic build as Task 5):

```python
def test_hpo_row():
    r = row(hpo, "hpo_exact", "SCTID:190855004", "HP:0002917")
    assert (r.predicate_id, r.object_label) == ("oboInOwl:hasDbXref", "Hypomagnesemia")

def test_climb_row_carries_the_chain_and_the_anchor_flag():
    r = row(climb, "climb", "SCTID:s8400", W.TUL)          # GI-other climbs to the flagged GI link
    assert (r.predicate_id, r.climb_distance, r.chain_ambiguous) == ("skos:broadMatch", "1", "false")
    assert r.mapping_chain == "SCTID:s8400 >is_a> SCTID:s5000 >standard_exact> MONDO:0000020"
    assert r.hierarchy_flag == "flag"

def test_hpo_claimed_code_does_not_climb():
    assert "SCTID:190855004" not in set(climb.subject_id)

def test_excluded_xref_row():
    r = row(excl, "", "SCTID:111293003", W.THR)           # aou_rung is empty on exclusions
    assert (r.predicate_id, r.predicate_modifier) == ("skos:exactMatch", "Not")
    assert r.comment == G.EXCLUSION_REASONS[(W.THR, "SNOMED", "111293003")]

def test_excluded_maps_to_that_survives_another_way_gets_no_row():
    key = ("MONDO:0000010", "ICD10CM", "O90.3", W.C_PPCM)
    rows_, survivors = S.excluded_rows(ident, labels, {(W.C_PPCM, W.PPCM)}, xrefs=frozenset(),
                                       maps_to=frozenset({key}), reasons={key: "test"})
    assert rows_.empty and survivors == [key]
```

- [ ] **Step 2: Run.** Expected: new tests fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `sssom: rows for the HPO, climb and exclusions files`.

### Task 7: Metadata, writer, `export_sssom`, validation and the synthetic sample

**Files:**
- Modify: `aou_mondo/sssom.py`, `pyproject.toml`
- Create: `scripts/sssom_sample.py`
- Test: `tests/test_sssom.py`

**Interfaces:**
- Consumes: Tasks 4–6.
- Produces:
  - `sssom.SssomFile(NamedTuple)`: `name: str` (file stem), `metadata: dict`, `rows: pd.DataFrame`.
  - `sssom.EXTENSION_SLOTS = {"aou_rung": "xsd:string", "omop_concept_id": "xsd:integer", "mapping_chain": "xsd:string", "climb_distance": "xsd:integer", "chain_ambiguous": "xsd:boolean", "hierarchy_flag": "xsd:string", "link_review": "xsd:string"}`; each `extension_definitions` entry is `{slot_name, property: "https://github.com/oneilsh/aou-on-mondo/blob/HEAD/docs/sssom.md#<slot>", type_hint}`.
  - `sssom.export_sssom(build, identities, icd_names, isa_edges, mondo_label_of, hpo_label_of, *, mondo_version, release_tag="unreleased", mapping_date: str) -> tuple[list[SssomFile], dict]`: the four files in the order `aou_mondo`, `aou_mondo_hpo`, `aou_mondo_climb`, `aou_mondo_excluded`; the dict is a report (`chains`, `ambiguous`, `unrealised`, `excluded_survivors`).
  - `sssom.write_sssom(f: SssomFile, directory) -> Path`: `<directory>/<name>.sssom.tsv`; header lines prefixed `# `; every scalar emitted with `json.dumps` (valid YAML); nested `curie_map` and lists indented by two spaces; then the TSV with only the columns that are non-empty somewhere in the file (so the HPO file has no `climb_distance`); tabs and newlines in cells replaced by a space.

Metadata per the spec's "Metadata (every file)": `mapping_set_id` `https://github.com/oneilsh/aou-on-mondo/releases/download/<release_tag>/<name>.sssom.tsv`, `mapping_set_version` = `build.identity.key()`, `mapping_date`, `subject_source`/`object_source`, `see_also`, `curie_map` (only prefixes used in the file), `extension_definitions` (only slots present). The HPO file also gets `license: https://hpo.jax.org/app/license` and the description with the HPO statement (spec); the others get no `license`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_written_file_round_trips(tmp_path):
    files, report = exported()   # local helper: export_sssom on the Task 5 synthetic build, release_tag="t"
    p = S.write_sssom(files[0], tmp_path)
    back = read_sssom_tsv(p)
    assert len(back) == len(files[0].rows)
    header = yaml.safe_load("\n".join(l[2:] for l in p.read_text().splitlines() if l.startswith("# ")))
    assert header["mapping_set_version"] == build.identity.key()
    assert header["mapping_set_id"].endswith("/t/aou_mondo.sssom.tsv")
    assert "license" not in header

def test_hpo_file_carries_the_hpo_licence_and_statement(tmp_path):
    h = yaml_header(S.write_sssom(files[1], tmp_path))
    assert h["license"] == "https://hpo.jax.org/app/license"
    assert "2026-09-01" in h["mapping_set_description"]
    assert "cannot be rerun" in h["mapping_set_description"]

def test_header_survives_awkward_text(tmp_path):
    f = S.SssomFile("x", {"mapping_set_id": "https://e/x", "mapping_set_description": 'a: "b" # c'},
                    files[0].rows.head(1).assign(object_label="tab\there"))
    p = S.write_sssom(f, tmp_path)
    assert yaml_header(p)["mapping_set_description"] == 'a: "b" # c'
    assert read_sssom_tsv(p).object_label[0] == "tab here"

def test_files_validate_with_sssom_py(tmp_path):
    sssom = pytest.importorskip("sssom")
    for f in files:
        msdf = sssom.parsers.parse_sssom_table(S.write_sssom(f, tmp_path))
        assert len(msdf.df) == len(f.rows)
```

(`yaml` is the dev extra's pyyaml, test-only.)

- [ ] **Step 2: Run.** Expected: new tests fail (or the last one skips if sssom is absent).
- [ ] **Step 3: Implement.** Add `validate = ["sssom>=0.4.23"]` to `pyproject.toml` extras (not to `dev`). Install it locally: `.venv/bin/python -m pip install -e ".[dev,validate]"`.
- [ ] **Step 4: Run** `.venv/bin/python -m pytest tests/test_sssom.py -q`. Expected: PASS, nothing skipped locally. If sssom-py reports a schema problem, fix the writer, not the test.
- [ ] **Step 5: Write `scripts/sssom_sample.py`**: `main(argv=None) -> int`, option `--out` (default `runs/sssom-sample`); builds the synthetic world (it imports `tests/synthetic.py` by path), exports, writes the four files, prints their paths. Run it: `.venv/bin/python scripts/sssom_sample.py`. Expected: four files under `runs/sssom-sample/` (gitignored).
- [ ] **Step 6: Commit** `sssom: metadata, writer, export; synthetic sample script`.

### Task 8: `build_mapping.py --sssom`

**Files:**
- Modify: `scripts/build_mapping.py`
- Test: `tests/test_build_script.py`

**Interfaces:**
- Consumes: `export_sssom`, `write_sssom` (Task 7); `standard_condition_concepts`, `condition_isa_edges`, `identities`, `names` (vocab); `hpo_snomed_sssom` (Task 1).
- Produces: options `--sssom` (flag; config `sssom`), `--release-tag` (default `unreleased`; config `release_tag`), `--compare-hpo-source` (flag; config `compare_hpo_source`). With `--sssom`, for the guards-on build only, the files go to `<out>/guards_on/sssom/`. Identities: `standard_condition_concepts()` plus `vocab.identities(ids)` for ids still missing; ICD names: `vocab.names()` on the ICD-10-CM/ICD-9-CM subject ids; HPO labels from the HPO frame's `subject_label`.

Printed lines (they land in `summary.md`):
- `[sssom] <name>: <rows> rows · <raw> bytes · <gz> bytes gzipped` (gzip measured in memory, nothing gzipped on disk)
- `[sssom] <name> by rung and predicate: {json}`
- `[sssom] chains: <n> · ambiguous <a> · not realised <u>`
- `[sssom] excluded link survives via another source code: <key>` (one line each)
- with `--compare-hpo-source`: one more guards-on build with `--hpo-source obo`, then `[hpo-source] hpo_exact codes: obo <a> · mapping_commons <b>` and `[hpo-source] standard codes obo -> mapping_commons: {unchanged, retargeted, lost, gained}` (`compare_ladders`). No files written for that build.

- [ ] **Step 1: Write the failing test:**

```python
def test_sssom_option_writes_four_files_and_reports_sizes(monkeypatch, tmp_path, capsys):
    mod = _script(monkeypatch)
    assert mod.main(["--out", str(tmp_path), "--space", "source_climb_hpo", "--sssom",
                     "--compare-hpo-source", "--hierarchy-min-unrelated", "3"]) == 0
    d = tmp_path / "guards_on" / "sssom"
    assert sorted(p.name for p in d.iterdir()) == [
        "aou_mondo.sssom.tsv", "aou_mondo_climb.sssom.tsv",
        "aou_mondo_excluded.sssom.tsv", "aou_mondo_hpo.sssom.tsv"]
    out = capsys.readouterr().out
    assert "[sssom] aou_mondo_climb:" in out and "bytes gzipped" in out
    assert "[hpo-source] hpo_exact codes: obo" in out
```

and extend the config test with `sssom: true`, `release_tag: t1`: append `sssom`, `release_tag`, `compare_hpo_source` to the end of `config_argv`'s known-keys map (`sssom` and `compare_hpo_source` in `_FLAGS`), so the expected argv gains `"--sssom", "--release-tag", "t1"` after `"--compare-guards"`.

- [ ] **Step 2: Run.** Expected: FAIL.
- [ ] **Step 3: Implement.** Update the script docstring's Outputs list.
- [ ] **Step 4: Run** the full suite. Expected: all pass.
- [ ] **Step 5: Commit** `build_mapping: --sssom writes the SSSOM files and reports their sizes`.

### Task 9: Docs and the experiment

**Files:**
- Create: `docs/sssom.md`; experiment folder via `PATH="$PWD/.venv/bin:$PATH" make new-exp SLUG=sssom-export`
- Modify: `README.md`, `AGENTS.md`, `docs/explainers/2026-12-16-mondo-mapping-diagram.html`, `docs/explainers/README.md`, `dashboard/index.html` (methods tooltip), `dashboard/README.md`, `docs/decisions/README.md` if not done

- [ ] **Step 1: `docs/sssom.md`**, for a reviewer who knows SSSOM but not this repo:
  - the four files and what each holds;
  - the worked example from the spec conversation: an ICD-10-CM code in a Mondo label's `same_as` that 'Maps to' a SNOMED concept gives two rows (the table with `source_exact` and `standard_exact`), and why;
  - how to apply the files to OMOP records: source code against `source_exact`, else standard concept against `standard_exact`, else the HPO file, else the climb file; first hit wins (`CodeLadder.resolve`);
  - one `## <slot>` heading per extension slot (anchors match `EXTENSION_SLOTS`). `hierarchy_flag` gets a worked example: the tularemia case (a code that 'Maps to' a broad SNOMED concept under which SNOMED places ≥10 Mondo labels unrelated to the row's label → `flag`; 3–9 → `near`), what `link_review` `declared`/`kept`/`pending` mean, and that a climbed row inherits the flag of the link its chain ends at;
  - predicates and justifications with the SSSOM predicate-guide reasoning (closeMatch for 'Maps to' routes);
  - the HPO statement, and attribution owed to Mondo (CC BY 4.0) and HPO (cite Köhler et al. 2014, give the version, acknowledge).
- [ ] **Step 2: README, AGENTS.md** (outputs of `build_mapping.py`, the HPO xref source; AGENTS.md's active branch line stays `claude/cool-goodall-6tpuld`), **explainer + its README** (the HPO step's source and the HPO statement; link to `docs/sssom.md`), **dashboard footer and README**: the HPO statement plus HPO's acknowledgement text "This service/product is using the Human Phenotype Ontology (hp.obo 2026-06-23; SNOMED cross-references from monarch-mapping-commons 0707f87). Find out more at http://www.human-phenotype-ontology.org".
- [ ] **Step 3: Experiment `sssom-export`**: `config.yaml` with `entrypoint: python3 scripts/build_mapping.py`, `space: source_climb_hpo`, `universe: all`, `guards: "on"`, `sssom: true`, `compare_hpo_source: true`; README Intent (generate the files on the workbench for the maintainer to read there; measure sizes; HPO before/after), Run (the one chained command for branch `feat/sssom-export`), status pending. Note in the README that nothing leaves the workbench in this run.
- [ ] **Step 4: Run** `.venv/bin/python -m pytest -q`, `make zip`, `make build PY=.venv/bin/python`. Expected: all green.
- [ ] **Step 5: Commit** `docs: SSSOM column dictionary, HPO statement, experiment sssom-export`.
