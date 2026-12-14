# aou-on-mondo task layer. Run from the repository root.
PY ?= python3

.PHONY: test build zip mapping clean

test:            ## unit tests (synthetic fixtures; no BigQuery, no Spark)
	$(PY) -m pytest -q

build:           ## wheel + sdist into dist/
	$(PY) -m pip wheel --no-deps -w dist .

zip:             ## flat archive for Spark --py-files
	mkdir -p dist && rm -f dist/aou_mondo.zip
	zip -qr dist/aou_mondo.zip aou_mondo -x '*__pycache__*'

# Build the guarded ladder on the workbench (BigQuery). OUT is the run directory.
#   make mapping OUT=runs/2026-12-15-first-build ARGS="--compare-guards"
mapping:
	$(PY) scripts/build_mapping.py --out $(OUT) $(ARGS)

clean:
	rm -rf dist build *.egg-info .pytest_cache
