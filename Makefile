# aou-on-mondo task layer. Run from the repository root.
PY ?= python3

# Where run outputs go on the workbench (the staging bucket mount). CHARMPheno's runs
# live beside this in runs/: never point RUNS_ROOT there.
RUNS_ROOT ?= $(HOME)/workspace/dataproc-staging-bayesian-phenotyping-for-rare-disease-v9/aou-on-mondo-runs

.PHONY: help install test build zip run-exp aou-run new-exp new-decision new-insight clean

help:
	@echo "  install        editable install with the runner and pytest (FORCE=1 to redo)"
	@echo "  test           unit tests (synthetic fixtures; no BigQuery, no Spark)"
	@echo "  build / zip    wheel + sdist / flat --py-files archive of aou_mondo"
	@echo "  new-exp        scaffold experiments/YYYY-MM-DD-HHMM-<slug>/: SLUG=<slug>"
	@echo "  run-exp        run an experiment: SLUG=<slug> (or the next pending one)"
	@echo "  aou-run        workbench: pull, install, test, run SLUG=<slug> into RUNS_ROOT"
	@echo "  new-decision   dated ADR in docs/decisions/: SLUG=<slug>"
	@echo "  new-insight    dated insight in docs/insights/: SLUG=<slug>"

INSTALL_PROBE = command -v run-experiment && $(PY) -c "import yaml, pytest, aou_mondo"
install:
	@if [ -z "$(FORCE)" ] && ( $(INSTALL_PROBE) ) >/dev/null 2>&1; then \
		echo "install: already installed (make install FORCE=1 to reinstall)"; \
	else \
		$(PY) -m pip install -e ".[dev]"; \
	fi

test:
	$(PY) -m pytest -q

build:
	$(PY) -m pip wheel --no-deps -w dist .

zip:
	mkdir -p dist && rm -f dist/aou_mondo.zip
	zip -qr dist/aou_mondo.zip aou_mondo -x '*__pycache__*'

run-exp:
	RUNS_ROOT='$(RUNS_ROOT)' run-experiment $(if $(SLUG),--slug $(SLUG),--next)

# One command per workbench session: make aou-run SLUG=<slug>
aou-run:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<slug>"; exit 1; }
	git pull --ff-only
	$(MAKE) install
	$(MAKE) test
	mkdir -p '$(RUNS_ROOT)'
	RUNS_ROOT='$(RUNS_ROOT)' run-experiment --slug '$(SLUG)'

new-exp:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<kebab-slug>"; exit 1; }
	new-experiment $(SLUG)

new-decision:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<kebab-slug>"; exit 1; }
	new-decision $(SLUG)

new-insight:
	@test -n "$(SLUG)" || { echo "ERROR: set SLUG=<kebab-slug>"; exit 1; }
	new-insight $(SLUG)

clean:
	rm -rf dist build *.egg-info .pytest_cache
