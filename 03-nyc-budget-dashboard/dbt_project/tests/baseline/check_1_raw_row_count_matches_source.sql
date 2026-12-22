-- Rows in bronze must equal the row count the NYC Open Data API reported, per publication.
with loaded as (
    select publication_date, count(*) as n from {{ source('bronze', 'raw_expense_budget') }} group by publication_date
)
select coalesce(l.publication_date, r.publication_date) as publication_date, l.source_row_count, r.n as loaded_rows
from {{ source('bronze', 'ingestion_log') }} l
full outer join loaded r on r.publication_date = l.publication_date
where l.source_row_count is distinct from r.n
