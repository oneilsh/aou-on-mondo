# Mapping Explorer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A modal "mapping explorer" in the dashboard: every route from source codes to one
Mondo label (or HPO phenotype), with diagnoses on every step, and the flag neighbourhood
in place; plus the drawer changes that go with it.

**Architecture:** The page (`dashboard/index.html`, one file, no build step) gains an
explorer module that builds a provenance tree from the payload node's `source_codes`, lays
it out by role columns, and draws SVG in a zoomable frame. A new file,
`dashboard/flag_neighbourhood.json`, is built locally from the workbench export (experiment
`2026-12-30-1959-flag-neighbourhood`) plus the pinned Mondo release, fetched when the
neighbourhood is first opened. The mock-up in
`docs/superpowers/specs/assets/2026-12-30-mapping-explorer/` is the reference for layout
and behaviour (its merged view: `nbModel`, `bandKids`, `nbPlace`, `drawProv`).

**Tech Stack:** plain JS + inline SVG in `dashboard/index.html`; Python 3.12 (pandas) for the
file builder and the disclosure check; pytest; headless-Chrome harnesses
(`tests/dashboard/*.html`, driven by `run_harness` in `tests/test_dashboard_search.py`).

**Spec:** `docs/superpowers/specs/2026-12-30-mapping-explorer-design.md`

## Global Constraints

- No SNOMED CT text (concept names) in any committed or published file; SNOMED concepts show their code and link to Athena.
- No new counts: every number is a published cell (`n`, a 20-wide midpoint) or a sum of them.
- No review states anywhere (no "declared", "pending", "kept", "excluded", "not reviewed yet"); flags show the test's level (`flag` / `near`) and count only.
- No em dashes in the dialog's text.
- UI wording: "Explore mapping neighborhood", "neighborhood" in UI text; code, files and keys keep "neighbourhood".
- Custom concepts (payload vocabulary `?`) are called "custom concept" in the UI; the toggle is "Hide custom concepts".
- Drawer key text, exactly: `Key: ≡ same-as · → via SNOMED · ↑ climbed. Numbers are diagnoses (participants with that code), each the middle of its 20-wide range: 10* = 1–20, 30 = 21–40, 50 = 41–60, …` (an HPO phenotype adds `◆ HPO` to the key).
- Flag hover text, exactly: `Explore the mapping neighborhood for detail on flagged sources`.
- Flag colour: one colour, `var(--flag-declared)` (the explorer's orange), at opacity .55 for `near`.
- Relation colours: Mondo same_as `var(--accent)`; OMOP Maps to `var(--step1)`; SNOMED Is a `var(--cat-used-branch)` (violet); Mondo is_a `var(--axis-mondo)`; agreeing marker green `#2e7d32` / `#7fd07f` (dark), via a new token `--ok`.
- No graph-layout library; no new dependency of any kind in the page.
- Project wording rules (AGENTS.md "Wording"): "Mondo label", "HPO phenotype", "OHDSI standard concept", "source code"; never "own code" or a bare "term" in new text.

## Review Focus

1. A label whose link to its concept is flagged more than once (several flagged anchors, or both levels): each flagged anchor gets its own ⚑ line and neighbourhood; the header ⚑ opens the largest. Test in Task 6.
2. `flag_neighbourhood.json` missing, failing to load, or from another identity: the neighbourhood switch shows a notice in the card and draws nothing; the rest of the explorer works. Test in Task 6.
3. An HPO phenotype or a Mondo label with only source-exact codes (no SNOMED steps): the explorer draws, with no neighbourhood switch. Test in Task 5.
4. A label whose payload list is capped (400 of `n_source_codes`): the header says "(400 in this view)" and totals stay the payload's. Test in Task 5.
5. Narrow (520px) and short (700px) windows: the dialog, toolbar and card stay inside the window. Test in Task 4.

---

### Task 1: The dashboard's neighbourhood file

**Files:**
- Modify: `aou_mondo/flag_neighbourhood.py`
- Create: `scripts/flag_neighbourhood_payload.py`
- Test: `tests/test_flag_neighbourhood.py`

**Interfaces:**
- Consumes: `flag_neighbourhoods(build, vocab) -> dict` (exists); `aou_mondo.ontology.load_mondo`, `MondoRelease.parent_adj`, `.label_of`.
- Produces: `dashboard_file(nb: dict, mondo) -> dict` with this shape (Tasks 2 and 6 read it):
  ```
  {"identity": {..., "key": str},
   "concepts": {"<id>": "<SNOMED code>"},
   "edges": [[child, parent], ...],
   "mondo": {"<mondo id>": "<label>"},
   "flags": {"<concept id>": {
       "nodes": [ids], "labelled": {"<id>": [mondo ids]},
       "labels": {"<mondo id of a flagged label>": {
           "level": "flag"|"near", "n": int,
           "top": mondo id | null,
           "groups": [{"lca": mondo id, "up": int, "lpath": [mondo ids],
                       "toppath": [mondo ids], "u": [{"id": mondo id, "path": [mondo ids]}]}],
           "agree": [{"id": mondo id, "path": [mondo ids]}]}}}}}
  ```
  Every Mondo id that appears anywhere has its label in `mondo` (one table, so paths carry ids
  only: ruling of 2026-12-30, after the first build measured 2.8 MB gzipped with labels inline).
  `lpath`: the shared ancestor's child down to the flagged label (label included); `u.path` and
  `agree.path` the same, down to that label; `toppath` from the common top down to the shared
  ancestor (included). Shared ancestor: the common ancestor minimising (distance to the label +
  distance to the other), then distance to the label, then id. Logic as in
  `mockup_extract.py` (`up`, `flags_for`, the `toppath` and `agree` blocks).
  `scripts/flag_neighbourhood_payload.py --export <gz> --out dashboard/flag_neighbourhood.json`
  (pinned Mondo via `load_mondo(MONDO_VERSION)`), printing sizes.

- [ ] **Step 1: Write the failing tests** in `tests/test_flag_neighbourhood.py`:
  `test_dashboard_file_groups_the_labels_behind_the_flag` (synthetic world, `Guards(hierarchy_min_unrelated=3)`: the tularemia label under `str(W.C_GI)` has `n == 3`, one group with `lca == W.ROOT`, `up == 1`, `u` ids `{W.G1, W.G2, W.G3}`, each `path == [[g, label]]`, `lpath == [[W.TUL, "tularemia"]]`, `agree == []`);
  `test_dashboard_file_lists_agreeing_labels_with_their_path` (a hand-built `nb` and a three-node Mondo world: label L with child A whose concept is labelled under L's concept: `agree == [{"id": A, "label": ..., "path": [[A, ...]]}]`, and A not in any group);
  `test_dashboard_file_has_no_names_and_carries_the_identity` (`"concept 5000" not in repr(out)`, `out["identity"]["key"]`).
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q tests/test_flag_neighbourhood.py`. Expected: the three new tests FAIL (`dashboard_file` not defined).
- [ ] **Step 3: Implement `dashboard_file(nb, mondo) -> dict`** in `aou_mondo/flag_neighbourhood.py`, and the thin script `scripts/flag_neighbourhood_payload.py` (reads the gz, writes compact JSON, prints flags / concepts / edges / bytes).
- [ ] **Step 4: Run** the same command. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: dashboard_file, the explorer's neighbourhood file (Mondo side built locally)`.

### Task 2: The disclosure check learns the third file

**Files:**
- Modify: `scripts/check_dashboard_payloads.py`
- Test: `tests/test_check_dashboard.py`

**Interfaces:**
- Consumes: Task 1's file shape.
- Produces: `check_neighbourhood(path) -> list[str]` (problems; empty when safe); `main` counts `flag_neighbourhood.json` as a payload when present.

- [ ] **Step 1: Write the failing tests:** `test_neighbourhood_file_passes_and_counts` (a minimal valid file next to the two sample payloads: exit 0 with `--expect 3`); `test_neighbourhood_file_with_a_name_or_a_count_fails` (a file with a `"concept_name"` key, or any key among `count`, `n` outside a `labels` entry, `diagnoses`, `persons`: exit 1, the message names the file).
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q tests/test_check_dashboard.py`. Expected: the two new tests FAIL.
- [ ] **Step 3: Implement:** allowed keys only (the Task 1 shape; `n` only inside a `labels` entry, where it is a count of Mondo labels), no `NAME_KEYS`, identity present. Update the module docstring and its examples (`--expect 3`).
- [ ] **Step 4: Run** the same command. Expected: all PASS.
- [ ] **Step 5: Commit** `feat: disclosure check covers flag_neighbourhood.json`.

### Task 3: The drawer

**Files:**
- Modify: `dashboard/index.html`
- Test: `tests/dashboard/features_harness.html`, `tests/test_dashboard_features.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `openExplorer(id: string, opts?: {neighbourhood?: boolean, code?: number}) -> void` (a stub here that sets `window.__explorerOpened = {id, ...opts}`; Task 4 replaces its body). Elements: `#drawer-inner [data-explore]` (the button), `.flagmk[data-explore-flag]` (icons).

- [ ] **Step 1: Write the failing tests** (harness checks on a flagged label of the release payloads, as `test_flags_are_explained_in_plain_language` does today): the drawer has an "Explore mapping neighborhood" control above the source-code list, and clicking it calls `openExplorer(id)`; the flag shows as an icon whose `title` is exactly the hover text, coloured `--flag-declared`, and clicking it calls `openExplorer(id, {neighbourhood: true})`; clicking a source code calls `openExplorer(id, {code})` and no `#pathdlg` opens; the key line is exactly the constraint text; the roll-up has no "Used terms"; no "Shares diagnoses with"; no `#flag-help`. Replace the PR #17 flag-wording and explainer tests with these.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q tests/test_dashboard_features.py`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** the drawer changes; delete the flag-explainer module (`FLAG_FIGS`, `flagHelpHtml`, `#flag-help` CSS) and the path dialog (`#pathdlg`, `openPathDialog`, `pathHops`); keep `flagWords` short and review-free for the graph tooltip (`"May be too broad: its SNOMED concept also covers N Mondo diseases filed elsewhere in Mondo."` / `"Possibly broad: ..."`).
- [ ] **Step 4: Run** the full suite `.venv/bin/python -m pytest -q`. Expected: all PASS.
- [ ] **Step 5: Commit** `dashboard: drawer opens the mapping explorer; flag as an icon; drop path dialog and shares-with`.

### Task 4: The explorer dialog shell

**Files:**
- Modify: `dashboard/index.html`
- Create: `tests/dashboard/explorer_harness.html`, `tests/test_dashboard_explorer.py`

**Interfaces:**
- Consumes: `openExplorer` stub from Task 3.
- Produces: `openExplorer(id, opts)`, `closeExplorer()`; DOM `#explorer` (a `<dialog>`), `#ex-stage`, `#ex-svg > g#ex-vp`, `#ex-card`, `#ex-key`, toolbar ids `ex-all`, `ex-reset`, `ex-rel`, `ex-custom`, `ex-nb`, `ex-ag`, `ex-key-btn`, `ex-zin`, `ex-zout`, `ex-fit`; `exState = {id, sel, nb, ag, uAll, aAll, hideCustom, rel, expanded: Set, showAll: Set, vt: {x,y,k}}`; `exDraw()` (Task 5 fills it); `exFit(mode: "open"|"all")`.

- [ ] **Step 1: Write the failing tests** (`explorer_harness.html` serves `index.html` + the release payloads; `test_dashboard_explorer.py` mirrors `test_dashboard_features.py`): the dialog opens for a label and closes on × and Esc; wheel zoom changes `#ex-vp`'s transform; drag pans; Fit fits; Key opens and Esc closes it first; at 520×700 the dialog, the toolbar and the card stay inside the window (Review Focus 5).
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q tests/test_dashboard_explorer.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the modal, header, toolbar, frame, card, Key (legend and notes as the mock-up's Key, review-free, with "custom concept"), zoom/pan/fit (mock-up: `fit`, `zoomAt`, the pointer handlers), Esc order (Key, then selection, then the dialog).
- [ ] **Step 4: Run** the full suite. Expected: all PASS.
- [ ] **Step 5: Commit** `dashboard: the mapping explorer dialog (frame, zoom, key, card)`.

### Task 5: The provenance drawing

**Files:**
- Modify: `dashboard/index.html`
- Test: `tests/dashboard/explorer_harness.html`, `tests/test_dashboard_explorer.py`

**Interfaces:**
- Consumes: Task 4's state and frame; the payload node (`source_codes` with `id, vocab, code, n, step, std, path, flag`), `DATA.concepts`, `nihName`.
- Produces: `openExplorer`'s `opts.code` handling (expand the route to that code, select it, centre it); `exTree(node) -> root` (tree nodes `{t: "label"|"anchor"|"isa"|"src"|"more", key, id, vocab, code, n, step, rel, kids, parent, flow, nsrc, flag?}`; anchors: step 2's `std`, step 4's `path` end, step 3 as step 2 with an HPO phenotype root; step 1 codes are children of the root); `exLayout(root) -> {vis, X, rows}`; the drawing; `exCard()`.

- [ ] **Step 1: Write the failing tests:**
  `opening view hides nothing larger than it shows` (for the three mock-up labels MONDO:0000190, MONDO:0000437, MONDO:0005178: every hidden code's `n` ≤ every shown code's; 7 / 11 / 31 codes shown);
  `edges point the way relations are stated` (Maps to and Is a heads at the parent end, same_as at the code end; a code that is its own standard concept draws a dashed Maps to);
  `relation names are all on or all off`;
  `a straight Is a run folds to one edge reading "Is a · n steps"` (MONDO:0000437 has one) `and the card lists every step`;
  `the card chain for a climbed code` (ICD10CM G11.10 of MONDO:0000437: four hops, chips `OMOP Maps to →`, `SNOMED Is a →`, `← Mondo same_as`, no em dash);
  `hide custom concepts` (MONDO:0005178 Expand all: none drawn; header "184 custom concepts hidden (2,760)");
  `the label opens centred` (its box centre within 10px of the frame centre);
  `opening with a code selects it` (`openExplorer("MONDO:0000437", {code: <G11.10's id>})`: that code is selected, its route lit and in view, the card shows its chain);
  Review Focus 3 (an HPO phenotype and a source-exact-only label draw, without the ⚑ switch) and 4 (MONDO:0005178's header "(400 in this view)").
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q tests/test_dashboard_explorer.py`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** after the mock-up's `prep`, `pickCodes`, `visKids`, `summary`, `openAll`, `applyHide` and `drawProv` (without the neighbourhood and the retired flag views), with the central label's style (`.bx.label`: 4px Mondo-pink border, 30% tint, 17px bold title), the S badge, arrowheads sized `7 + 1.15·width`, the "keep the clicked box in place" rule, and ICD names from `nihName`.
- [ ] **Step 4: Run** the full suite. Expected: all PASS.
- [ ] **Step 5: Commit** `dashboard: the explorer's provenance drawing`.

### Task 6: The flag neighbourhood in the explorer

**Files:**
- Modify: `dashboard/index.html`
- Create: `dashboard/flag_neighbourhood.json` (built by Task 1's script from the downloaded export; the maintainer has the export in `~/Downloads/flag_neighbourhood.json.gz`)
- Test: `tests/dashboard/explorer_harness.html`, `tests/test_dashboard_explorer.py`

**Interfaces:**
- Consumes: Task 1's file; Task 5's tree and layout; payload nodes of the other labels (their `source_codes`, `count`).
- Produces: `exNeighbourhood()` (fetch once, check `identity.key` against the payload's `meta.identity`), `nbModel`, `bandKids`, `nbPlace` as in the mock-up.

- [ ] **Step 1: Build the file** with `scripts/flag_neighbourhood_payload.py --export ~/Downloads/flag_neighbourhood.json.gz --out dashboard/flag_neighbourhood.json`, then `.venv/bin/python scripts/check_dashboard_payloads.py dashboard --expect 3`. Expected: "checked 3 payloads", exit 0.
- [ ] **Step 2: Write the failing tests:** folded by default; opening it (switch, ⚑ line, header ⚑) draws the band, the labels and the Mondo side and zooms to them; ghost Is a edges are faint and carry no count, the flows into other labels' concepts carry counts (MONDO:0005178: SNOMED 8847002 carries 82,870 to spondylosis); a band code's card ends at its own label; agreeing labels only with their switch, to the left of the label with Mondo is_a edges into it, ✓ and green stripe; ⚑ labels with orange stripe; more than 12 labels shows 8 and "+ N more · show" (MONDO:0000437: "+ 10 more", agreeing "+ 54 more"); the label stays centred-box styled in its Mondo position; Review Focus 1 (several flagged anchors) and 2 (a harness that serves no file, and one with a wrong identity: a notice, nothing drawn, no script error).
- [ ] **Step 3: Run** `.venv/bin/python -m pytest -q tests/test_dashboard_explorer.py`. Expected: the new tests FAIL.
- [ ] **Step 4: Implement** after the mock-up's merged view (`nbModel`, `bandKids`, `nbPlace`; its Mondo side: one hierarchy, root at the far right, labels at their true depth, the flagged label's box moved to its place via `M.rootX`).
- [ ] **Step 5: Run** the full suite. Expected: all PASS.
- [ ] **Step 6: Commit** `dashboard: the flag neighbourhood in the explorer, and its file`.

### Task 7: Deep links, docs and wrap-up

**Files:**
- Modify: `dashboard/index.html`, `dashboard/README.md`, `README.md` (dashboard section), `.github/workflows/pages.yml` (`--expect` if it passes one), `experiments/2026-12-30-1959-flag-neighbourhood/README.md` (Interpretation: the file shipped)
- Test: `tests/dashboard/features_harness.html`, `tests/test_dashboard_features.py`

**Interfaces:**
- Consumes: `captureLinkState`, `applyLinkFromHash`, `exState`.
- Produces: link state key `x: {id, nb, ag, sel}` (absent when the explorer is closed).

- [ ] **Step 1: Write the failing test:** a link captured with the explorer open on MONDO:0000437, neighbourhood and agreeing labels open and a code selected, opened in a fresh frame, reopens the same state.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest -q tests/test_dashboard_features.py`. Expected: FAIL.
- [ ] **Step 3: Implement** the link state; update `dashboard/README.md` (the explorer, the drawer, the neighbourhood file and how it is built, `--expect 3`), and the top README's dashboard section.
- [ ] **Step 4: Run** the full suite and `make zip && make build`. Expected: all PASS, both builds green.
- [ ] **Step 5: Commit** `dashboard: explorer deep links; docs`, push `feat/provenance-view`, open the PR (closes PR #17 in its body), and stop: merging is the maintainer's call.
