# Databricks setup

About 30 minutes, most of it waiting for the download and upload.

1. **Create a workspace.** Sign up for [Databricks Free Edition](https://www.databricks.com/learn/free-edition), not the
   free trial. It includes one small SQL warehouse with a daily usage limit. If you pass the limit, the warehouse
   stops until the limit resets; your data is kept.
2. **Copy the connection details.** In the sidebar, open **SQL Warehouses**, pick the warehouse, then
   **Connection details**. You need *Server hostname* and *HTTP path*.
3. **Check the catalog name** in **Catalog**. This project assumes `workspace`.
4. **Fill in `.env`:** run `cp .env.example .env` and paste in the values. `.env` is ignored by git.
5. **Install and test the connection:**

   ```bash
   make setup
   make debug TARGET=databricks
   ```

   A browser window opens to sign in. If browser sign-in does not work in your workspace, create a personal access
   token in Databricks (**Settings > Developer**), put it in `.env` as `DATABRICKS_TOKEN`, and use
   `TARGET=databricks_token` everywhere instead.
6. **Run the pipeline:**

   ```bash
   make all TARGET=databricks
   ```

The download from NYC Open Data runs on your computer, because Free Edition limits outbound internet access.

## Check it worked

Run this in the Databricks SQL editor. FY2025 should be 112.4 and FY2026 should be 115.9.

```sql
SELECT fiscal_year, round(adopted_amount / 1e9, 1) AS adopted_billions,
       round(100 * adopted_yoy_growth_pct, 1) AS yoy_pct
FROM gold.rpt_city_budget_annual ORDER BY fiscal_year;
```

## If something fails

| Message | Likely cause |
|---|---|
| `DATABRICKS_HOST is not set` | `.env` is missing or empty |
| Catalog not found | `DATABRICKS_CATALOG` does not match the name in Catalog Explorer |
| `The source columns changed` | The City changed the dataset. Review it before reloading |
| A `check_` or finance test fails | Do not publish. Run the compiled SQL in `dbt_project/target/compiled/` to see the failing rows |
| `differ from the baseline` | The City published new data after `data/marts/` was built. Run `python -m etl.pipeline`, then retry |
