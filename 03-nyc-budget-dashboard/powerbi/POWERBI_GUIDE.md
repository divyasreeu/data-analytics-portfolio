# Building the Power BI report

About 2–3 hours of work, start to finish. Everything the report needs is in `data/marts/`.

> **On a Mac?** Power BI Desktop runs only on Windows. Options: a Windows PC (school
> lab, library, work laptop), a Windows VM (Parallels, or UTM which is free), or a
> Windows 365 cloud PC. The Power BI web service can view and lightly edit reports but
> can't build this model from local files.

## 1. Load the data (Power Query)

Use the **Parquet** files, not the CSVs. Parquet keeps column types, so agency codes
like `040` stay text. (A CSV import turns `040` into the number 40, and `99C` breaks
the column.)

1. **Home → Transform data → Manage Parameters → New parameter**
   - Name `MartFolder`, Type *Text*, value = full path to `data\marts\` *with* the trailing backslash.
2. For each of the 7 tables, **New Source → Blank Query → Advanced Editor**, paste and
   rename the query to the table name:

   ```m
   let
       Source = Parquet.Document(File.Contents(MartFolder & "fact_budget_annual.parquet"))
   in
       Source
   ```

   Tables: `dim_agency`, `dim_fiscal_year`, `dim_publication`,
   `dim_unit_of_appropriation`, `dim_object_class`, `fact_budget_annual`, `fact_budget_cycle`.
3. **Close & Apply.**
4. **File → Options → Current file → Data load → turn off Auto date/time.** The model has its own fiscal-year table.

Moving the files later? Change the one `MartFolder` parameter and refresh.

## 2. Model view: relationships

All one-to-many, single direction, from the dimension (1) to the fact (*):

| From (1) | To (*) |
|---|---|
| `dim_agency[agency_number]` | `fact_budget_annual[agency_number]` |
| `dim_agency[agency_number]` | `fact_budget_cycle[agency_number]` |
| `dim_fiscal_year[fiscal_year]` | `fact_budget_annual[fiscal_year]` |
| `dim_fiscal_year[fiscal_year]` | `fact_budget_cycle[fiscal_year]` |
| `dim_unit_of_appropriation[ua_key]` | `fact_budget_annual[ua_key]` |
| `dim_unit_of_appropriation[ua_key]` | `fact_budget_cycle[ua_key]` |
| `dim_object_class[object_class_number]` | `fact_budget_annual[object_class_number]` |
| `dim_publication[publication_date]` | `fact_budget_cycle[publication_date]` |

Don't relate `dim_publication` to `dim_fiscal_year`; that makes an ambiguous path.
Power BI may auto-detect some of these. Delete any it guesses wrong.

Tidy-up (this is what reviewers notice):
- Hide every key column on the fact tables and the `ua_key` / `agency_number` columns users don't need.
- `dim_publication[budget_stage]` → **Column tools → Sort by column → `budget_stage_order`**.
- `dim_fiscal_year[fy_label]` → Sort by `fiscal_year`.
- `dim_agency[service_area]` → Data category stays text. `dim_agency[agency_short_name]` is the label to use in visuals.

## 3. Measures

**Home → Enter data** → name the table `_Measures` → Load. Then add every measure from
[`measures.dax`](measures.dax) with **New measure**, and delete the dummy column (the
table moves to the top of the Fields pane).

Formats:
- Dollar measures: Currency, 0 decimals. In visuals set **Display units → Billions** (city-wide) or **Millions** (agency pages).
- `%` measures: Percentage, 1 decimal.
- Positions: Whole number, thousands separator.

Spot-check after adding them: a card with `[Adopted Budget]` filtered to FY 2026 should
read **$115.91B**, and FY 2025 should read **$112.43B**. These match the City's published
adopted budgets. If yours don't, check the relationships.

## 4. Theme

**View → Themes → Browse for themes →** [`budget_theme.json`](budget_theme.json).
Its 8 series colors are in a fixed order that stays readable for colorblind viewers.
Keep any one chart to 8 series or fewer. Fold extras into "Other" or use small multiples.

## 5. Report pages

Canvas 1280×720. Put slicers in one row across the top of each page: **Fiscal year**
(between-slider on `dim_fiscal_year[fiscal_year]`) and **Service area** (dropdown).
Sync the slicers across pages (View → Sync slicers).

### Page 1: Overview
- **4 KPI cards**: `Adopted Budget`, `Adopted YoY %`, `Adopted CAGR`, `Adopted Positions`.
  Use the new Card visual with the reference label = `Latest Adopted FY`.
- **Line chart**: X `fy_label`, Y `Adopted Budget` and `Modified Budget`. Two series
  on one axis is fine here because both are dollars. Title: "Adopted vs. modified budget, city-wide".
  The FY21 dip and the jump in the modified line show the pandemic and federal stimulus.
- **Bar chart (horizontal)**: Y `agency_short_name`, X `Adopted Budget`, Top N filter = 10
  by `Adopted Budget`. Add `Share of City Budget %` to the tooltip.
- **Text box**: one sentence of takeaway. Example: *"The adopted budget grew from $82B (FY17) to
  $126B (FY27), 4.4% a year. Health + Hospitals and Homeless Services grew fastest."*

### Page 2: Spending by agency over time (the core page)
- **Line chart with small multiples**: X `fy_label`, Y `Adopted Budget`, Small multiples
  `service_area` (3×4 grid, *independent* Y axis off so sizes compare honestly).
- **Matrix heatmap**: Rows `service_area` → `agency_short_name` (drillable), Columns `fy_label`,
  Values `Adopted Budget`. Conditional formatting → Background color → Gradient, light to dark
  blue (`#cce3fd` → `#0e3d7e`). Add `Adopted CAGR` as a final column via a second matrix
  or a table beside it.
- **Ribbon chart** (optional, looks good in demos): X `fy_label`, Y `Adopted Budget`, Legend
  `service_area`, filtered to the top 8 service areas. Shows rank changes year to year.

### Page 3: Agency deep dive
- **Slicer**: `agency_short_name`, single select, search on.
- **Dynamic title**: a card or text box bound to the `Page Title` measure.
- **Line chart**: `Adopted Budget` vs `Modified Budget` by `fy_label` for the selected agency.
- **Decomposition tree**: Analyze `Adopted Budget`, Explain by `dim_unit_of_appropriation[ua_name]`,
  then `dim_object_class[object_class_name]`. Lets a viewer click from $38B DOE down to a line item.
- **100% stacked column**: X `fy_label`, Y `Personal Services Budget` and `OTPS Budget`.
- **Line**: `Adopted Positions` by year. Add `PS Cost per Budgeted Position` to its tooltip.

### Page 4: Budget cycle
Explains how the budget changes between the Mayor's Preliminary budget (Jan), the
Executive budget (Apr), and the Council-adopted budget (June).
- **Clustered column**: X `fy_label`, Y `Preliminary Plan`, `Executive Plan`, `Adopted Plan`.
- **Table**: `agency_short_name`, `Preliminary Plan`, `Adopted Plan`, `Preliminary to Adopted $`,
  `Preliminary to Adopted %`, sorted by the $ change. Conditional formatting on the $ column
  → Data bars (positive blue, negative red). This shows what Council negotiations added each year.

### Page 5: About the data
A text page: source (NYC Open Data *Expense Budget*, dataset `mwzb-yiwb`), refresh date,
and the definitions below. Hiring managers read this page more than you'd think.

## Definitions to put on the About page

- **Adopted budget**: the budget the City Council adopted in June for that fiscal year.
- **Modified budget**: the adopted budget plus mid-year changes (new grants, federal aid, re-estimates),
  as of the latest publication. It is the closest figure to year-end spending in this dataset.
  It is still a budget, not actual expenditure.
- **Net of intra-city**: excludes amounts one city agency pays another, so they aren't counted twice.
- **NYC fiscal year**: FY2027 = July 1, 2026 – June 30, 2027.
- **Service area**: a grouping of agencies made for this project. Not an official City classification.

## 6. Share it

- **File → Export → PDF** and take PNG screenshots of each page for the GitHub README.
- **Publish** to the Power BI service if you have a work/school account. *Publish to web*
  gives a public link, but many school tenants disable it.
- Save the `.pbix` in `powerbi/` and commit it. It's small because the data is pre-aggregated.
