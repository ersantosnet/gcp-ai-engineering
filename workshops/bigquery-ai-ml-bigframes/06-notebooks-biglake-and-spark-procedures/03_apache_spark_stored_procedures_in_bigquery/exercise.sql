-- ============================================================================
-- Exercise 06.3: PySpark Stored Procedure for Churn Risk Cohort Aggregation
-- ============================================================================
-- TASK:
-- Define a Spark Stored Procedure `bq_ai_workshop.sp_spark_churn_cohorts`
-- with `engine = 'SPARK'` and `runtime_version = '2.2'` that reads
-- `bq_ai_workshop.customer_churn_tabular`, computes `spend_per_month_tenure`,
-- and writes the aggregated summary by `plan_tier` to `bq_ai_workshop.spark_churn_cohorts`.

-- [STARTER TODO]:
-- CREATE OR REPLACE PROCEDURE `bq_ai_workshop.sp_spark_churn_cohorts`()
-- WITH CONNECTION `us.vertex-ai-conn`
-- OPTIONS(engine = 'SPARK', runtime_version = '2.2')
-- LANGUAGE PYTHON AS R''' ... ''';

-- ============================================================================

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
