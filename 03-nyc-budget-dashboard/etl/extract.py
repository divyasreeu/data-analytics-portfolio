"""Extract: pull the NYC Expense Budget dataset from NYC Open Data (Socrata SODA API).

The dataset (id mwzb-yiwb) is republished three times a year (Preliminary, Executive,
Adopted). Each publication is a full snapshot for one fiscal year, so we extract
incrementally: one raw CSV per publication_date, and skip any publication we already
have with a matching row count.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import os
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)

DATASET_ID = "mwzb-yiwb"
BASE_URL = f"https://data.cityofnewyork.us/resource/{DATASET_ID}"
PAGE_SIZE = 50_000
MAX_RETRIES = 5


def _session() -> requests.Session:
    s = requests.Session()
    # Optional: a free Socrata app token raises the rate limit.
    token = os.getenv("NYC_OPEN_DATA_APP_TOKEN")
    if token:
        s.headers["X-App-Token"] = token
    s.headers["User-Agent"] = "nyc-budget-etl/1.0"
    return s


def _get(session: requests.Session, url: str, params: dict) -> requests.Response:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = session.get(url, params=params, timeout=120)
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            if attempt == MAX_RETRIES:
                raise
            wait = 2 ** attempt
            log.warning("Request failed (%s), retry %d/%d in %ds", e, attempt, MAX_RETRIES, wait)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def list_publications(session: requests.Session) -> dict[str, int]:
    """Return {publication_date: row_count} for every publication in the dataset."""
    r = _get(session, f"{BASE_URL}.json", {
        "$select": "publication_date, count(*) AS n",
        "$group": "publication_date",
        "$order": "publication_date",
        "$limit": 10_000,
    })
    return {row["publication_date"]: int(row["n"]) for row in r.json()}


def source_state(session: requests.Session) -> dict[str, dict]:
    """Return a fingerprint per publication: update time, row count and dollar totals.

    Row counts alone would miss a correction made in place.
    """
    r = _get(session, f"{BASE_URL}.json", {
        "$select": "publication_date, max(:updated_at) AS updated_at, count(*) AS n, "
                   "sum(adopted_budget_amount) AS adopted, sum(current_modified_budget_amount) AS modified, "
                   "sum(financial_plan_amount) AS plan",
        "$group": "publication_date",
        "$order": "publication_date",
        "$limit": 10_000,
    })
    return {row["publication_date"]: {"updated_at": row["updated_at"], "rows": int(row["n"]),
                                      **{k: row.get(k) for k in ("adopted", "modified", "plan")}}
            for row in r.json()}


def _count_rows(path: Path) -> int:
    # Count CSV records, not lines: some text fields contain embedded line breaks.
    with path.open(newline="", encoding="utf-8") as f:
        return sum(1 for _ in csv.reader(f)) - 1  # minus header


def fetch_publication(session: requests.Session, pub_date: str, out_path: Path) -> int:
    """Page through one publication and write it to CSV. Returns rows written."""
    tmp = out_path.with_suffix(".part")
    written, offset, header = 0, 0, None
    with tmp.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        while True:
            r = _get(session, f"{BASE_URL}.csv", {
                "$where": f"publication_date = '{pub_date}'",
                "$order": ":id",  # stable ordering so paging never skips/duplicates rows
                "$limit": PAGE_SIZE,
                "$offset": offset,
            })
            rows = list(csv.reader(io.StringIO(r.content.decode("utf-8"))))
            page_header, page = rows[0], rows[1:]
            if header is None:
                header = page_header
                writer.writerow(header)
            elif page_header != header:
                raise ValueError(f"Column header changed between pages for {pub_date}")
            writer.writerows(page)
            written += len(page)
            if len(page) < PAGE_SIZE:
                break
            offset += PAGE_SIZE
    tmp.replace(out_path)  # atomic: a crashed run never leaves a half-written file
    return written


def extract(raw_dir: Path, full_refresh: bool = False) -> dict:
    """Download any new or changed publications. Returns a manifest of what is on disk."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    session = _session()
    pubs = list_publications(session)
    log.info("API lists %d publications, %d rows total", len(pubs), sum(pubs.values()))

    manifest = {}
    for pub_date, expected in pubs.items():
        path = raw_dir / f"expense_budget_{pub_date}.csv"
        if not full_refresh and path.exists() and _count_rows(path) == expected:
            log.info("  %s: up to date (%d rows), skipping", pub_date, expected)
        else:
            log.info("  %s: downloading %d rows", pub_date, expected)
            got = fetch_publication(session, pub_date, path)
            if got != expected:
                raise ValueError(f"{pub_date}: expected {expected} rows, got {got}")
        manifest[pub_date] = expected

    (raw_dir / "_manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest
