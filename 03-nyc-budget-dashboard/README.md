# NYC Expense Budget Dashboard

An end-to-end analytics project on New York City's expense budget: a Python + SQL ETL
pipeline that pulls 1.1 million budget lines from NYC Open Data into a DuckDB star schema,
and a Power BI report (in progress) on spending by agency from FY2016 to FY2027.

**Source:** [NYC Open Data, Expense Budget](https://data.cityofnewyork.us/City-Government/Expense-Budget/mwzb-yiwb)
(dataset `mwzb-yiwb`, published by the Office of Management and Budget).

```mermaid
flowchart LR
    A[NYC Open Data<br/>Socrata API] -->|extract.py<br/>incremental, paged,<br/>retry + backoff| B[(data/raw/<br/>1 CSV per publication)]
    B -->|load| C[(DuckDB<br/>raw_expense_budget)]
    C -->|01_staging.sql| D[stg_expense_budget]
    D -->|02_dimensions.sql<br/>03_facts.sql| E[Star schema<br/>5 dims + 2 facts]
    E -->|04_data_quality.sql<br/>9 checks| F{pass?}
    F -->|yes| G[(data/marts/<br/>Parquet + CSV)]
    G --> H[Power BI report]
```

## Results

![City-wide budget trend and growth by agency](images/nyc_budget_overview.png)

All dollar figures are net of intra-city transfers. They match the City's published
adopted budget totals (FY2025 $112.4B, FY2026 $115.9B).

- **The adopted budget grew from $82.1B (FY17) to $126.2B (FY27)**, about 4.4% a year.
  The only decline was FY21, when the pandemic budget fell 4.9% to $88.2B.
- **Mid-year changes got bigger after COVID.** Before the pandemic, the modified budget ended
  about 5% above the adopted budget. In FY21 it ended 17% above, and FY22 13% above, as federal stimulus
  arrived. It has stayed between 8% and 10% since.
- **Fastest-growing large agencies (FY17→FY27, compound annual growth):** Health + Hospitals
  (+17.7%/yr, $0.34B → $1.74B), Homeless Services (+12.6%/yr, $1.3B → $4.2B), and Youth &
  Community Development (+9.5%/yr).
- **Education is the largest service area** at $39.3B, 31% of the FY27 budget.
  Social Services grew almost as fast as Education (+5.3%/yr vs +5.4%/yr).
- **Personal-services share fell from 55% to 48%** of the budget, while budgeted headcount
  stayed flat at around 300k positions.

Reproduce these with `python -m etl.analyze` ([`sql/analysis.sql`](sql/analysis.sql)).
Regenerate the chart with `python -m etl.charts`.

## Running it

Requires Python 3.10+.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m etl.pipeline
```

The first run downloads about 235 MB and takes around 3 minutes. Later runs download only
new publications, so they finish in seconds. Flags: `--full-refresh` re-downloads
everything; `--skip-extract` rebuilds from files already on disk. Set
`NYC_OPEN_DATA_APP_TOKEN` (free from NYC Open Data) for a higher API rate limit.

The Power BI build steps are in [`powerbi/POWERBI_GUIDE.md`](powerbi/POWERBI_GUIDE.md).
The DAX measures are in [`powerbi/measures.dax`](powerbi/measures.dax).

## How the data works (and the decisions this pipeline makes)

OMB republishes the dataset three times a year. Each **publication** is a full
snapshot of one fiscal year's budget at one stage of the budget cycle:

| Month | Stage | What it is |
|---|---|---|
| Jan/Feb | Preliminary | Mayor's first proposal |
| Apr/May | Executive | Mayor's revised proposal |
| June | Adopted | Budget passed by the City Council |

Within the publication for fiscal year *N*, the three dollar columns refer to
**different years**. This is the main thing to get right:

| Column | Refers to |
|---|---|
| `financial_plan_amount` | FY *N* at that stage |
| `adopted_budget_amount` | FY *N−1* as adopted |
| `current_modified_budget_amount` | FY *N−1* as modified to date |

So the pipeline builds:
- **Adopted FY N** = `financial_plan_amount` from FY N's June publication.
- **Modified FY N** = `current_modified_budget_amount` from FY N+1's latest publication.
- A data quality check confirms that FY N's June figure equals the "adopted" column
  restated a year later.

Other cleaning:
- **Inconsistent codes.** Older publications drop leading zeros (agency `56` vs `056`).
  Codes are normalized with `lpad`, and raw data is loaded as text so nothing is lost.
- **Agency renames.** Example: agency 866, Consumer Affairs → Consumer & Worker Protection.
  The agency is keyed on its number, and the name comes from the latest publication.
- **Double counting.** Intra-city purchases are flagged so measures can exclude them.
- **Service areas.** Agencies are grouped into service areas using a seed file,
  [`seeds/agency_service_area.csv`](seeds/agency_service_area.csv). The grouping is this
  project's, not an official City classification.

## Data model

```mermaid
erDiagram
    dim_agency ||--o{ fact_budget_annual : agency_number
    dim_fiscal_year ||--o{ fact_budget_annual : fiscal_year
    dim_unit_of_appropriation ||--o{ fact_budget_annual : ua_key
    dim_object_class ||--o{ fact_budget_annual : object_class_number
    dim_agency ||--o{ fact_budget_cycle : agency_number
    dim_fiscal_year ||--o{ fact_budget_cycle : fiscal_year
    dim_unit_of_appropriation ||--o{ fact_budget_cycle : ua_key
    dim_publication ||--o{ fact_budget_cycle : publication_date
```

- **`fact_budget_annual`** (30k rows). Grain: fiscal year × agency × unit of appropriation ×
  object class × PS/OTPS × intra-city flag. Holds adopted and modified dollars and positions.
- **`fact_budget_cycle`** (31k rows). Grain: publication × agency × unit of appropriation ×
  PS/OTPS × intra-city flag. Holds plan dollars, positions and contracts at each budget stage.

## Data quality checks

These run on every build ([`sql/04_data_quality.sql`](sql/04_data_quality.sql)). The pipeline
stops if any check fails:

1. Loaded row count equals the API's reported row count.
2. Each publication covers exactly one fiscal year.
3. There is at most one publication per fiscal year per stage.
4. No staging row is missing a key.
5. Every fact row joins to an agency and a unit of appropriation.
6. Every fact row joins to a fiscal year.
7. Fact totals reconcile to staging, so no rows are lost or double counted.
8. Each June adopted figure matches the adopted figure restated a year later (within 0.5%).
9. There are no duplicate rows at the fact grain.

## Project layout

```
etl/extract.py         Socrata API client: incremental by publication, paging, retries, atomic writes
etl/pipeline.py        Orchestrates extract → load → transform → checks → export
etl/analyze.py         Runs sql/analysis.sql
etl/charts.py          Renders images/nyc_budget_overview.png from the marts
sql/01_staging.sql     Type casting, code normalization
sql/02_dimensions.sql  Agency, fiscal year, publication, unit of appropriation, object class
sql/03_facts.sql       Annual and budget-cycle facts
sql/04_data_quality.sql
sql/05_tableau.sql     Flat, denormalized tables for BI tools that work best without joins
sql/analysis.sql       Questions answered for the Results section
seeds/                 Agency → service-area mapping
powerbi/               Build guide, DAX measures, theme
data/marts/            Power BI-ready Parquet + CSV (committed)
images/                README chart
```

## Limitations and next steps

- This is **budget** data, not actual spending. A natural extension is to join
  [Checkbook NYC](https://www.checkbooknyc.com/) actual expenditures and compare
  budget with actuals by agency.
- Fringe benefits are budgeted centrally (Miscellaneous, agency 098), not in each agency's budget.
  So agency personal-services costs understate full employee cost.
- Schedule the pipeline (cron or GitHub Actions) for January, April and June, when OMB publishes.
