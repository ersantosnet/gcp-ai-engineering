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
-- SOLUTION:
-- ============================================================================
CREATE OR REPLACE PROCEDURE `bq_ai_workshop.sp_spark_churn_cohorts`()
WITH CONNECTION `us.vertex-ai-conn`
OPTIONS (
  engine = 'SPARK',
  runtime_version = '2.2'
)
LANGUAGE PYTHON AS R'''
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.appName("bq-spark-churn-cohorts").getOrCreate()

churn_df = (
    spark.read.format("bigquery")
    .option("table", "bq_ai_workshop.customer_churn_tabular")
    .load()
)

cohorts_df = (
    churn_df
    .withColumn("spend_to_calls_ratio", F.col("monthly_spend_usd") / (F.col("support_calls_90d") + F.lit(1.0)))
    .groupBy("plan_tier", "contract_type")
    .agg(
        F.count("*").alias("customer_count"),
        F.round(F.avg("churned") * 100.0, 2).alias("churn_rate_pct"),
        F.round(F.avg("spend_to_calls_ratio"), 2).alias("avg_spend_to_calls_ratio")
    )
)

(
    cohorts_df.write.format("bigquery")
    .option("table", "bq_ai_workshop.spark_churn_cohorts")
    .option("writeMethod", "direct")
    .mode("overwrite")
    .save()
)
''';
