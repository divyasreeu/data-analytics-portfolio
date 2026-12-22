"""Connections to the two warehouses the dbt project can target.

    duckdb            local file, no account needed
    databricks        Databricks SQL warehouse, browser sign-in (OAuth)
    databricks_token  Databricks SQL warehouse, personal access token

The names match the targets in dbt_project/profiles.yml.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DUCKDB_PATH = ROOT / "data" / "nyc_budget_dbt.duckdb"
TARGETS = ["duckdb", "databricks", "databricks_token"]


def _env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is not set. Copy .env.example to .env and fill it in.")
    return value


def catalog() -> str:
    return os.getenv("DATABRICKS_CATALOG") or "workspace"


@contextmanager
def connect(target: str):
    """Yield a connection with .cursor(). Use it for duckdb or databricks alike."""
    if target == "duckdb":
        import duckdb
        path = Path(os.getenv("NYC_DUCKDB_PATH") or DUCKDB_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        con = duckdb.connect(str(path))
    else:
        from databricks import sql
        auth = ({"access_token": _env("DATABRICKS_TOKEN")} if target == "databricks_token"
                else {"auth_type": "databricks-oauth"})
        con = sql.connect(
            server_hostname=_env("DATABRICKS_HOST").removeprefix("https://").rstrip("/"),
            http_path=_env("DATABRICKS_HTTP_PATH"),
            catalog=catalog(),
            staging_allowed_local_path=str(ROOT / "data"),  # the only folder PUT may upload from
            **auth,
        )
    try:
        yield con
    finally:
        con.close()
