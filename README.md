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
- Low engagement has the strongest link to churn: churned customers average only 5.92 watch hours vs. 17.45 for retained customers (Welch's t-test, p < 0.001, Cohen's d = -1.09)
- Basic plan subscribers churn at 61.83%, 16 to 18 percentage points higher than Standard and Premium (chi-square, p < 0.001, Cramér's V = 0.16)
- A logistic regression model averages 88.0% accuracy in five-fold stratified cross-validation against a 50.3% baseline, catching 88% of customers who actually churned

![Netflix churn charts](./02-netflix-churn-analysis/netflix_churn_analysis.png)

📁 [View Project](./02-netflix-churn-analysis)

---

### 3. NYC Expense Budget ETL & Dashboard
**Tools:** Python, SQL (DuckDB), NYC Open Data API, Tableau (Hyper API), matplotlib  
**Dataset:** 1.1M line items from 32 NYC Expense Budget publications, FY2016 to FY2027 (NYC Open Data)  

An ETL pipeline that pulls the City's expense budget from the NYC Open Data API, loads it into a star schema in DuckDB, and runs 9 data quality checks on every build. City-wide totals match OMB's published adopted budgets (FY2025 $112.4B, FY2026 $115.9B). The output tables feed a two-page Tableau dashboard on spending by agency over time. The workbook is generated from code with the Tableau Hyper API, so it rebuilds whenever the data refreshes.

**Key Findings:**
- The adopted budget grew from $82.1B in FY17 to $126.2B in FY27, about 4.4% a year; the only decline was the pandemic budget in FY21 (-4.9%)
- Mid-year increases grew after COVID: the modified budget ended 17% above the adopted budget in FY21, compared with about 5% before the pandemic
- Homeless Services more than tripled, from $1.3B to $4.2B, and Health + Hospitals grew 17.7% a year, the fastest of any large agency

![NYC budget Tableau dashboard](./03-nyc-budget-dashboard/images/tableau_overview.png)

📁 [View Project](./03-nyc-budget-dashboard)

---

## Skills
Python · SQL · pandas · matplotlib · seaborn · scikit-learn · SQLite · DuckDB · ETL · REST APIs · Tableau · Jupyter Notebook
