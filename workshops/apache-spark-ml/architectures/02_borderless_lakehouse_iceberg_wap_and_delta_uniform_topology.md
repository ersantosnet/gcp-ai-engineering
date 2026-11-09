# Architecture Blueprint 02: Borderless Open Lakehouse — BigLake Iceberg v2/v3 WAP, Delta Lake 4.x `UniForm` & BigQuery Storage API Topology

> **Scope:** Module 02 (`` `02_open_lakehouse_feature_engineering` ``) — BigLake Iceberg REST Catalog (`CREDENTIAL_MODE_VENDED_CREDENTIALS`), Write-Audit-Publish (WAP) Snapshot Isolation, Iceberg v3 Puffin Deletion Vectors, Delta Lake 4.x `UniForm` + Liquid Clustering + CDF, and Zero-Copy BigQuery Storage Read/Write APIs
> **Navigation:** [Workshop README](../README.md) | [Architecture 00](./00_gold_standard_workshop_blueprint.md) | Companion Lecture: `` `lectures/02_open_lakehouse_iceberg_delta_uniform_and_lsh.md` `` | [Cheatsheet 02](../cheatsheets/02_biglake_iceberg_v3_and_delta_uniform_reference.md)

## 1. Architectural Context: The Borderless Multi-Engine Lakehouse

Enterprise AI pipelines frequently span two complementary execution engines: **Apache Spark 4.x** (for distributed feature pipelines, LSH similarity joins, stateful streaming, and GPU model training) and **Google Cloud BigQuery** (for interactive BI SQL, `VECTOR_SEARCH`, and serverless governance). Copying tables between proprietary warehouse formats and raw Parquet folders creates storage duplication, governance drift, and broken training-serving reproducibility.

This architecture establishes a **single source of truth on Cloud Storage (`gs://my-project-id-lakehouse`)** accessible simultaneously by Managed Spark and BigQuery through three open mechanisms:
1. **BigLake Iceberg REST Catalog (`https://biglake.googleapis.com/iceberg/v1/restcatalog`)** with `CREDENTIAL_MODE_VENDED_CREDENTIALS` (`header.X-Iceberg-Access-Delegation=vended-credentials` and `header.x-goog-user-project=my-project-id`).
2. **Delta Lake 4.x Universal Format (`UniForm`)**, which automatically emits Iceberg metadata snapshots alongside `_delta_log/*.json` commits.
3. **High-Throughput BigQuery Storage Read/Write APIs** (`viewsEnabled=true`, Arrow IPC streaming) and **BigQuery Apache Spark Stored Procedures** (`CREATE OR REPLACE PROCEDURE ... LANGUAGE PYTHON WITH CONNECTION`).

## 2. BigLake Iceberg REST Catalog & Write-Audit-Publish (WAP) Topology

```mermaid
sequenceDiagram
    autonumber
    participant Spark as "Managed Spark 3.0 Session<br/>(project_lakehouse Catalog)"
    participant BigLake as "BigLake Iceberg REST Catalog<br/>(biglake.googleapis.com/iceberg/v1/restcatalog)"
    participant GCS as "Cloud Storage Lakehouse Bucket<br/>(gs://my-project-id-lakehouse)"
    participant Audit as "PySpark Data Quality Gate<br/>(Null / Drift / Schema Invariants)"
    participant Prod as "Downstream Consumers<br/>(BigQuery SQL & Model Training)"

    Spark->>BigLake: "1. Authenticate via ADC + header.x-goog-user-project + vended-credentials"
    BigLake-->>Spark: "Downscoped short-lived GCS OAuth token for table prefix"
    Spark->>BigLake: "2. CREATE BRANCH audit_branch_v1 AT SNAPSHOT s_0"
    Spark->>Spark: "3. SET spark.wap.branch = audit_branch_v1"
    Spark->>GCS: "4. Write new Parquet data files + Puffin Deletion Vectors"
    Spark->>BigLake: "5. Commit Snapshot s_1 to audit_branch_v1 (main remains at s_0)"
    Audit->>Spark: "6. Read VERSION AS OF 'audit_branch_v1' & run statistical assertions"
    Prod->>BigLake: "Concurrent reads on main still see clean Snapshot s_0"
    Audit-->>Spark: "Quality assertions PASS (0 nulls, PSI < 0.10)"
    Spark->>BigLake: "7. CALL system.fast_forward('project_lakehouse.silver.trips', 'main', 'audit_branch_v1')"
    BigLake-->>Prod: "Atomic pointer swap: main now serves Snapshot s_1"
```

### Required Spark Session Properties for BigLake Iceberg REST Catalog
Every session created via `spark_ml_lab.sessions.get_spark_session()` configures three catalogs (`public_lakehouse`, `nyc_taxi_iceberg`, and `project_lakehouse`) with these mandatory properties:
- `spark.sql.catalog.project_lakehouse = org.apache.iceberg.spark.SparkCatalog`
- `spark.sql.catalog.project_lakehouse.type = rest`
- `spark.sql.catalog.project_lakehouse.uri = https://biglake.googleapis.com/iceberg/v1/restcatalog`
- `spark.sql.catalog.project_lakehouse.warehouse = gs://my-project-id-lakehouse`
- `spark.sql.catalog.project_lakehouse.header.x-goog-user-project = my-project-id` (**Critical:** omitting `x-goog-user-project` triggers `HTTP 403 PERMISSION_DENIED` on BigLake REST endpoints)
- `spark.sql.catalog.project_lakehouse.header.X-Iceberg-Access-Delegation = vended-credentials`
- `spark.sql.catalog.project_lakehouse.rest.auth.type = google`

## 3. Iceberg v2 vs. v3 Puffin Deletion Vectors & Delta Lake 4.x `UniForm`

```mermaid
flowchart TB
    subgraph IcebergV3["1. Apache Iceberg v2/v3 Merge-on-Read & Puffin Deletion Vectors"]
        I1["Base Data File<br/>(part-0001.parquet • 10,000,000 rows)"]
        I2["v2 Position Delete Files<br/>(Multiple small delete-*.parquet files<br/>causing read-time merge amplification)"]
        I3["v3 Puffin Deletion Vector (.puffin)<br/>(Single RoaringBitmap binary blob<br/>O(1) bitmask row filtering per data file)"]
        I4["CALL system.rewrite_data_files()<br/>(Bin-pack & materialize deletes)"]
        I1 --> I2 & I3 --> I4
    end

    subgraph DeltaUniForm["2. Delta Lake 4.x Liquid Clustering, CDF & UniForm"]
        D1["Delta Table Write<br/>(CLUSTER BY (pickup_zone, hour_bucket)<br/>Hilbert Space-Filling Curve)"]
        D2["Delta Transaction Log<br/>(_delta_log/00001.json + _change_data/ CDF)"]
        D3["Delta UniForm Post-Commit Hook<br/>(delta.universalFormat.enabledFormats = 'iceberg')"]
        D4["Generated Iceberg Metadata<br/>(metadata/v1.metadata.json + Avro manifests)"]
        D1 --> D2 --> D3 --> D4
    end

    subgraph Consumers["3. Cross-Engine Zero-Copy Readers"]
        C1["Managed Spark 3.0 / 2.3<br/>(pyspark.ml & table_changes CDF)"]
        C2["PyIceberg Thin Client<br/>(Schema & Snapshot Inspection)"]
        C3["BigQuery SQL & VECTOR_SEARCH<br/>(BigLake External / Managed Table)"]
    end

    I4 --> C1 & C2 & C3
    D4 --> C2 & C3
    D2 --> C1
```

### Why Iceberg v3 Puffin Deletion Vectors Outperform v2 Position Deletes
- **The v2 Small-File Delete Problem:** Under `write.delete.mode = merge-on-read` in Iceberg v2, every streaming or micro-batch `DELETE` / `MERGE INTO` emits a new position-delete Parquet file containing `(file_path, pos)` tuples. After 200 micro-batches, a reader scanning a single base Parquet file must open and merge-sort 200 separate delete files, degrading feature scan latency by **3x–8x**.
- **The v3 Puffin Solution:** Iceberg format version `3` replaces scattered position-delete Parquet files with a **Puffin Deletion Vector (`.puffin`)** storing a compressed **64-bit RoaringBitmap** per base data file (`at most one DV per data file per snapshot`). Readers load a single contiguous bitmap into CPU cache and mask deleted row ordinals in $O(1)$ time before `rewrite_data_files` compacts the table.

## 4. Open Table Format & Storage Connector Decision Matrix

| Feature / Capability | BigLake Iceberg v2/v3 (`project_lakehouse`) | Delta Lake 4.x with `UniForm` (`delta`) | BigQuery Native Table via Storage API (`bigquery`) |
| :--- | :--- | :--- | :--- |
| **Primary Metadata Format** | Iceberg JSON metadata + Avro manifest lists/files | `_delta_log/*.json` + Parquet checkpoints + async Iceberg metadata | Google Capacitor + Colossus distributed metadata |
| **Credential Delegation** | BigLake REST `CREDENTIAL_MODE_VENDED_CREDENTIALS` | GCS IAM via Workload / Service Account ADC | BigQuery IAM (`roles/bigquery.dataViewer` + `readSessionUser`) |
| **Branching & Isolation** | Native Git-like branches (`spark.wap.branch` + `fast_forward`) | Commit timestamps & snapshot versions (`VERSION AS OF`) | Table snapshots & time-travel (`FOR SYSTEM_TIME AS OF`) |
| **Multi-Column Clustering** | `WRITE ORDERED BY` / Z-Order via `rewrite_data_files(strategy='sort')` | Native **Liquid Clustering** (`CLUSTER BY`) via Hilbert curves | Native automatic BigQuery `CLUSTER BY` (up to 4 columns) |
| **Row-Level Change Feed** | Incremental changelog scan (`start-snapshot-id` to `end-snapshot-id`) | Native Change Data Feed (`delta.enableChangeDataFeed = true`, `_change_data`) | BigQuery `APPENDS()` and `CHANGES()` table-valued functions |
| **Spark Read Transport** | Vectorized Parquet/Arrow reader (`iceberg-spark-runtime`) | Vectorized Parquet reader (`delta-spark`) | Direct gRPC Arrow IPC streams (`spark-bigquery-connector`) |
| **Reproducibility Pattern** | Pass immutable `snapshot-id` into model training metadata | Pass `versionAsOf` integer commit into training metadata | Pass `snapshot_millis` or table decorator into training metadata |

## 5. BigQuery Storage Read/Write API & Spark Stored Procedure Topology

When joining Lakehouse data in Cloud Storage with enterprise dimensions in BigQuery:
1. **High-Throughput Storage Read API (`spark.read.format("bigquery")`):**
   - Bypasses the BigQuery REST Query job result export bottleneck by opening parallel gRPC `ReadStream` channels directly from BigQuery storage shards to Spark executors in **Apache Arrow IPC format** (`readDataFormat = "ARROW"`).
   - Pushes column projections (`selectedFields`) and row predicates (`rowRestriction`) down into BigQuery storage before any bytes traverse the network.
   - When reading BigQuery views or materialized views, always set `.option("viewsEnabled", "true")` and `.option("materializationDataset", "spark_ml_workshop")`.
2. **Two-Phase Storage Write API:**
   - buffers executor Arrow/Parquet outputs into `temporaryGcsBucket = "my-project-id-spark-staging"` (or direct Storage Write streams) and commits atomically into `spark_ml_workshop.<table_name>`.
3. **BigQuery Apache Spark Stored Procedures (`02.3`):**
   - Allows SQL analysts to invoke distributed `pyspark.ml` pipelines directly from BigQuery SQL (`CALL spark_ml_workshop.train_feature_pipeline()`) using a `CLOUD_RESOURCE` Spark connection (`us-central1.spark-proc-conn`).
   - **SQL Parsing Rule:** Inside `.sql` stored procedure files, always wrap the embedded Python body in single-quoted raw strings `R'''...'''` (never double-quoted `R"""..."""`) so SQL parsers and static verifiers parse nested Python docstrings cleanly.

## 6. Locality-Sensitive Hashing (LSH) & Sub-Quadratic Similarity Joins (`02.4`)

When deduplicating millions of lakehouse records or finding nearest-neighbor trips across high-dimensional TF-IDF (`HashingTF` + `IDF`) or numeric embeddings, a naive Cartesian cross-join requires $O(N^2)$ comparisons ($5 \times 10^{11}$ pairs for $N = 10^6$ rows). Spark ML provides two distributed LSH estimators that hash similar vectors into shared buckets in $O(N)$ time:
1. **`MinHashLSH` (Jaccard Distance over Binary/Sparse Token Sets):**
   - Applies $k$ independent universal random permutations $h_j(x) = (a_j x + b_j) \bmod p$ and records the minimum hash per shingle set.
   - Collision probability equals exact Jaccard similarity: $P(h_{\min}(A) = h_{\min}(B)) = \frac{\lvert A \cap B \rvert}{\lvert A \cup B \rvert} = 1 - d_{\text{Jaccard}}(A, B)$.
2. **`BucketedRandomProjectionLSH` (Euclidean $L_2$ Distance over Continuous Feature Vectors):**
   - Projects normalized vectors onto random unit Gaussian vectors $v \sim \mathcal{N}(0, I_d)$ quantized by bucket width $w$ (`bucketLength`): $h_{v,b}(x) = \lfloor \frac{x \cdot v + b}{w} \rfloor$.
   - Calling `lsh_model.approxSimilarityJoin(df_a, df_b, threshold=0.35, distCol="dist")` prunes comparisons strictly to records colliding in at least one hash table (`numHashTables=3..5`).

```python
from pyspark.ml.feature import BucketedRandomProjectionLSH, MinHashLSH

# 1. Iceberg Write-Audit-Publish (WAP) branch staging & atomic fast-forward
spark.sql("ALTER TABLE project_lakehouse.silver.trips CREATE BRANCH IF NOT EXISTS audit_v1")
spark.conf.set("spark.wap.branch", "audit_v1")
cleaned_trips_df.writeTo("project_lakehouse.silver.trips").append()
spark.conf.unset("spark.wap.branch")
spark.sql("CALL project_lakehouse.system.fast_forward('project_lakehouse.silver.trips', 'main', 'audit_v1')")

# 2. Sub-quadratic LSH similarity join over continuous feature vectors
brp_lsh = BucketedRandomProjectionLSH(
    inputCol="norm_features", outputCol="lsh_hashes", bucketLength=1.5, numHashTables=4
)
lsh_model = brp_lsh.fit(feature_df)
similar_pairs_df = lsh_model.approxSimilarityJoin(feature_df, query_df, threshold=0.35, distCol="euclidean_dist")
```

| Lesson Directory | Architectural Focus | Storage & Feature Primitives |
| :--- | :--- | :--- |
| `` `02.1_biglake_iceberg_wap_time_travel_and_compaction` `` | BigLake Iceberg REST Catalog (`vended-credentials`), WAP branching, Puffin DVs | `spark.wap.branch`, `fast_forward`, `TIMESTAMP AS OF`, `rewrite_data_files`, `pyiceberg` |
| `` `02.2_delta_lake_uniform_liquid_clustering_and_cdf` `` | Delta Lake 4.x `UniForm` Iceberg interop, Hilbert Liquid Clustering, CDF | `CLUSTER BY`, `delta.enableChangeDataFeed`, `table_changes`, DV compaction |
| `` `02.3_bigquery_storage_api_feature_selectors_and_spark_procs` `` | Zero-copy Arrow BigQuery Storage API, feature selectors, Spark Stored Proc `.sql` | `UnivariateFeatureSelector`, `VarianceThresholdSelector`, `PCA`, `FeatureHasher`, `R'''...'''` |
| `` `02.4_text_featurization_and_lsh_similarity_at_scale` `` | Distributed NLP & sub-quadratic approximate nearest-neighbor deduplication | `Tokenizer`, `StopWordsRemover`, `NGram`, `Word2Vec`, `MinHashLSH`, `BucketedRandomProjectionLSH` |

## 7. Production Checklist & Official Documentation References

- [ ] Always include `header.x-goog-user-project` and `header.X-Iceberg-Access-Delegation = vended-credentials` when configuring BigLake Iceberg REST catalogs.
- [ ] Pin every production `Pipeline.fit()` run to an explicit Iceberg `snapshot-id` (`option("snapshot-id", snap_id)`) or `TIMESTAMP AS OF` so training datasets are 100% reproducible.
- [ ] Use Write-Audit-Publish (`spark.wap.branch`) before exposing engineered feature updates to downstream training or online feature views.
- [ ] Run `CALL project_lakehouse.system.rewrite_data_files(...)` and `expire_snapshots(...)` on a scheduled cadence to bound manifest and delete-file overhead.

### Official Documentation Links
- [Google Cloud BigLake Iceberg REST Catalog Documentation](https://docs.cloud.google.com/lakehouse/docs/iceberg-rest-catalog)
- [Google Cloud Public Lakehouse Datasets (`lakehouse-public-data`)](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Apache Iceberg Specification (v1, v2, v3 & Puffin Deletion Vectors)](https://iceberg.apache.org/spec/)
- [Delta Lake Universal Format (`UniForm`), Liquid Clustering & Change Data Feed](https://docs.delta.io/latest/delta-uniform.html)
- [Google Cloud BigQuery Spark Connector & Spark Stored Procedures](https://docs.cloud.google.com/bigquery/docs/spark-procedures)
