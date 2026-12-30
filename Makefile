DEV_DIR := .dev
BUILD_DIR := $(DEV_DIR)/build
DIST_DIR := $(DEV_DIR)/dist
EGG_INFO_DIR := src/modwire.egg-info
PROJECT_ROOT := $(CURDIR)
TEST_WORKERS ?= auto
BIG_PROJECT_ARGS ?=

export PYTHONPYCACHEPREFIX := $(PROJECT_ROOT)/$(DEV_DIR)/cache/python
export UV_CACHE_DIR := $(PROJECT_ROOT)/$(DEV_DIR)/cache/uv

.PHONY: big-projects build cache-benchmark ci docs docs-check docs-linkcheck docs-links docs-lock extraction-matrix extractor-check format format-check host-check lint package-check report-benchmark scan-benchmark scan-benchmark-fixture test type-check

format:
	uv run ruff format src tests scripts

format-check:
	uv run ruff format --check src tests scripts

lint:
	uv run ruff check src tests scripts

type-check:
	uv run pyright src/modwire

test: docs-links
	mkdir -p $(DEV_DIR)/testing
	uv run python -m pytest -p scripts.check_language_coverage -n $(TEST_WORKERS) --maxprocesses=4 --dist=worksteal

extraction-matrix:
	uv run python -m tests.support.extraction_matrix . $(DEV_DIR)/reports/extraction-matrix.json

big-projects:
	uv run python -u -m tests.extraction.big_projects.run $(BIG_PROJECT_ARGS)

scan-benchmark-fixture:
	uv run python -m tests.extraction.scan_benchmark.prepare --root .dev/benchmarks/scan-project --source-template "$(SCAN_BENCHMARK_SOURCE)"

scan-benchmark:
	uv run python -m tests.extraction.scan_benchmark.run --root .dev/benchmarks/scan-project --language "$(SCAN_BENCHMARK_LANGUAGE)" --excluded-pattern 'example_excluded/**'

cache-benchmark:
	uv run python -m scripts.benchmarks.cache.run --root "$(CACHE_BENCHMARK_ROOT)" --language "$(CACHE_BENCHMARK_LANGUAGE)" --cache-directory .dev/benchmarks/cache --incremental-source "$(CACHE_BENCHMARK_SOURCE)" --replacement-source "$(CACHE_BENCHMARK_REPLACEMENT)"

report-benchmark:
	uv run python -m scripts.benchmarks.report.run --root "$(REPORT_BENCHMARK_ROOT)" --language "$(REPORT_BENCHMARK_LANGUAGE)" --cache-directory "$(REPORT_BENCHMARK_CACHE)" --cache-namespace "$(REPORT_BENCHMARK_NAMESPACE)"

docs-check: docs-links
	PYTHONPATH=src uv run --isolated --locked --with-requirements docs/requirements.lock sphinx-build -W --keep-going -E -a -b html docs docs/_build/html

docs:
	PYTHONPATH=src uv run --isolated --locked --with-requirements docs/requirements.lock sphinx-build -b html docs docs/_build/html

docs-links:
	uv run --isolated --no-project --python 3.12 python scripts/check_docs_links.py

docs-linkcheck:
	PYTHONPATH=src uv run --isolated --locked --with-requirements docs/requirements.lock sphinx-build -W --keep-going -E -a -b linkcheck docs docs/_build/linkcheck

docs-lock:
	uv pip compile --python-version 3.12 --universal --output-file docs/requirements.lock docs/requirements.in

build:
	rm -rf $(BUILD_DIR) $(DIST_DIR) $(EGG_INFO_DIR)
	uv build --out-dir $(DIST_DIR)

package-check: build
	uv run twine check $(DIST_DIR)/*

extractor-check:
	uv run python -m scripts.check_extractors

host-check: format-check lint type-check test docs-check package-check

ci: host-check extractor-check
