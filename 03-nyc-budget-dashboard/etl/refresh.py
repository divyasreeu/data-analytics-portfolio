"""Refresh the budget data if NYC Open Data has changed. Run weekly by GitHub Actions.

    python -m etl.refresh --target databricks_token
    python -m etl.refresh --force            # rebuild even if the source has not changed
    python -m etl.refresh --validate-only    # download and test, but publish nothing

Stages, each of which must succeed before the next one starts:

    check      ask the API what it holds now and compare with pipeline/source_state.json
    keepalive  only when nothing changed: run one small Databricks query, then stop
    download   fetch the source files
    baseline   rebuild data/marts with the original pipeline and its nine checks
    validate   build and test the dbt project on DuckDB, then compare it with the baseline
    load       load the changed publications into Databricks
    build      build and test the dbt project on Databricks
    publish    compare Databricks with the baseline, then write the Tableau files

Databricks only ever receives data that has already passed every test. Each run adds a row to
pipeline/run_log.csv, whatever its outcome. A failed run leaves source_state.json alone, so the
next run tries the same change again.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from etl.extract import _session, source_state
from etl.warehouse import ROOT, TARGETS, _env, connect

STATE = ROOT / "pipeline" / "source_state.json"
RUN_LOG = ROOT / "pipeline" / "run_log.csv"
RUN_RESULTS = ROOT / "dbt_project" / "target" / "run_results.json"
PREFLIGHT_DB = ROOT / "data" / "nyc_budget_preflight.duckdb"
RETRY_WAIT = 30  # seconds
LOG_COLUMNS = ["started_at", "finished_at", "trigger", "target", "status", "failed_stage", "source_updated_at",
               "publications", "source_rows", "changed_publications", "tests_passed", "tests_warned", "tests_failed",
               "tables_matched", "databricks_seconds", "run_url"]


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def find_changes(old: dict, new: dict) -> list[str]:
    """Publications that are new, or whose update time, row count or dollar totals moved."""
    return sorted(p for p in new if new[p] != old.get(p))


def run(*cmd: str, cwd=ROOT, env: dict | None = None) -> None:
    subprocess.run([str(c) for c in cmd], cwd=cwd, env={**os.environ, **(env or {})}, check=True)


def dbt_build(target: str, record: dict, env: dict | None = None) -> None:
    RUN_RESULTS.unlink(missing_ok=True)  # never report an earlier run's results
    try:
        run(ROOT / ".venv" / "bin" / "dbt", "build", "--target", target, cwd=ROOT / "dbt_project", env=env)
    finally:
        if RUN_RESULTS.exists():
            tests = [r["status"] for r in json.loads(RUN_RESULTS.read_text())["results"]
                     if r["unique_id"].startswith("test.")]
            record.update(tests_passed=tests.count("pass"), tests_warned=tests.count("warn"),
                          tests_failed=tests.count("fail") + tests.count("error"))


def dbt_build_with_retry(target: str, record: dict) -> None:
    """Build on Databricks, trying once more after an error such as a lock conflict on its side.

    A failed data test is never retried: that is a problem with the data, not with Databricks.
    """
    try:
        dbt_build(target, record)
    except subprocess.CalledProcessError:
        results = json.loads(RUN_RESULTS.read_text())["results"] if RUN_RESULTS.exists() else []
        if any(r["status"] == "fail" for r in results):
            raise
        print(f"\nThe build hit an error, but no data test failed. Trying once more in {RETRY_WAIT}s.", flush=True)
        time.sleep(RETRY_WAIT)
        dbt_build(target, record)


def keep_databricks_alive(target: str, record: dict) -> None:
    """Run one small query. Databricks cancels access tokens that go unused for 90 days, and budget updates
    can be further apart than that. It also shows within a week if the token or the tables are gone."""
    started = time.monotonic()
    try:
        with connect(target) as con, con.cursor() as cur:
            cur.execute("SELECT count(*) FROM gold.fact_budget_annual")
            rows = cur.fetchone()[0]
    finally:
        record["databricks_seconds"] = round(time.monotonic() - started)
    if not rows:
        raise SystemExit("gold.fact_budget_annual is empty in Databricks. Run the refresh with --force to rebuild it.")
    print(f"Databricks answered: gold.fact_budget_annual has {rows} rows")


def refresh(args: argparse.Namespace, record: dict) -> None:
    """Run the stages, filling in record as it goes. Raises if any stage fails."""
    def stage(name: str) -> None:
        record["failed_stage"] = name  # cleared at the end, so it names the stage that stopped the run
        print(f"\n=== {name} ===", flush=True)

    stage("check")
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    new = source_state(_session())
    record.update(publications=len(new), source_rows=sum(p["rows"] for p in new.values()),
                  source_updated_at=max(p["updated_at"] for p in new.values()))
    missing = sorted(set(old) - set(new))
    if missing:
        raise SystemExit(f"The source no longer lists these publications: {missing}. Check why before going on.")
    changed = find_changes(old, new)
    record["changed_publications"] = " ".join(changed) if old else "all (first run)"
    print(f"{len(new)} publications, {record['source_rows']} rows. New or changed: {changed or 'none'}")
    if not changed and not args.force and not args.validate_only:
        if args.target != "duckdb":
            stage("keepalive")
            keep_databricks_alive(args.target, record)
        record.update(status="no_change", failed_stage="")
        return

    remote = args.target != "duckdb" and not args.validate_only
    if remote:  # fail now rather than after a long download
        for name in ("DATABRICKS_HOST", "DATABRICKS_HTTP_PATH"):
            _env(name)
        if args.target == "databricks_token":
            _env("DATABRICKS_TOKEN")

    py = sys.executable
    stage("download")
    # Downloads files that are missing or have the wrong row count, plus every changed publication.
    for pub in changed:
        (ROOT / "data" / "raw" / f"expense_budget_{pub}.csv").unlink(missing_ok=True)
    run(py, "-c", "import logging; logging.basicConfig(level='INFO', format='%(message)s'); "
                  "from etl.extract import extract; from etl.load_raw import RAW_DIR; extract(RAW_DIR)")

    stage("baseline")
    run(py, "-m", "etl.pipeline", "--skip-extract")

    stage("validate")
    PREFLIGHT_DB.unlink(missing_ok=True)
    local = {"NYC_DUCKDB_PATH": str(PREFLIGHT_DB)}
    run(py, "-m", "etl.load_raw", "--target", "duckdb", "--skip-extract", env=local)
    dbt_build("duckdb", record, env=local)
    run(py, "-m", "etl.publish", "--target", "duckdb", "--check-only", env=local)
    record["tables_matched"] = 9
    if args.validate_only:
        record.update(status="validated", failed_stage="")
        return

    if remote:
        record["tables_matched"] = ""
        started = time.monotonic()
        try:
            stage("load")
            run(py, "-m", "etl.load_raw", "--target", args.target, "--skip-extract", "--reload", *changed)
            stage("build")
            dbt_build_with_retry(args.target, record)
            stage("publish")
            run(py, "-m", "etl.publish", "--target", args.target)
        finally:
            record["databricks_seconds"] = round(time.monotonic() - started)
    else:
        stage("publish")
        run(py, "-m", "etl.publish", "--target", "duckdb", env=local)
    record["tables_matched"] = 9

    stage("workbooks")
    run(py, "tableau/build_workbook.py")
    run(py, "tableau/build_workbook.py", "--marts", "tableau/exports", "--out", "tableau/NYC Expense Budget Executive Summary.twbx",
        "--refreshed", datetime.now(ZoneInfo("America/New_York")).date())

    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(new, indent=2) + "\n")
    record.update(status="updated", failed_stage="")


def write_record(record: dict) -> None:
    RUN_LOG.parent.mkdir(exist_ok=True)
    is_new = not RUN_LOG.exists()
    with RUN_LOG.open("a", newline="") as f:
        w = csv.DictWriter(f, LOG_COLUMNS, lineterminator="\n")
        if is_new:
            w.writeheader()
        w.writerow(record)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):  # shown on the run's page in GitHub Actions
        with open(summary, "a") as f:
            f.write(f"## Budget refresh: {record['status']}\n\n| | |\n|---|---|\n")
            f.writelines(f"| {k} | {record[k]} |\n" for k in LOG_COLUMNS if record.get(k) not in (None, ""))
            if record["status"] == "updated":
                f.write("\nThe data files and workbooks are rebuilt. **Tableau Public is not updated yet:** open "
                        "the new workbook and publish it again.\n")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--target", choices=TARGETS, default="duckdb")
    p.add_argument("--force", action="store_true", help="rebuild even if the source has not changed")
    p.add_argument("--validate-only", action="store_true", help="download and test, but publish nothing")
    args = p.parse_args()

    run_url = ""
    if os.getenv("GITHUB_RUN_ID"):
        run_url = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    record = {"started_at": now(), "trigger": os.getenv("GITHUB_EVENT_NAME", "local"), "status": "failed",
              "target": "duckdb" if args.validate_only else args.target, "run_url": run_url}
    try:
        refresh(args, record)
    finally:
        record["finished_at"] = now()
        write_record(record)
        print(f"\n{record['status']}" + (f" at stage: {record['failed_stage']}" if record["failed_stage"] else ""))


if __name__ == "__main__":
    main()
