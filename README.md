# Data Analytics Portfolio
### Divyasree Uppalapati

Analyst working in SQL and Python, with a background in security and cloud data. Each project below goes from raw data to cleaned analysis, charts, and recommendations, and every number here comes straight from the notebook outputs.

---

## Projects

### 1. Luxury Beauty Cosmetics Pop-Up Events Analysis
**Tools:** Python, SQL (SQLite), pandas, matplotlib, Jupyter Notebook  
**Dataset:** 2,133 luxury beauty pop-up events across 5 global regions  

**Key Findings:**
- Europe leads on both total revenue ($89.0M) and revenue per event ($208K), about 10% more per event than Latin America, the next-best region
- Latin America's total is close ($86.5M), but mostly because it ran more events (459 vs. 428)
- Venue type and event format barely change results: sell-through varies by only about 2 percentage points across venues, so region is the lever that matters

![Pop-up analysis charts](./01-retail-sales-analysis/popup_analysis.png)

📁 [View Project](./01-retail-sales-analysis)

---

### 2. Netflix Customer Churn Analysis
**Tools:** Python, SQL (SQLite), pandas, seaborn, scikit-learn, SciPy, statsmodels, Jupyter Notebook  
**Dataset:** 5,000 customer records with subscription and engagement data (public practice dataset)  

**Key Findings:**
- Low engagement has the strongest link to churn: churned customers average only 5.92 watch hours vs. 17.45 for retained customers (Welch's t = -38.50, p < 0.001, 95% CI for the difference: -12.12 to -10.94 hours, Hedges' g = -1.09)
- Basic plan subscribers churn at 61.83%, 16 to 18 percentage points higher than Standard and Premium (χ² = 133.28, df = 2, p < 0.001, Cramér's V = 0.163)
- A logistic regression model averages 88.0% accuracy (SD 0.7 points) in five-fold stratified cross-validation against a 50.3% baseline, and catches 88.2% of customers who actually churned (recall, SD 2.0 points)

![Netflix churn charts](./02-netflix-churn-analysis/netflix_churn_analysis.png)

📁 [View Project](./02-netflix-churn-analysis)

---

### 3. NYC Expense Budget ETL & Dashboard
**Tools:** Python, SQL, dbt, Databricks, DuckDB, GitHub Actions, NYC Open Data API, Tableau (Hyper API)  
**Dataset:** 1.1M line items from 32 NYC Expense Budget publications, FY2016 to FY2027 (NYC Open Data)  

A data pipeline that checks NYC Open Data every week and, when the City's budget changes, tests the new data, builds a star schema in Databricks with dbt, and regenerates the Tableau workbook. If any of its 70 automated tests or 9 table comparisons fails, the dashboard files stay as they were. City-wide totals match OMB's published adopted budgets (FY2025 $112.4B, FY2026 $115.9B).

The dashboard opens on an executive summary built around the questions leadership would ask: how fast the budget is growing, what is driving it, and how much it changes after adoption.

📊 **[Open the live dashboard on Tableau Public](https://public.tableau.com/app/profile/divyasree.uppalapati/viz/NYCExpenseBudgetExecutiveSummary/ExecutiveSummary)**

**Key Findings:**
- FY27 is the largest increase since FY22: up $10.3B (8.9%), with Education, Social Services and Debt Service making up 87% of it
- The adopted budget grew from $82.1B in FY17 to $126.2B in FY27, about 4.4% a year; the only decline was the pandemic budget in FY21 (-4.9%)
- Mid-year increases grew after COVID: the modified budget ended 17% above the adopted budget in FY21, compared with about 5% before the pandemic
- Homeless Services more than tripled, from $1.3B to $4.2B, and Health + Hospitals grew 17.7% a year, the fastest of any large agency

[![NYC budget executive summary dashboard](./03-nyc-budget-dashboard/images/tableau_executive_summary.png)](https://public.tableau.com/app/profile/divyasree.uppalapati/viz/NYCExpenseBudgetExecutiveSummary/ExecutiveSummary)

📁 [View Project](./03-nyc-budget-dashboard)

---

## Skills
Python · SQL · pandas · matplotlib · seaborn · scikit-learn · SQLite · DuckDB · Databricks · dbt · GitHub Actions · ETL · REST APIs · Tableau · Jupyter Notebook
