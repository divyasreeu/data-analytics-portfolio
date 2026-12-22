# Data quality

`dbt build` runs 70 tests. A failure in any of them fails the run, except one that only warns. Run just the original nine with
`dbt test --select tag:baseline_check path:tests/baseline`.

## The nine original checks

| # | Check | dbt test |
|---|---|---|
| 1 | Loaded rows equal the API's row count | `check_1_raw_row_count_matches_source` (now per publication) |
| 2 | One fiscal year per publication | `check_2_one_fiscal_year_per_publication` |
| 3 | One publication per year and stage | `check_3_one_publication_per_year_and_stage` |
| 4 | No missing keys in staging | `not_null` on four `stg_expense_budget` columns |
| 5 | Facts join to agency and unit of appropriation | `check_5a_...`, `check_5b_...` |
| 6 | Facts join to fiscal year | `check_6_fact_joins_to_fiscal_year` |
| 7 | Fact totals equal staging | `check_7_fact_reconciles_to_staging` |
| 8 | June adopted equals next year's restatement (0.5%) | `check_8_adopted_matches_next_year_restatement` |
| 9 | No duplicate fact grain | `check_9_no_duplicate_fact_grain` |

## Added checks

- City-wide totals match the City's announced budgets
- Modified and budget-cycle totals equal staging
- Intra-city payments are excluded, recomputed from the raw code rather than the derived flag
- Agency and category breakdowns add up to the city total, with shares and contributions summing to 100%
- Primary keys, foreign keys and accepted values on every dimension and fact
- Warning only: identical source lines. They are kept because the City publishes no line id to prove they are errors

## What the migration found

**A $1.4 billion line with no category.** In FY2027, Education's *Due Process Cases* unit (040-476, $1,405,741,419) has
no object class. An inner join to `dim_object_class` would drop it without an error. It is now labelled `UNSPECIFIED`.
It also makes FY2027 growth by category look lower than it is in whichever category the money really belongs to.

**FY2027 needs a reconciling item.** The line items add up to $126.24B, but the City adopted $125.84B. The difference is
a $400M *Prior Year Payable Adjustment* that is booked city-wide and is not in this dataset
([NYC Comptroller](https://comptroller.nyc.gov/reports/comments-on-new-york-citys-fiscal-year-2027-adopted-budget/), Table 13).
It is recorded in the seed `official_adopted_budget`, so the test covers FY2025, FY2026 and FY2027.
