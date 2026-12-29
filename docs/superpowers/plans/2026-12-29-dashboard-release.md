# Dashboard Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the release payloads to the Pages dashboard with the mapping identity in the footer, and prepare the old page's retirement.

**Architecture:** No new modules. A CDR label constant replaces the dataset id in payload metadata; the page footer reads `meta.identity`; the workflow's inline disclosure check moves into a script that also runs locally before payloads are committed; one workbench experiment produces the payloads.

**Tech Stack:** Python 3.10+, pandas, pytest; the static page (vanilla JS); GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-29-dashboard-release-design.md` (issue #3).

## Global Constraints

- Egress floor: `aou_mondo.disclosure.EGRESS_FLOOR = 20`; published cells at bin midpoints; no concept names in any published file.
- Never edit CHARMPheno from this repository.
- Work on branch `feat/dashboard-release`; the workbench command uses that branch.
- Every commit ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests: `.venv/bin/python -m pytest -q` (205 pass at the start).

## Review Focus

1. A payload directory containing the synthetic sample files: the check skips `*sample*` files, as the workflow does today.
2. A payload without `meta.identity` (the sample): the footer shows "—", no script error.
3. A `review.json` with concept names (the workbench `review.html` path): the check fails.
4. A nested payload directory (strategies write `<dir>/<strategy>/`): the check walks subdirectories, as the workflow's globs do.
5. The check run with no payloads at all: passes, and says it checked nothing.

---

### Task 1: CDR label, with its release date, in payload metadata

**Files:** Modify `aou_mondo/identity.py`, `aou_mondo/vocab.py`, `scripts/build_usage.py`; Test `tests/test_build_usage.py`, `tests/test_vocab_bigquery.py`, `tests/test_identity.py` (or the nearest identity test file)

**Interfaces:**
- `identity.cdr_label(release_date: str | None = None) -> str`: `"All of Us CDR v9 (2025-02-13)"`, or `"All of Us CDR v9"` without a date (maintainer, 2026-12-29: CDR versions get mid-version updates).
- `VocabSource.cdr_release_date() -> str | None`: OMOP `cdm_source.cdm_release_date` as `YYYY-MM-DD`. `FrameVocab` takes it as a constructor argument (default None). `BigQueryVocab` reads `MAX(cdm_release_date)` from `<cdr>.cdm_source`; on any error or no row it returns None and writes `[vocab] cdm_source: no release date (...)` to stderr.

- [ ] **Step 1: Failing tests:** `cdr_label("2025-02-13") == "All of Us CDR v9 (2025-02-13)"`, `cdr_label() == "All of Us CDR v9"`; `FrameVocab(..., cdr_release_date="2025-02-13").cdr_release_date()`; the BigQuery fake: the query names `cdm_source`, and a failing query returns None with the stderr line; `build_usage` payloads and `review.json` carry `meta["cdr"] == "All of Us CDR v9 (2025-02-13)"` when the synthetic vocab has that date, and `"All of Us CDR v9"` when it has none.
- [ ] **Step 2: Run** the three test files. Expected: FAIL.
- [ ] **Step 3: Implement**; `build_usage.py` sets `meta_base["cdr"]` and the review meta from `cdr_label(vocab.cdr_release_date())` (computed once) and prints `[usage] CDR: <label>`.
- [ ] **Step 4: Run** the full suite. Expected: PASS.
- [ ] **Step 5: Commit** `build_usage: publish the CDR version and release date, not the dataset id`.

### Task 2: Shared disclosure check script

**Files:** Create `scripts/check_dashboard_payloads.py`; Modify `.github/workflows/pages.yml`; Test `tests/test_check_dashboard.py`

**Interfaces:** Produces `main(argv=None) -> int` with a positional `dir` (default `dashboard`); returns 0 when every check passes, 1 otherwise; prints `safe: <path>` per checked payload, `checked 0 payloads` when none.

- [ ] **Step 1: Failing tests** (tmp dirs built with `build_usage.py` on the synthetic world, as `test_build_usage.py` does, or hand-written minimal payloads):
  - safe payloads in a nested dir → 0, and `safe:` lines printed;
  - a `*sample*` file with an unsafe cell is skipped → 0;
  - a payload with a cell of 7 → 1;
  - a `review.json` containing `"standard_concept_name"` → 1;
  - a `notes.html` file → 1;
  - an empty dir → 0 and `checked 0 payloads`.
- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_check_dashboard.py -q`. Expected: FAIL (no script).
- [ ] **Step 3: Implement** the script with the workflow's current logic (same globs, same keys); replace the workflow's inline Python with `python scripts/check_dashboard_payloads.py dashboard`.
- [ ] **Step 4: Run** the full suite and `.venv/bin/python scripts/check_dashboard_payloads.py dashboard`. Expected: PASS; `checked 0 payloads` (only samples committed today).
- [ ] **Step 5: Commit** `dashboard: one disclosure check script for local use and the Pages workflow`.

### Task 3: Footer shows the mapping identity

**Files:** Modify `dashboard/index.html` (`renderSource`), `dashboard/README.md`

- [ ] **Step 1:** Add to the footer, after `Mondo`: `guards <identity.guard_version>`, `HPO <hpo_version>`, `HPO xrefs <identity.hpo_source_version>`; the last span's `title` is the HPO statement ("HPO removed these SNOMED cross-references on 2026-09-01; they come from a pinned Monarch mapping commons file, so this step cannot be rerun on a current HPO release."). Missing values show "—". Values go through the page's existing escaping (`esc`) or `textContent`.
- [ ] **Step 2: Verify** with headless Chrome on (a) the committed sample (footer shows "—" for the three, no console error) and (b) a payload written by `build_usage.py` on the synthetic world copied into a temp copy of `dashboard/` (footer shows `guards-v6` and the HPO source).
- [ ] **Step 3:** `dashboard/README.md`: the footer now shows the identity.
- [ ] **Step 4: Commit** `dashboard: footer shows guard version and HPO source`.

### Task 4: Experiment, phase 2 close-out, phase 3 issue, notice draft

**Files:** Create experiment `usage-release` (`make new-exp SLUG=usage-release`); Modify `experiments/2026-12-14-guards-before-after/README.md`

- [ ] **Step 1:** Experiment config: `entrypoint: python3 scripts/build_usage.py`, `guards: "on"`, `hpo_first_only: false`, `max_gb: 200`, `timeout_min: 15`. README: intent (release payloads for Pages, issue #3), the one chained workbench command on `feat/dashboard-release`, the files to download (`mondo_usage.json`, `hpo_usage.json`, `review.json` from the run folder), and the local check before commit.
- [ ] **Step 2:** Phase 2 README: status `done`, one line noting it is superseded by `usage-release` for publication.
- [ ] **Step 3:** Open the phase 3 issue (strategy selector and comparison, split payload, deep links; from the 2026-12-14 design's Phases 3) and comment the notice draft on #3.
- [ ] **Step 4:** Full suite, `make zip`. Commit `experiment usage-release; phase 2 experiment closed`; push the branch.
