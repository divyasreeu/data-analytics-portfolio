"""Compare the dbt tables with the original pipeline's output, then export them for Tableau.

    python -m etl.publish --target databricks

The original DuckDB pipeline's tables in data/marts/ are the baseline. All nine must match row
for row, or nothing is exported. Use --no-baseline after loading a publication that is newer
than the baseline (or rerun etl.pipeline first so both cover the same snapshot).
"""
from __future__ import annotations

import argparse

import duckdb

from etl.warehouse import ROOT, TARGETS, connect

BASELINE = ROOT / "data" / "marts"
EXPORTS = ROOT / "tableau" / "exports"
COMPARED = ["dim_agency", "dim_fiscal_year", "dim_publication", "dim_unit_of_appropriation", "dim_object_class",
            "fact_budget_annual", "fact_budget_cycle", "tableau_budget_annual", "tableau_budget_cycle"]
EXPORTED = ["tableau_budget_annual", "tableau_budget_cycle", "rpt_city_budget_annual",
            "rpt_agency_budget_annual", "rpt_category_budget_annual", "rpt_executive_summary"]
# The one intended difference: dbt labels blank object classes instead of leaving them NULL.
RELABELLED = {"object_class_number": "NA", "object_class_name": "UNSPECIFIED", "object_class": "UNSPECIFIED"}


def fetch(cur, target: str, table: str):
    if target == "duckdb":
        return cur.sql(f"SELECT * FROM gold.{table}").to_arrow_table()
    cur.execute(f"SELECT * FROM gold.{table}")
    return cur.fetchall_arrow()


def compare(local: duckdb.DuckDBPyConnection, table: str) -> tuple[int, int, int]:
    """Return (rows, rows only in the baseline, rows only in dbt)."""
    base = f"read_parquet('{BASELINE / table}.parquet')"
    columns = local.execute(f"DESCRIBE SELECT * FROM {base}").fetchall()

    def normalised(source: str) -> str:
        exprs = []
        for name, dtype, *_ in columns:
            if dtype.startswith("DECIMAL") or dtype in ("DOUBLE", "HUGEINT"):
                exprs.append(f"CAST({name} AS DECIMAL(20,2)) AS {name}")
            elif name in RELABELLED:
                exprs.append(f"coalesce({name}, '{RELABELLED[name]}') AS {name}")
            else:
                exprs.append(f"CAST({name} AS {dtype}) AS {name}")
        return f"SELECT {', '.join(exprs)} FROM {source}"

    a, b = normalised(base), normalised(table)
    count = lambda q: local.execute(f"SELECT count(*) FROM ({q})").fetchone()[0]
    return count(b), count(f"{a} EXCEPT ALL {b}"), count(f"{b} EXCEPT ALL {a}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--target", choices=TARGETS, default="duckdb")
    p.add_argument("--no-baseline", action="store_true", help="skip the comparison with data/marts")
    p.add_argument("--check-only", action="store_true", help="compare, but export nothing")
    args = p.parse_args()

    local = duckdb.connect()
    with connect(args.target) as con, con.cursor() as cur:
        for table in dict.fromkeys(COMPARED + EXPORTED):
            local.register(table, fetch(cur, args.target, table))

    if not args.no_baseline:
        print(f"{'table':28}{'rows':>8}{'missing':>9}{'extra':>7}")
        bad = 0
        for table in COMPARED:
            rows, missing, extra = compare(local, table)
            bad += bool(missing or extra)
            print(f"{table:28}{rows:>8}{missing:>9}{extra:>7}  {'MATCH' if not (missing or extra) else 'DIFFERENT'}")
        if bad:
            raise SystemExit(f"{bad} table(s) differ from the baseline. Nothing exported.")

    if args.check_only:
        print("check only: nothing exported")
        return

    EXPORTS.mkdir(parents=True, exist_ok=True)
    for table in EXPORTED:
        local.execute(f"COPY (SELECT * FROM {table} ORDER BY ALL) TO '{EXPORTS / table}.csv' (HEADER)")
    print(f"exported {len(EXPORTED)} tables to {EXPORTS.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
