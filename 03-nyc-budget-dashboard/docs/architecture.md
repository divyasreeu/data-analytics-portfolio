# Architecture

| Layer | Schema | Built by | Contents |
|---|---|---|---|
| Bronze | `bronze` | `etl/load_raw.py` | `raw_expense_budget`: every published row, all text. `ingestion_log`: source row count and load time per publication |
| Silver | `silver` | dbt | `stg_expense_budget`: typed and cleaned, nothing removed. Two seed tables |
| Gold | `gold` | dbt | 5 dimensions, 2 facts, 4 reporting tables, 2 flat Tableau tables |

![dbt lineage](screenshots/dbt_lineage.png)

## Decisions

**One dbt project, two warehouses.** The same models run on Databricks and on local DuckDB. Date parsing is the only
SQL that differs, and it sits in one macro. This gives a free local fallback and lets CI run without credentials.

**The original pipeline stays.** `sql/` and `etl/pipeline.py` still work on their own. Their output in `data/marts/` is
the baseline: `etl/publish.py` exports nothing unless all nine dbt tables match it row for row.

**New data is tested before it reaches Databricks.** The [weekly refresh](scheduled_refresh.md) runs the whole dbt project
on DuckDB first. Bad source data is stopped there, at no cost to the Databricks quota.

**Loads are per publication.** Each publication is a full snapshot, so it is replaced as a unit in one Delta commit
(`INSERT ... REPLACE WHERE`). Rerunning a load cannot duplicate rows.

**Facts stack, then sum.** Adopted and modified amounts come from different publications. Joining them would repeat
dollars wherever one side has more lines, so they are combined with `UNION ALL` and aggregated.

**Metrics are defined once.** Variance, growth, share and contribution live in `macros/metrics.sql`. The agency and
category reports use the same macro, so they cannot drift apart. This is a reusable reporting layer, not a formal
semantic layer such as MetricFlow.

**Growth uses a complete grid.** Every agency gets a row for every year before looking back a year. Otherwise an agency
missing in one year would be compared with the wrong year, and closed agencies would drop out of the total change.

## Why dbt instead of the original SQL scripts?

- **Order:** `ref()` works out what runs first. The scripts relied on file names `01_` to `05_`.
- **Testing:** tests sit beside the models, and a failed test stops the models that depend on it.
- **Documentation:** column descriptions and lineage are generated from the code.
- **Portability:** the same models run on two engines.
