-- Lesson 02.3: BigQuery Studio Apache Spark Stored Procedure
-- Executes distributed PySpark feature selection (VarianceThresholdSelector,
-- UnivariateFeatureSelector, PCA) over BigQuery Storage Read/Write APIs.

CREATE OR REPLACE PROCEDURE `my-project-id.spark_ml_workshop.sp_curate_customer_order_features`(
  source_table STRING,
  target_table STRING,
  top_k_features INT64
)
WITH CONNECTION `my-project-id.us.spark-lakehouse-conn`
OPTIONS(
  engine='SPARK',
  runtime_version='2.2',
  properties=[
    ("spark.sql.adaptive.enabled", "true"),
    ("spark.sql.adaptive.coalescePartitions.enabled", "true")
  ]
)
LANGUAGE PYTHON AS R'''
from pyspark.ml import Pipeline
from pyspark.ml.feature import (
    PCA,
    QuantileDiscretizer,
    UnivariateFeatureSelector,
    VarianceThresholdSelector,
    VectorAssembler,
)
from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def run_procedure() -> None:
    spark = SparkSession.builder.appName("bq-spark-stored-proc-02-3").getOrCreate()
    raw_df = (
        spark.read.format("bigquery")
        .option("table", source_table)
        .load()
        .filter(F.col("order_item_count").isNotNull())
    )

    enriched_df = (
        raw_df.withColumn("order_count_d", F.col("order_item_count").cast("double"))
        .withColumn("user_mod_bucket", (F.col("user_id") % F.lit(10)).cast("double"))
        .withColumn("label", F.when(F.col("order_item_count") > F.lit(1), F.lit(1.0)).otherwise(F.lit(0.0)))
    )

    train_df, eval_df = enriched_df.randomSplit([0.8, 0.2], seed=42)

    discretizer = QuantileDiscretizer(
        numBuckets=4,
        inputCol="order_count_d",
        outputCol="order_quartile",
        handleInvalid="keep",
    )
    assembler = VectorAssembler(
        inputCols=["order_count_d", "user_mod_bucket", "order_quartile"],
        outputCol="raw_features",
        handleInvalid="keep",
    )
    var_selector = VarianceThresholdSelector(
        varianceThreshold=0.0,
        featuresCol="raw_features",
        outputCol="var_selected",
    )
    uni_selector = UnivariateFeatureSelector(
        featuresCol="var_selected",
        outputCol="selected_features",
        labelCol="label",
        selectionMode="numTopFeatures",
    )
    uni_selector.setFeatureType("continuous").setLabelType("categorical").setSelectionThreshold(int(top_k_features))
    pca = PCA(k=2, inputCol="selected_features", outputCol="pca_features")

    pipeline_model = Pipeline(
        stages=[discretizer, assembler, var_selector, uni_selector, pca]
    ).fit(train_df)

    curated_df = pipeline_model.transform(eval_df).select(
        "user_id",
        "status",
        "order_item_count",
        "order_quartile",
        "label",
    )
    (
        curated_df.write.format("bigquery")
        .option("table", target_table)
        .option("writeMethod", "direct")
        .mode("overwrite")
        .save()
    )


run_procedure()
''';

CALL `my-project-id.spark_ml_workshop.sp_curate_customer_order_features`(
  'my-project-id.spark_ml_workshop.customer_order_features',
  'my-project-id.spark_ml_workshop.customer_order_features_curated',
  2
);
