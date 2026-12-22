"""Load the raw publications into the bronze schema (Databricks or local DuckDB).

    python -m etl.load_raw --target databricks     # download new publications, then load them
    python -m etl.load_raw --target duckdb --skip-extract

Each publication is written as an all-text Parquet file. For Databricks the file goes to a
Unity Catalog volume and then into a Delta table. Loading is incremental and safe to rerun:
a publication is replaced as a whole, and skipped when its row count already matches the API.
Parquet is used because some text fields contain line breaks, which are easy to misread in CSV.
"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import duckdb

from etl.extract import extract
from etl.warehouse import ROOT, TARGETS, catalog, connect

RAW_DIR = ROOT / "data" / "raw"
log = logging.getLogger("load_raw")


def to_parquet(csv_path: Path) -> tuple[Path, list[str], int]:
    """Convert one raw CSV to text-only Parquet. Returns (path, column names, row count)."""
    out = csv_path.with_suffix(".parquet")
    src = f"read_csv('{csv_path}', header=true, all_varchar=true)"
    with duckdb.connect() as con:
        con.execute(f"COPY (SELECT *, '{csv_path.name}' AS _source_file FROM {src}) TO '{out}' (FORMAT PARQUET)")
        columns = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{out}'").fetchall()]
        n = con.execute(f"SELECT count(*) FROM '{out}'").fetchone()[0]
    return out, columns, n


def setup(cur, target: str, columns: list[str]) -> None:
    for schema in ("bronze", "silver", "gold"):
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    if target != "duckdb":
        cur.execute("CREATE VOLUME IF NOT EXISTS bronze.landing")
    cols = ", ".join(f"{c} STRING" for c in columns)
    cur.execute(f"CREATE TABLE IF NOT EXISTS bronze.raw_expense_budget ({cols}, _loaded_at TIMESTAMP)")
    cur.execute("CREATE TABLE IF NOT EXISTS bronze.ingestion_log (publication_date STRING, "
                "source_row_count BIGINT, source_file STRING, loaded_at TIMESTAMP)")
    cur.execute("SELECT * FROM bronze.raw_expense_budget LIMIT 0")
    existing = [d[0] for d in cur.description]
    if existing != columns + ["_loaded_at"]:
        raise SystemExit("The source columns changed. Review the change, drop bronze.raw_expense_budget, "
                         f"and rerun.\n  table: {existing}\n  file:  {columns}")


def load_publication(cur, target: str, pub: str, parquet: Path, columns: list[str], n: int) -> None:
    cols = ", ".join(columns)
    if target == "duckdb":
        cur.execute("BEGIN")
        cur.execute(f"DELETE FROM bronze.raw_expense_budget WHERE publication_date = '{pub}'")
        cur.execute(f"INSERT INTO bronze.raw_expense_budget SELECT {cols}, current_timestamp FROM '{parquet}'")
        cur.execute(f"DELETE FROM bronze.ingestion_log WHERE publication_date = '{pub}'")
        cur.execute(f"INSERT INTO bronze.ingestion_log VALUES ('{pub}', {n}, '{parquet.stem}.csv', current_timestamp)")
        cur.execute("COMMIT")
        return
    volume_file = f"/Volumes/{catalog()}/bronze/landing/{parquet.name}"
    cur.execute(f"PUT '{parquet}' INTO '{volume_file}' OVERWRITE")
    # REPLACE WHERE swaps one publication in a single Delta commit, so a rerun never duplicates rows.
    cur.execute(f"INSERT INTO bronze.raw_expense_budget REPLACE WHERE publication_date = '{pub}' "
                f"SELECT {cols}, current_timestamp() FROM parquet.`{volume_file}`")
    cur.execute(f"INSERT INTO bronze.ingestion_log REPLACE WHERE publication_date = '{pub}' "
                f"SELECT '{pub}', CAST({n} AS BIGINT), '{parquet.stem}.csv', current_timestamp()")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--target", choices=TARGETS, default="duckdb")
    p.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    p.add_argument("--skip-extract", action="store_true", help="use raw files already on disk")
    p.add_argument("--full-refresh", action="store_true", help="download and reload every publication")
    p.add_argument("--reload", nargs="*", default=[], metavar="YYYYMMDD",
                   help="publications to reload even if their row count matches (corrected in place)")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("databricks").setLevel(logging.WARNING)

    raw_dir = args.raw_dir.resolve()
    if args.skip_extract:
        manifest = json.loads((raw_dir / "_manifest.json").read_text())
    else:
        manifest = extract(raw_dir, full_refresh=args.full_refresh)

    files = {pub: raw_dir / f"expense_budget_{pub}.csv" for pub in manifest}
    _, columns, _ = to_parquet(files[max(files)])

    with connect(args.target) as con, con.cursor() as cur:
        setup(cur, args.target, columns)
        cur.execute("SELECT publication_date, count(*) FROM bronze.raw_expense_budget GROUP BY publication_date")
        loaded = {r[0]: r[1] for r in cur.fetchall()}

        stale = sorted(set(loaded) - set(manifest))
        if stale:
            raise SystemExit(f"The warehouse has publications the source no longer lists: {stale}. "
                             "Check why before deleting them.")

        for pub, expected in sorted(manifest.items()):
            if not args.full_refresh and pub not in args.reload and loaded.get(pub) == expected:
                continue
            parquet, cols, n = to_parquet(files[pub])
            if n != expected:
                raise SystemExit(f"{pub}: file has {n} rows but the API reported {expected}")
            if cols != columns:
                raise SystemExit(f"{pub}: columns differ from the latest publication: {set(cols) ^ set(columns)}")
            load_publication(cur, args.target, pub, parquet, columns, expected)
            log.info("  loaded %s (%d rows)", pub, n)

        cur.execute("SELECT count(*) FROM bronze.raw_expense_budget")
        total = cur.fetchone()[0]
    if total != sum(manifest.values()):
        raise SystemExit(f"Bronze has {total} rows but the API reported {sum(manifest.values())}")
    log.info("bronze.raw_expense_budget: %d rows in %d publications, matching the source", total, len(manifest))


if __name__ == "__main__":
    main()
