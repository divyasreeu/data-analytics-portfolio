-- STAGING: type-cast and clean the raw API extract (raw_expense_budget is all VARCHAR
-- so codes like agency '056' keep their leading zeros).
CREATE OR REPLACE TABLE stg_expense_budget AS
SELECT
    strptime(trim(publication_date), '%Y%m%d')::DATE              AS publication_date,
    CAST(fiscal_year AS INTEGER)                                    AS fiscal_year,
    lpad(trim(agency_number), 3, '0')                               AS agency_number,
    upper(trim(agency_name))                                        AS agency_name,
    lpad(trim(unit_appropriation_number), 3, '0')                   AS ua_number,
    trim(unit_appropriation_name)                                   AS ua_name,
    trim(budget_code_number)                                        AS budget_code_number,
    trim(budget_code_name)                                          AS budget_code_name,
    lpad(trim(object_class_number), 2, '0')                         AS object_class_number,
    trim(object_class_name)                                         AS object_class_name,
    trim(object_code)                                               AS object_code,
    trim(object_code_name)                                          AS object_code_name,
    nullif(trim(intra_city_purchase_code), '')                      AS intra_city_purchase_code,
    nullif(trim(intra_city_purchase_code), '') IS NOT NULL          AS is_intra_city,
    trim(responsibility_center_code)                                AS responsibility_center_code,
    trim(responsibility_center_name)                                AS responsibility_center_name,
    upper(trim(personal_service_other_than_personal_service_indicator)) AS ps_otps_code,
    coalesce(upper(trim(financial_plan_savings_flag)) = 'Y', FALSE) AS is_savings_line,
    -- Dollar and headcount measures; blanks become 0
    coalesce(TRY_CAST(adopted_budget_amount                       AS DECIMAL(18,2)), 0) AS adopted_budget_amount,
    coalesce(TRY_CAST(current_modified_budget_amount              AS DECIMAL(18,2)), 0) AS current_modified_budget_amount,
    coalesce(TRY_CAST(financial_plan_amount                       AS DECIMAL(18,2)), 0) AS financial_plan_amount,
    coalesce(TRY_CAST(adopted_budget_position                     AS DECIMAL(18,2)), 0) AS adopted_budget_position,
    coalesce(TRY_CAST(current_modified_budget_position            AS DECIMAL(18,2)), 0) AS current_modified_budget_position,
    coalesce(TRY_CAST(financial_plan_position                     AS DECIMAL(18,2)), 0) AS financial_plan_position,
    coalesce(TRY_CAST(financial_plan_number_of_contracts          AS INTEGER), 0)       AS financial_plan_number_of_contracts
FROM raw_expense_budget;
