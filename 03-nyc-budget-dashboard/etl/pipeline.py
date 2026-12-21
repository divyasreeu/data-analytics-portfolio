"""NYC Expense Budget ETL: NYC Open Data API -> DuckDB warehouse -> BI-ready files (Tableau).

Usage:
    python -m etl.pipeline                 # incremental: only downloads new publications
    python -m etl.pipeline --full-refresh  # re-download everything
    python -m etl.pipeline --skip-extract  # rebuild the warehouse from files already on disk
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

import duckdb

from etl.extract import extract

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
MART_DIR = ROOT / "data" / "marts"
DB_PATH = ROOT / "data" / "nyc_budget.duckdb"
SQL_DIR = ROOT / "sql"
SEED_DIR = ROOT / "seeds"

TRANSFORMS = ["01_staging.sql", "02_dimensions.sql", "03_facts.sql", "05_tableau.sql"]
CHECKS = "04_data_quality.sql"
EXPORT_TABLES = [
    "dim_agency", "dim_fiscal_year", "dim_publication",
    "dim_unit_of_appropriation", "dim_object_class",
    "fact_budget_annual", "fact_budget_cycle",
    "tableau_budget_annual", "tableau_budget_cycle",
]

log = logging.getLogger("etl")


class DataQualityError(Exception):
    pass


def load(con: duckdb.DuckDBPyConnection) -> int:
    """Load every raw CSV into one all-VARCHAR table, and the seed files."""
    raw_glob = str(RAW_DIR / "expense_budget_*.csv")
    con.execute(f"""
        CREATE OR REPLACE TABLE raw_expense_budget AS
        SELECT * FROM read_csv('{raw_glob}', header=true, all_varchar=true,
                               union_by_name=true, filename=true)
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE seed_agency_service_area AS
        SELECT * FROM read_csv('{SEED_DIR / "agency_service_area.csv"}', header=true, all_varchar=true)
    """)
    return con.execute("SELECT count(*) FROM raw_expense_budget").fetchone()[0]


def transform(con: duckdb.DuckDBPyConnection) -> None:
    for name in TRANSFORMS:
        t = time.perf_counter()
        con.execute((SQL_DIR / name).read_text())
        log.info("  ran %s (%.1fs)", name, time.perf_counter() - t)


def run_checks(con: duckdb.DuckDBPyConnection) -> None:
    text = (SQL_DIR / CHECKS).read_text()
    blocks = text.split("\n-- check:")[1:]  # only markers at the start of a line
    failures = []
    for block in blocks:
        title, _, sql = block.partition("\n")
        rows = con.execute(sql).fetchall()
        status = "PASS" if not rows else "FAIL"
        log.info("  [%s] %s", status, title.strip())
        if rows:
            failures.append((title.strip(), rows[:5]))
    if failures:
        detail = "\n".join(f"- {t}: {r}" for t, r in failures)
        raise DataQualityError(f"{len(failures)} data quality check(s) failed:\n{detail}")


def export(con: duckdb.DuckDBPyConnection) -> None:
    MART_DIR.mkdir(parents=True, exist_ok=True)
    for table in EXPORT_TABLES:
        for fmt, opts in (("csv", "(HEADER, DELIMITER ',')"), ("parquet", "(FORMAT PARQUET)")):
            out = MART_DIR / f"{table}.{fmt}"
            # ORDER BY ALL keeps output stable between runs, so git diffs show only real changes
            con.execute(f"COPY (SELECT * FROM {table} ORDER BY ALL) TO '{out}' {opts}")
        n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        log.info("  exported %-28s %8d rows", table, n)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--full-refresh", action="store_true", help="re-download all publications")
    parser.add_argument("--skip-extract", action="store_true", help="use raw files already on disk")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-5s %(message)s", datefmt="%H:%M:%S")

    start = time.perf_counter()
    log.info("EXTRACT")
    if args.skip_extract:
        manifest = json.loads((RAW_DIR / "_manifest.json").read_text())
        log.info("  skipped; using %d publications on disk", len(manifest))
    else:
        manifest = extract(RAW_DIR, full_refresh=args.full_refresh)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DB_PATH)) as con:
        log.info("LOAD")
        n = load(con)
        expected = sum(manifest.values())
        if n != expected:
            raise DataQualityError(f"Loaded {n} rows but the API reported {expected}")
        log.info("  loaded %d rows (matches API row count)", n)

        log.info("TRANSFORM")
        transform(con)

        log.info("DATA QUALITY")
        run_checks(con)

        log.info("EXPORT")
        export(con)

    log.info("Done in %.1fs. Warehouse: %s", time.perf_counter() - start, DB_PATH.relative_to(ROOT))


if __name__ == "__main__":
    main()
