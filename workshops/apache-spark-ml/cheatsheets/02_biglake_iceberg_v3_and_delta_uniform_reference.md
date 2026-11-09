# Cheatsheet 02: BigLake Iceberg v2/v3, Write-Audit-Publish (WAP), Puffin Deletion Vectors & Delta Lake 4.x `UniForm` Reference

> **Quick Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 02](../architectures/02_borderless_lakehouse_iceberg_wap_and_delta_uniform_topology.md)

## 1. BigLake Iceberg REST Catalog Session Configuration Matrix

Every Managed Spark session in `workshops/apache-spark-ml/` mounts three Iceberg REST Catalogs over `https://biglake.googleapis.com/iceberg/v1/restcatalog`:

| Catalog Alias | GCS Warehouse URI | Access Mode | Required Headers & Delegation Properties |
| :--- | :--- | :--- | :--- |
| **`public_lakehouse`** | `gs://lakehouse-public-data` | Read-Only Public | `header.x-goog-user-project=my-project-id`, `header.X-Iceberg-Access-Delegation=vended-credentials` |
| **`nyc_taxi_iceberg`** | `gs://biglake-public-nyc-taxi-iceberg` | Read-Only Public | `header.x-goog-user-project=my-project-id`, `header.X-Iceberg-Access-Delegation=vended-credentials` |
| **`project_lakehouse`** | `gs://my-project-id-lakehouse` | Read / Write Medallion (`bronze`, `silver`, `gold`) | `header.x-goog-user-project=my-project-id`, `header.X-Iceberg-Access-Delegation=vended-credentials`, `rest.auth.type=google` |

```python
# Exact Spark properties required for a BigLake Iceberg REST Catalog:
ICEBERG_REST_CONF = {
    "spark.sql.extensions": "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
    "spark.sql.catalog.project_lakehouse": "org.apache.iceberg.spark.SparkCatalog",
    "spark.sql.catalog.project_lakehouse.type": "rest",
    "spark.sql.catalog.project_lakehouse.uri": "https://biglake.googleapis.com/iceberg/v1/restcatalog",
    "spark.sql.catalog.project_lakehouse.warehouse": "gs://my-project-id-lakehouse",
    "spark.sql.catalog.project_lakehouse.header.x-goog-user-project": "my-project-id",
    "spark.sql.catalog.project_lakehouse.header.X-Iceberg-Access-Delegation": "vended-credentials",
    "spark.sql.catalog.project_lakehouse.rest.auth.type": "google",
}
```

> [!IMPORTANT]
> Never omit `header.x-goog-user-project`. The BigLake Iceberg REST endpoint bills metadata quota against the caller project header and returns `HTTP 403 PERMISSION_DENIED` if the header is missing.

## 2. Iceberg v2/v3 DDL, Merge-on-Read & Puffin Deletion Vectors Quick Reference

```sql
-- 1. Create an Iceberg v3 feature table with Merge-on-Read Puffin Deletion Vectors
CREATE TABLE IF NOT EXISTS project_lakehouse.silver.nyc_taxi_features (
    trip_id STRING,
    pickup_datetime TIMESTAMP,
    PULocationID INT,
    DOLocationID INT,
    trip_distance DOUBLE,
    fare_amount DOUBLE,
    tip_amount DOUBLE,
    high_tip_label INT
)
USING iceberg
PARTITIONED BY (days(pickup_datetime), bucket(16, PULocationID))
TBLPROPERTIES (
    'format-version' = '3',
    'write.delete.mode' = 'merge-on-read',
    'write.update.mode' = 'merge-on-read',
    'write.merge.mode' = 'merge-on-read',
    'write.parquet.compression-codec' = 'zstd'
);
```

| Iceberg Table Property / Feature | Format v2 Behavior | Format v3 Behavior | Impact on Spark ML Feature Scans |
| :--- | :--- | :--- | :--- |
| **Row-Level Deletes (`merge-on-read`)** | Emits multiple position-delete Parquet files (`(file_path, pos)`) | Emits **1 Puffin Deletion Vector (`.puffin` RoaringBitmap)** per base data file | v3 eliminates multi-file delete merge amplification (`3x–8x` faster scan after updates) |
| **Default Column Values** | Not supported in v2 metadata | Initial & write default values supported in schema evolution | Safe online/offline feature column additions without full table rewrite |
| **Multi-Argument Transforms** | Single-column partition transforms (`days(ts)`, `bucket(16, id)`) | Supports multi-argument transforms & nanosecond timestamps | Richer temporal and composite partitioning for feature views |

## 3. Write-Audit-Publish (WAP) & Snapshot Time-Travel Commands

```sql
-- Step 1: Create an isolated audit branch from the current main snapshot
ALTER TABLE project_lakehouse.silver.nyc_taxi_features CREATE BRANCH IF NOT EXISTS wap_audit_2026_02;

-- Step 2: Route all session writes to the audit branch (production main is untouched)
SET spark.wap.branch = wap_audit_2026_02;

INSERT INTO project_lakehouse.silver.nyc_taxi_features
SELECT * FROM project_lakehouse.bronze.staged_trips WHERE trip_distance > 0.0;

-- Step 3: Unset WAP branch and audit the staged branch via VERSION AS OF
RESET spark.wap.branch;

SELECT COUNT(*) AS row_count, SUM(CASE WHEN fare_amount IS NULL THEN 1 ELSE 0 END) AS null_fares
FROM project_lakehouse.silver.nyc_taxi_features VERSION AS OF 'wap_audit_2026_02';

-- Step 4: Atomically fast-forward main to the audited branch snapshot
CALL project_lakehouse.system.fast_forward(
    table => 'project_lakehouse.silver.nyc_taxi_features',
    branch => 'main',
    to => 'wap_audit_2026_02'
);
```

### Metadata Inspection & Maintenance Stored Procedures
| Metadata Table / Stored Procedure | Exact SQL / PySpark Invocation | Purpose |
| :--- | :--- | :--- |
| **Inspect Snapshots** | `SELECT snapshot_id, committed_at, operation, summary FROM project_lakehouse.silver.nyc_taxi_features.snapshots` | Retrieve immutable `snapshot_id` for reproducible model training |
| **Inspect Delete / Data Files** | `SELECT content, file_format, record_count, file_size_in_bytes FROM project_lakehouse.silver.nyc_taxi_features.files` | Monitor small-file fragmentation and Puffin DV counts (`content = 1`) |
| **Inspect Branches & Tags** | `SELECT name, type, snapshot_id FROM project_lakehouse.silver.nyc_taxi_features.refs` | Audit active WAP branches and immutable release tags |
| **Bin-Pack & Compact DVs** | `CALL project_lakehouse.system.rewrite_data_files(table => 'project_lakehouse.silver.nyc_taxi_features', options => map('min-input-files', '5'))` | Materialize Puffin Deletion Vectors and compact small Parquet files |
| **Expire Old Snapshots** | `CALL project_lakehouse.system.expire_snapshots(table => 'project_lakehouse.silver.nyc_taxi_features', retain_last => 10)` | Reclaim orphaned GCS storage while preserving recent training snapshots |

## 4. Delta Lake 4.x `UniForm`, Liquid Clustering & Change Data Feed (CDF)

```sql
-- Create a Delta Lake 4.x table with Liquid Clustering, CDF, and Iceberg UniForm metadata
CREATE TABLE IF NOT EXISTS delta.`gs://my-project-id-lakehouse/delta/rider_features` (
    rider_id STRING,
    zone_id INT,
    rolling_30d_trips INT,
    rolling_30d_tip_ratio DOUBLE,
    updated_at TIMESTAMP
)
USING DELTA
CLUSTER BY (zone_id, rider_id)
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.enableDeletionVectors' = 'true',
    'delta.columnMapping.mode' = 'name',
    'delta.universalFormat.enabledFormats' = 'iceberg'
);

-- Compact and re-cluster data along the Hilbert curve
OPTIMIZE delta.`gs://my-project-id-lakehouse/delta/rider_features`;
```

```python
# Read incremental row-level changes (_change_type: insert, update_preimage, update_postimage, delete)
cdf_df = (
    spark.read.format("delta")
    .option("readChangeFeed", "true")
    .option("startingVersion", 1)
    .load("gs://my-project-id-lakehouse/delta/rider_features")
)
```

## 5. BigQuery Storage Read/Write API & Spark Stored Procedure Reference

```python
# 1. High-throughput Arrow read from BigQuery table or view
bq_df = (
    spark.read.format("bigquery")
    .option("table", "my-project-id:spark_ml_workshop.zone_lookup")
    .option("viewsEnabled", "true")
    .option("materializationDataset", "spark_ml_workshop")
    .option("readDataFormat", "ARROW")
    .load()
)

# 2. Write engineered features back to BigQuery
featured_df.write.format("bigquery").option(
    "table", "my-project-id:spark_ml_workshop.gold_training_features"
).option("temporaryGcsBucket", "my-project-id-spark-staging").mode("overwrite").save()
```

## 6. Official Documentation References

- [Google Cloud BigLake Iceberg REST Catalog Guide](https://docs.cloud.google.com/lakehouse/docs/iceberg-rest-catalog)
- [Google Cloud Public Lakehouse Datasets (`lakehouse-public-data`)](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Apache Iceberg Spark SQL DDL, Branching & Procedures](https://iceberg.apache.org/docs/latest/spark-procedures/)
- [Delta Lake Universal Format (`UniForm`) & Liquid Clustering](https://docs.delta.io/latest/delta-uniform.html)
- [Google Cloud BigQuery Spark Connector Documentation](https://docs.cloud.google.com/dataproc/docs/concepts/connectors/bigquery)
