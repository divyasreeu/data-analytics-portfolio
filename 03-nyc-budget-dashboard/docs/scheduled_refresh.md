# Scheduled refresh

[`nyc-budget-refresh.yml`](../../.github/workflows/nyc-budget-refresh.yml) runs
[`etl/refresh.py`](../etl/refresh.py) every Monday at 14:17 UTC, and whenever you start it by hand.

## What a run does

| Stage | What happens | If it fails |
|---|---|---|
| check | Asks the API for each publication's update time, row count and dollar totals, and compares them with `pipeline/source_state.json`. **No change: only the next stage runs** | Nothing else runs |
| keepalive | Only when nothing changed: counts the rows of one Databricks table, then the run ends. This keeps the access token in use and shows if it, or the tables, have stopped working | The run is marked failed. Tableau files stay as they were |
| download | Downloads the source files to the GitHub runner | Nothing else runs |
| baseline | Rebuilds `data/marts/` with the original pipeline and its nine checks | Nothing is committed |
| validate | Builds and tests the whole dbt project on DuckDB, then compares nine tables with the baseline | Databricks is never contacted |
| load | Loads only the new or changed publications into Databricks | Tableau files stay as they were |
| build | Runs every dbt model and test on Databricks. Retried once after a Databricks error, never after a failed data test | Tableau files stay as they were |
| publish | Compares Databricks with the baseline, then writes the Tableau files | Tableau files stay as they were |
| workbooks | Rebuilds both `.twbx` files. The refreshed files are then committed to `main` | Nothing is committed |

A failed run is tried again the next week, because `source_state.json` only moves forward after a success. If the
Databricks build itself fails, some gold tables there may already hold the new data. The Tableau files do not.

## Run history

Each run adds a row to [`pipeline/run_log.csv`](../pipeline): start and finish time, status, the stage that failed,
source rows, changed publications, test results, tables matched and seconds spent on Databricks. The same details are on
the run's page in GitHub Actions, and the dbt logs are kept there for 30 days.

| Status | Meaning |
|---|---|
| `no_change` | The source is the same as last time, and Databricks answered the weekly query |
| `updated` | New data passed every check and the Tableau files were rebuilt |
| `validated` | A validate-only run passed. Nothing was published |
| `failed` | Stopped at the stage in `failed_stage` |

The Executive Summary page shows the New York date of the last `updated` run as **Data refreshed**. `no_change` and `failed`
runs do not move it.

A run that dies before the refresh starts (a failed install, say) has no row; see the Actions page for those.

## Setup (once)

1. In Databricks, create a personal access token: **Settings > Developer > Personal access tokens**. Note when it expires.
2. In GitHub, open **Settings > Secrets and variables > Actions** and add three repository secrets:
   `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and `DATABRICKS_TOKEN`. If your catalog is not `workspace`, also add a
   repository *variable* called `DATABRICKS_CATALOG`.
3. Open **Actions > NYC budget data refresh > Run workflow**. The first run loads everything, because there is no saved
   state yet.

## Running it by hand

**Actions > NYC budget data refresh > Run workflow**, then pick a mode:

| Mode | Use it to |
|---|---|
| `refresh` | Do what the weekly run does |
| `force` | Rebuild everything even if the source has not changed |
| `validate-only` | Download and test without Databricks and without publishing. Needs no secrets |

On your own computer, `make refresh` does the same with DuckDB, and `make refresh TARGET=databricks` uses Databricks.

## What is automatic, and what is not

| Automatic | By hand |
|---|---|
| Checking the source, loading, testing | Publishing the new workbook to Tableau Public |
| `data/marts/`, `tableau/exports/` and both `.twbx` files in this repository | The screenshots and findings in the README |

Tableau Public only refreshes Google Sheets sources by itself, not files such as these
([Tableau FAQ](https://help.tableau.com/current/pro/desktop/en-us/public_faq.htm)). After an `updated` run, pull the
repository, open the workbook in Tableau and publish it again. The City republishes about three times a year (January,
April and June), so this is rarely needed.

## Free tier limits

| Limit | How the design handles it |
|---|---|
| Free Edition has [one 2X-Small SQL warehouse](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations) | One job at a time, two dbt threads |
| Going over the quota stops compute for the rest of the day, or in extreme cases the month | The full load and build run only when the data changed; other weeks run one small query. Downloading and first tests run on GitHub |
| Outbound internet is restricted | GitHub downloads the data and uploads it to Databricks |
| No account console | Uses a personal access token instead of a service principal |
| Access tokens [unused for 90 days are cancelled](https://docs.databricks.com/aws/en/dev-tools/auth/pat) | The weekly query uses the token. It still ends on its own expiry date: create a new one before then and update the `DATABRICKS_TOKEN` secret |
| Accounts unused for a long time may be deleted | The weekly query should count as use. If not, everything can be rebuilt from the source with `force` |
| GitHub [turns off schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) in public repositories after 60 days without activity, and can delay or skip runs when busy | The weekly log commit should count as activity. A skipped week is picked up by the next run |

Databricks does not publish the quota as a number. Check `databricks_seconds` in the run log to see what a run really uses.
