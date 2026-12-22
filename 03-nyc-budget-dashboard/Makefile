# Usage: make all TARGET=databricks    (or databricks_token, or duckdb for the local fallback)
TARGET ?= duckdb
PY  := .venv/bin/python
DBT := ../.venv/bin/dbt
# For setup only: the first Python that is 3.11 or newer. Override with: make setup PYTHON=/path/to/python
PYTHON = $(shell for p in python3 python3.14 python3.13 python3.12 python3.11; do \
	$$p -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null && echo $$p && break; done)

-include .env
export
unexport PYTHON

.PHONY: setup debug load build publish workbook docs all test-local refresh

setup:            ## create the virtual environment and install everything
	@test -n "$(PYTHON)" || { echo "Python 3.11 or newer is required. Install it, or run: make setup PYTHON=/path/to/python"; exit 1; }
	$(PYTHON) -m venv .venv
	.venv/bin/pip install -r requirements-dbt.txt

debug:            ## check the connection
	cd dbt_project && $(DBT) debug --target $(TARGET)

load:             ## download new publications and load them into bronze
	$(PY) -m etl.load_raw --target $(TARGET)

build:            ## run every model and test in dependency order
	cd dbt_project && $(DBT) build --target $(TARGET)

publish:          ## compare with the original pipeline, then export for Tableau
	$(PY) -m etl.publish --target $(TARGET)

workbook:         ## rebuild the Tableau workbook from the exports
	$(PY) tableau/build_workbook.py --marts tableau/exports --out "tableau/NYC Expense Budget Executive Summary.twbx"

docs:             ## write dbt docs and lineage to dbt_project/target/static_index.html
	cd dbt_project && $(DBT) docs generate --static --target $(TARGET)

# Each step runs only if the one before it succeeded, so failed tests are never published.
all:
	$(MAKE) load
	$(MAKE) build
	$(MAKE) publish
	$(MAKE) workbook

refresh:          ## check the source, and rebuild everything only if it changed
	$(PY) -m etl.refresh --target $(TARGET)

test-local:       ## quick check without a download or an account
	$(PY) -m unittest discover tests
	rm -f data/nyc_budget_fixture.duckdb
	$(PY) -m etl.fixture
	NYC_DUCKDB_PATH=$(CURDIR)/data/nyc_budget_fixture.duckdb $(PY) -m etl.load_raw --skip-extract --raw-dir data/fixture
	cd dbt_project && NYC_DUCKDB_PATH=$(CURDIR)/data/nyc_budget_fixture.duckdb $(DBT) build
	NYC_DUCKDB_PATH=$(CURDIR)/data/nyc_budget_fixture.duckdb $(PY) -m etl.publish
