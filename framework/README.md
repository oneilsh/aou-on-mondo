# framework/

The experiment runner and scaffolders, vendored from
[oneilsh/aou-research-template](https://github.com/oneilsh/aou-research-template) at commit
a46055f. Installed as the `utilities` package (`pip install -e ".[dev]"`) with console
scripts `run-experiment`, `new-experiment`, `new-decision` and `new-insight`.

- `utilities/runner.py`: merges `experiments/_defaults.yaml` with an experiment's
  `config.yaml`, runs its entrypoint with `--config <run dir>/config.yaml`, and writes a
  scrubbed `summary.md` to `$RUNS_ROOT/<experiment folder>/`.
- `utilities/sanitize.py`: the scrubber (drops row-level-looking lines from the record).
- `utilities/cli/`: `new` (experiment folders), `newdoc` (dated ADRs and insights), `run`.
- `meta_process/`: entry templates for ADRs and insights, and the review-log skeleton.

Not vendored: `workspace.py` (Verily resource discovery), `cache.py` and the R helpers
(`cached_query`), which this Python-only repository does not use. `aou_mondo` does not
import `utilities`; the runner only dispatches scripts.

To update, re-copy from the template and keep local changes minimal; record any here.
Local changes: `test_new_experiment.py` checks this repo's `_template` (a Python
entrypoint) instead of the template's R one.
- 2026-12-14: experiment folders carry a UTC time, `YYYY-MM-DD-HHMM-<slug>` (`cli/new.py`
  scaffolds it; `runner.py` and `slugcheck.py` read both forms), ADR
  `2026-12-14-experiment-folders-carry-a-time`. Tests added for both forms. Worth
  offering upstream to aou-research-template.
