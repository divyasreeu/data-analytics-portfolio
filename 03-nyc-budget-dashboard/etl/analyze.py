"""Run the queries in sql/analysis.sql against the warehouse and print the results."""
from __future__ import annotations

import duckdb

from etl.pipeline import DB_PATH, SQL_DIR


def main() -> None:
    text = (SQL_DIR / "analysis.sql").read_text()
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        for block in text.split("\n-- q:")[1:]:
            title, _, sql = block.partition("\n")
            print(f"\n## {title.strip()}")
            con.sql(sql).show(max_rows=50)


if __name__ == "__main__":
    main()
