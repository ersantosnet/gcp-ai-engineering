-- ============================================================================
-- Sub-Module 06.3: Apache Spark Stored Procedures in BigQuery
-- ============================================================================

-- 1. Create an Inline PySpark Stored Procedure in BigQuery (`engine = 'SPARK'`)
CREATE OR REPLACE PROCEDURE `bq_ai_workshop.sp_spark_ticket_metrics`(
  filter_tier STRING
)
WITH CONNECTION `us.vertex-ai-conn`
OPTIONS (
  engine = 'SPARK',
  runtime_version = '2.2'
)
LANGUAGE PYTHON AS R'''
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.appName("bq-spark-ticket-metrics").getOrCreate()

# Read support_tickets via the high-speed BigQuery Storage Read API
tickets_df = (
    spark.read.format("bigquery")
    .option("table", "bq_ai_workshop.support_tickets")
    .load()
)

# Aggregate word counts and ticket statistics in PySpark
summary_df = (
    tickets_df
    .withColumn("word_count", F.size(F.split(F.col("ticket_text"), " ")))
    .groupBy("customer_tier", "category")
    .agg(
        F.count("*").alias("total_tickets"),
        F.round(F.avg("word_count"), 2).alias("avg_ticket_words"),
        F.max("word_count").alias("max_ticket_words")
    )
)

# Write aggregated DataFrame back to BigQuery via Storage Write API
(
    summary_df.write.format("bigquery")
    .option("table", "bq_ai_workshop.spark_ticket_metrics_output")
    .option("writeMethod", "direct")
    .mode("overwrite")
    .save()
)
''';

-- 2. Invoke the Apache Spark Procedure from Standard SQL (`CALL`)
-- CALL `bq_ai_workshop.sp_spark_ticket_metrics`('Enterprise');
