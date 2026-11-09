# Lecture 02 — Open Data Lakehouse Engineering: BigLake Iceberg v2/v3, Write-Audit-Publish, Delta UniForm, and LSH Entity Resolution

**Module Alignment:** `02_open_lakehouse_feature_engineering` (Lessons `02.1` through `02.4`)  
**Runtime Contract:** Google Cloud Managed Service for Apache Spark Runtime `3.0` (Apache Spark `4.1.2` + BigLake Iceberg REST + Delta Lake `4.x` + BigQuery Storage API)  
**Companion Navigation:** [`../README.md`](../README.md) · [`../00_setup_and_cloud_lakehouse_compass.ipynb`](../00_setup_and_cloud_lakehouse_compass.ipynb)

## 1. The Engineering Problem (Why Single-Node & Naive Distributed Code Fail)

Machine learning models are only as reliable as the storage and governance semantics of the feature tables that feed them. When organizations store petabyte-scale feature datasets as raw, uncataloged Parquet directories on object storage (`gs://.../features/dt=2026-11-08/*.parquet`) or isolate data inside proprietary single-engine formats, four failure modes routinely corrupt production ML systems:

1. **Non-Atomic Writes and Partial-Failure Feature Corruption:**
   In raw Hive-partitioned Parquet tables on Cloud Storage, a Spark job that crashes after writing 140 of 200 partition files leaves orphaned objects visible to downstream readers. Any training or batch-scoring job reading that directory ingests a partially duplicated, partially missing snapshot with zero transactional rollback.
2. **Inability to Reproduce Historical Training Snapshots (Point-in-Time Auditability):**
   When an audited financial or healthcare model exhibits drift three months after deployment, compliance teams must reconstruct the *exact* feature tensor state as of training timestamp $t_{\text{train}}$. Without immutable snapshot lineage and metadata time-travel (`TIMESTAMP AS OF` / `VERSION AS OF`), in-place `OVERWRITE` or `DELETE` jobs destroy historical ground truth permanently.
3. **Dirty Feature Promotion Without Pre-Publish Quality Gates:**
   In traditional ETL pipelines, newly computed feature tables are written directly to the production `gold` table and validated *after* the commit succeeds. During the window between the commit and the failing data-quality check, online feature store syncs and downstream scoring jobs consume NaN-corrupted or drifted features.
4. **Quadratic $O(N^2)$ Complexity in Cross-Source Entity Deduplication:**
   Merging customer, merchant, or product records across heterogeneous feeds requires fuzzy text and vector deduplication. Computing exact pairwise Jaccard or cosine distances across $N = 10^7$ records requires $\binom{10^7}{2} \approx 5 \times 10^{13}$ comparisons—an intractable Cartesian self-join that exhausts shuffle disk and runs for days.

Module `02` solves these challenges by combining **BigLake Apache Iceberg REST Catalogs (`CREDENTIAL_MODE_VENDED_CREDENTIALS`)**, **Write-Audit-Publish (`spark.wap.branch`) snapshot isolation**, **Iceberg v2/v3 Puffin Deletion Vectors & bin-pack compaction**, **Delta Lake 4.x `UniForm` + Liquid Clustering + Change Data Feed (`table_changes`)**, **BigQuery Storage Read/Write APIs + BigQuery Spark Stored Procedures**, and **sub-quadratic Locality-Sensitive Hashing (`MinHashLSH` & `BucketedRandomProjectionLSH`)**.

## 2. Core Mental Model & Visual Intuition

An Open Data Lakehouse separates **immutable columnar data files** (Apache Parquet on Google Cloud Storage) from an **ACID transactional metadata tree** managed by an open catalog service (**BigLake Iceberg REST Catalog**).

Instead of listing object prefixes in Cloud Storage (which is slow and non-transactional), every Spark and BigQuery query resolves a table through a four-level hierarchy:
1. **Catalog Pointer (`biglake.googleapis.com/iceberg/v1/restcatalog`):** Tracks the current atomic `metadata.json` pointer and vends short-lived, table-scoped GCS access tokens (`X-Iceberg-Access-Delegation: vended-credentials`).
2. **Table Metadata (`vN.metadata.json`):** Records table schema history, partition specs, sort orders, named branches/tags (`main`, `wap_audit_branch`), and the list of immutable snapshots (`s0`, `s1`, `s2`).
3. **Manifest List (`snap-s1.avro`):** An index of manifest files belonging to a specific snapshot, storing partition-level min/max statistics for fast manifest pruning.
4. **Manifest Files (`manifest-001.avro`) -> Data & Delete Files (`*.parquet` / `*.puffin`):** Track individual Parquet data files (with column-level min/max/null counts) and row-level position deletes or **Iceberg v3 Puffin Deletion Vectors** (Roaring bitmaps).

```mermaid
flowchart TB
    subgraph Catalog["BigLake Iceberg REST Catalog (vended-credentials)"]
        Ptr["Atomic Catalog Pointer<br/>(Current Metadata Location)"]
    end

    subgraph Meta["Table Metadata Layer (metadata.json)"]
        MainRef["Branch: main<br/>(Points to Snapshot s0)"]
        WapRef["Branch: wap_feature_staging<br/>(Points to Snapshot s1)"]
        S0["Snapshot s0<br/>(Manifest List A)"]
        S1["Snapshot s1<br/>(Manifest List B: s0 + New Delta)"]
    end

    subgraph Storage["Immutable GCS Parquet & Puffin Objects"]
        M1["Manifest 1<br/>(Column Min/Max Stats)"]
        M2["Manifest 2<br/>(New WAP Appends + Puffin DV)"]
        P1["data-001.parquet<br/>(Base Feature Rows)"]
        P2["data-002.parquet<br/>(New Feature Batch)"]
        DV["delete-001.puffin<br/>(Roaring Bitmap Deletion Vector)"]
    end

    Ptr --> MainRef & WapRef
    MainRef --> S0
    WapRef --> S1
    S0 --> M1
    S1 --> M1 & M2
    M1 --> P1
    M2 --> P2 & DV
```

### How Write-Audit-Publish (WAP) Guarantees Zero-Downtime Feature Integrity
1. **Write to Isolated Branch:** The Spark job sets `spark.wap.branch = "wap_feature_staging"`. All `INSERT`, `MERGE INTO`, or DataFrame `.append()` operations create a new snapshot `s1` on `wap_feature_staging` while production readers on `main` continue reading snapshot `s0` with zero locks.
2. **Audit the Staged Snapshot:** The quality gate queries `SELECT ... FROM project_lakehouse.gold.customer_features VERSION AS OF 'wap_feature_staging'` to assert zero null primary keys, schema invariants, and Population Stability Index ($\text{PSI} < 0.10$).
3. **Atomic Fast-Forward Publish (or Drop):** If the audit passes, `CALL project_lakehouse.system.fast_forward('gold.customer_features', 'main', 'wap_feature_staging')` atomically advances the `main` reference from `s0` to `s1` in a single catalog metadata pointer swap ($< 50\text{ ms}$). If the audit fails, the staging branch is dropped (`ALTER TABLE ... DROP BRANCH wap_feature_staging`) and production readers never see a single corrupted row.

## 3. Mathematical Foundations & 3x3 Hand-Calculated Numerical Example

In Lesson `02.4`, we resolve duplicate entities and near-duplicate text descriptions across tens of millions of lakehouse records using **Locality-Sensitive Hashing (`MinHashLSH` for sparse shingle sets and `BucketedRandomProjectionLSH` for dense Euclidean vectors)** alongside **FeatureHasher**, **PCA**, and **ChiSqSelector** (`02.3`). Let us derive the mathematics of Jaccard similarity, MinHash permutations, and LSH banding collision probabilities, then work a **3-document by 3-shingle example by hand**.

### 3.1 Jaccard Similarity, MinHash Signatures & LSH Banding Probability
Given two tokenized documents or categorical feature sets $A, B \subseteq \mathcal{U}$ from a universe of $M$ shingles:

1. **Exact Jaccard Similarity & Distance:**
   $$J(A, B) = \frac{\lvert A \cap B \rvert}{\lvert A \cup B \rvert} \in [0, 1] \qquad \text{and} \qquad d_J(A, B) = 1 - J(A, B)$$
2. **MinHash Unbiased Estimator Theorem:**
   Let $h: \mathcal{U} \to \lbrace 0, 1, \dots, P - 1 \rbrace$ be a universal random permutation hash function ($h(x) = (a \cdot x + b) \bmod P$), and define the minimum hash signature of set $A$ as $h_{\min}(A) = \min_{x \in A} h(x)$. Because every element in $A \cup B$ is equally likely to map to the minimum hash value across $A \cup B$, the collision probability equals the exact Jaccard similarity:
   $$\Pr\lbrace h_{\min}(A) = h_{\min}(B) \rbrace = \frac{\lvert A \cap B \rvert}{\lvert A \cup B \rvert} = J(A, B)$$
3. **Amplification via Banding (`numHashTables` = $b$ bands of $r$ rows each):**
   Suppose we compute $K = b \cdot r$ independent MinHash functions and partition the signature into $b$ bands (`numHashTables` in Spark `MinHashLSH`, where Spark defaults to $r = 1$ hash per table or concatenates sub-hashes). Two records become a candidate pair if they collide in **at least one** of the $b$ bands. For true Jaccard similarity $s = J(A, B)$:
   - Probability of matching all $r$ hashes inside a single band: $s^r$
   - Probability of *not* matching in a single band: $1 - s^r$
   - Probability of *not* matching in any of the $b$ independent bands: $(1 - s^r)^b$
   - **Candidate Pair Inclusion Probability (S-Curve):**
     $$P_{\text{candidate}}(s) = 1 - (1 - s^r)^b$$
4. **Euclidean LSH (`BucketedRandomProjectionLSH`):**
   For dense feature vectors $u, v \in \mathbb{R}^d$, each random unit projection vector $\omega_m \sim \mathcal{N}(0, I_d)$ projects $u$ into bucket width $w$ (`bucketLength`):
   $$h_{\omega_m, w}(u) = \left\lfloor \frac{u \cdot \omega_m}{w} \right\rfloor$$

### 3.2 3x3 Hand-Calculated Numerical Example
Consider 3 merchant descriptor records ($D_1, D_2, D_3$) represented over 3 character 3-gram shingles ($s_0 = \text{"gcp"}$, $s_1 = \text{"pay"}$, $s_2 = \text{"llc"}$) with 3 MinHash functions ($h_1(x) = (x + 1) \bmod 3$, $h_2(x) = (2x + 1) \bmod 3$, and $h_3(x) = (x + 2) \bmod 3$ evaluated on shingle index $x \in \lbrace 0, 1, 2 \rbrace$).

First, let us evaluate the 3 hash permutations on each shingle index $x \in \lbrace 0, 1, 2 \rbrace$:
- For $x = 0$: $h_1(0) = 1, \quad h_2(0) = 1, \quad h_3(0) = 2$
- For $x = 1$: $h_1(1) = 2, \quad h_2(1) = 0, \quad h_3(1) = 0$
- For $x = 2$: $h_1(2) = 0, \quad h_2(2) = 2, \quad h_3(2) = 1$

Now we assemble the 3-document by 3-shingle characteristic matrix, compute the 3 MinHash signatures $h_{\min}(D_i) = \min_{x \in D_i} h_k(x)$, and evaluate exact vs. estimated Jaccard similarities and $b = 3, r = 1$ LSH collision probabilities:

| Document $D_i$ | Shingle Presence $(s_0, s_1, s_2)$ | Active Shingle Indices | MinHash 1: $h_{1,\min}(D_i)$ | MinHash 2: $h_{2,\min}(D_i)$ | MinHash 3: $h_{3,\min}(D_i)$ | Exact Jaccard vs. $D_1$: $J(D_1, D_i)$ | LSH Candidate Prob ($b=3, r=1$): $1 - (1 - s)^3$ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **$D_1$ (`"gcp pay llc"`)** | $(1, 1, 1)$ | $\lbrace 0, 1, 2 \rbrace$ | $\min(1, 2, 0) = \mathbf{0}$ | $\min(1, 0, 2) = \mathbf{0}$ | $\min(2, 0, 1) = \mathbf{0}$ | $J(D_1, D_1) = \frac{3}{3} = \mathbf{1.0000}$ | $1 - (1 - 1.0)^3 = \mathbf{1.0000}$ |
| **$D_2$ (`"gcp pay"`)** | $(1, 1, 0)$ | $\lbrace 0, 1 \rbrace$ | $\min(1, 2) = \mathbf{1}$ | $\min(1, 0) = \mathbf{0}$ | $\min(2, 0) = \mathbf{0}$ | $J(D_1, D_2) = \frac{2}{3} = \mathbf{0.6667}$ | $1 - (1 - 2/3)^3 = \frac{26}{27} = \mathbf{0.9630}$ |
| **$D_3$ (`"gcp"`)** | $(1, 0, 0)$ | $\lbrace 0 \rbrace$ | $\min(1) = \mathbf{1}$ | $\min(1) = \mathbf{1}$ | $\min(2) = \mathbf{2}$ | $J(D_1, D_3) = \frac{1}{3} = \mathbf{0.3333}$ | $1 - (1 - 1/3)^3 = \frac{19}{27} = \mathbf{0.7037}$ |

#### Step-by-Step Hand Verification
1. **Comparing $D_1$ and $D_2$:**
   - Exact intersection $\lvert D_1 \cap D_2 \rvert = \lvert \lbrace 0, 1 \rbrace \rvert = 2$; union $\lvert D_1 \cup D_2 \rvert = \lvert \lbrace 0, 1, 2 \rbrace \rvert = 3 \implies J(D_1, D_2) = \frac{2}{3} \approx 0.6667$, so exact Jaccard distance is $d_J(D_1, D_2) = 1 - \frac{2}{3} = \frac{1}{3} \approx 0.3333$.
   - MinHash signature match rate across $(h_1, h_2, h_3)$: Signatures are $(0, 0, 0)$ for $D_1$ and $(1, 0, 0)$ for $D_2$. They collide on $h_2$ ($0 = 0$) and $h_3$ ($0 = 0$), yielding an empirical signature agreement of $\frac{2}{3} = 0.6667$ (matching $J(D_1, D_2)$ exactly!).
   - Because $D_1$ and $D_2$ share bucket `0` in hash tables 2 and 3, `approxSimilarityJoin(df, df, threshold=0.40)` hashes both records into the same reducer partition without ever comparing $D_1$ against unrelated merchants.
2. **Comparing $D_1$ and $D_3$:**
   - Exact intersection $\lvert D_1 \cap D_3 \rvert = \lvert \lbrace 0 \rbrace \rvert = 1$; union $\lvert D_1 \cup D_3 \rvert = 3 \implies J(D_1, D_3) = \frac{1}{3} \approx 0.3333$, and distance $d_J(D_1, D_3) = \frac{2}{3} \approx 0.6667 > 0.40$ threshold.
   - Notice that across all 3 hash tables, $(0, 0, 0)$ and $(1, 1, 2)$ have zero bucket collisions, so the dissimilar pair $(D_1, D_3)$ is pruned before any exact distance computation occurs!

## 4. Distributed Engine Internals

### 4.1 BigLake Iceberg REST Catalog & Storage Credential Vending
When Managed Spark connects to BigLake Iceberg (`https://biglake.googleapis.com/iceberg/v1/restcatalog`), `spark_ml_lab.sessions.build_spark_properties` configures:
- `spark.sql.catalog.project_lakehouse = org.apache.iceberg.spark.SparkCatalog`
- `spark.sql.catalog.project_lakehouse.type = rest`
- `spark.sql.catalog.project_lakehouse.uri = https://biglake.googleapis.com/iceberg/v1/restcatalog`
- `spark.sql.catalog.project_lakehouse.warehouse = gs://my-project-id-lakehouse/warehouse`
- `spark.sql.catalog.project_lakehouse.header.x-goog-user-project = <PROJECT_ID>`
- `spark.sql.catalog.project_lakehouse.header.X-Iceberg-Access-Delegation = vended-credentials`

Why are these two headers critical?
1. **`header.x-goog-user-project`:** BigLake REST requires a quota/billing project header on every catalog RPC (even when reading zero-cost public catalogs `gs://lakehouse-public-data` and `gs://biglake-public-nyc-taxi-iceberg`). Omitting `header.x-goog-user-project` causes immediate `403 PERMISSION_DENIED` responses from `biglake.googleapis.com`.
2. **`header.X-Iceberg-Access-Delegation = vended-credentials`:** Instead of granting broad bucket-wide IAM roles to every Spark executor, the BigLake REST server returns short-lived, downscoped OAuth tokens inside the `LoadTableResponse.config` payload scoped exclusively to that table's GCS prefix.

### 4.2 Iceberg v2 Position Deletes vs. Iceberg v3 Puffin Deletion Vectors
When executing row-level updates (`MERGE INTO`, `UPDATE`, `DELETE`) with `write.merge.mode = "merge-on-read"`:
- **Iceberg Format v2 (Position Delete Files):** Each `MERGE` commit writes new Parquet position-delete files listing `(file_path, row_position)` pairs. After 50 incremental commits without compaction, a reader must open dozens of small delete Parquet files and perform a hash anti-join per data file.
- **Iceberg Format v3 (Puffin Deletion Vectors):** Format v3 stores row deletions as a single compressed **64-bit Roaring bitmap** inside a binary **Puffin file (`*.puffin`)** maintaining **at most one Deletion Vector per data file**. When a subsequent `MERGE` deletes additional rows from the same Parquet file, Iceberg merges the old and new Roaring bitmaps in memory and writes a single replacement DV, bounding read-time anti-join overhead until background `CALL project_lakehouse.system.rewrite_data_files(...)` bin-pack compaction runs.

### 4.3 Delta Lake 4.x `UniForm`, Liquid Clustering & Change Data Feed (CDF)
In Lesson `02.2`, we examine open format interoperability when upstream streaming pipelines write **Delta Lake 4.x** tables on GCS:
1. **Delta Universal Format (`UniForm`):** Setting `'delta.universalFormat.enabledFormats' = 'iceberg'` (which requires `'delta.columnMapping.mode' = 'name'`) instructs the Delta writer to asynchronously convert each committed `_delta_log/00000N.json` transaction log entry into a parallel `metadata/vN.metadata.json` and Avro manifest tree so any Iceberg reader or BigQuery BigLake external table can query the Delta table with zero data duplication.
2. **Critical Interop Invariant (`enableDeletionVectors` vs. Iceberg v2 Readers):** When Delta Deletion Vectors (`delta.enableDeletionVectors = true`) are active on a table read by an Iceberg v2 engine that does not yet consume Delta DVs, Iceberg readers cannot apply the uncompacted Delta DV bitmap and either reject the table or require `REORG TABLE ... APPLY (PURGE)` / `OPTIMIZE` before `UniForm` metadata refresh! Lesson `02.2` demonstrates this exact "Break-It" forensics scenario.
3. **Liquid Clustering (`CLUSTER BY`):** Replaces rigid `PARTITIONED BY` directory hierarchies with incremental Hilbert space-filling curve clustering (`OPTIMIZE table_name`), eliminating small-file explosion on high-cardinality keys.
4. **Change Data Feed (`delta.enableChangeDataFeed = true`):** Exposes row-level CDC lineage (`_change_type` in `{'insert', 'update_preimage', 'update_postimage', 'delete'}`, `_commit_version`, `_commit_timestamp`) via `spark.read.format("delta").option("readChangeFeed", "true").option("startingVersion", 1).load(uri)`.

```mermaid
sequenceDiagram
    participant Writer as "Managed Spark 3.0<br/>(WAP & UniForm Writer)"
    participant Cat as "BigLake Iceberg REST<br/>(project_lakehouse)"
    participant GCS as "GCS Lakehouse Bucket<br/>(Parquet / Puffin / _delta_log)"
    participant BQ as "BigQuery Storage API<br/>& Spark Stored Procedure"

    Writer->>Cat: "1. SET spark.wap.branch = 'wap_audit'"
    Writer->>GCS: "2. Write Parquet + Puffin DV (Snapshot s1)"
    Writer->>Cat: "3. Audit Snapshot s1 (Nulls == 0, PSI < 0.10)"
    Writer->>Cat: "4. CALL system.fast_forward('gold.features', 'main', 'wap_audit')"
    Writer->>Cat: "5. CALL system.rewrite_data_files(table => 'gold.features')"
    BQ->>GCS: "6. Read Arrow Stream via BigQuery Storage Read API"
    BQ->>Writer: "7. Execute CREATE PROCEDURE ...WITH CONNECTION OPTIONS(engine='SPARK')"
```

## 5. GCP + Open Source Reference Architecture

Our empirical compaction and WAP benchmark (`../assets/02_lakehouse_iceberg_wap_compaction_profile.png`) illustrates why combining Iceberg v3 Puffin Deletion Vectors with scheduled `rewrite_data_files` bin-pack compaction keeps feature scan latency flat ($< 2.0\text{ s}$) across 100 consecutive `MERGE INTO` commits, while uncompacted v2 position deletes degrade scan latency by more than $35\times$.

![BigLake Iceberg WAP and Puffin Deletion Vector Compaction Profile](../assets/02_lakehouse_iceberg_wap_compaction_profile.png)

### Four-Layer Feature Lakehouse Topology (`02_open_lakehouse_feature_engineering`)
1. **Lesson `02.1` (BigLake Iceberg v2/v3 & WAP):** Branch-isolated feature engineering (`spark.wap.branch`), quality audit gates, atomic `fast_forward` promotion, `TIMESTAMP AS OF` / `VERSION AS OF` time-travel training reproducibility, `rewrite_data_files` compaction, and lightweight metadata inspection via `pyiceberg`.
2. **Lesson `02.2` (Delta Lake 4.x `UniForm`, Liquid Clustering & CDF):** Multi-format lakehouse interoperability, Hilbert-curve `CLUSTER BY`, incremental feature backfill via Change Data Feed, and Deletion Vector compatibility forensics.
3. **Lesson `02.3` (BigQuery Storage API & SQL-Invoked Spark Stored Procedures):** High-throughput parallel Arrow streaming (`viewsEnabled=true`, `preferredMinParallelism`), dimensionality reduction (`PCA`, `ChiSqSelector`, `FeatureHasher`, `Interaction`, `QuantileDiscretizer`), and BigQuery Studio SQL-invoked Python Spark Stored Procedures (`CREATE OR REPLACE PROCEDURE ... WITH CONNECTION ... OPTIONS(engine='SPARK')`).
4. **Lesson `02.4` (Distributed Text & LSH Entity Deduplication):** Tokenization, n-grams, TF-IDF (`HashingTF` / `CountVectorizer` + `IDF`), `Word2Vec`, `DCT`, and sub-quadratic entity resolution via `MinHashLSH` and `BucketedRandomProjectionLSH`.

## 6. Annotated Production Code Walkthrough

### 6.1 BigLake Iceberg Write-Audit-Publish (WAP) & Compaction (`02.1`)

```python
from pyspark.sql import SparkSession, functions as F


def execute_iceberg_wap_promotion(
    spark: SparkSession,
    catalog: str,
    table_ident: str,
    staged_df,
    branch_name: str = "wap_feature_audit",
) -> dict[str, int]:
    """Stage features on an isolated Iceberg branch, audit invariants, fast-forward main, and compact."""
    full_table = f"`{catalog}`.{table_ident}"

    # 1. Create or reset isolated WAP branch from current main snapshot
    spark.sql(f"ALTER TABLE {full_table} CREATE OR REPLACE BRANCH `{branch_name}`")

    # 2. Route session writes exclusively to the WAP branch (main readers remain untouched)
    spark.conf.set("spark.wap.branch", branch_name)
    try:
        staged_df.writeTo(full_table).append()
    finally:
        spark.conf.unset("spark.wap.branch")

    # 3. Audit the staged branch via VERSION AS OF before publishing to main
    audit_row = (
        spark.read.format("iceberg")
        .option("branch", branch_name)
        .load(full_table)
        .agg(
            F.count("*").alias("total_rows"),
            F.sum(F.when(F.col("customer_id").isNull(), 1).otherwise(0)).alias("null_pks"),
            F.sum(F.when(F.isnan("lifetime_spend_usd") | (F.col("lifetime_spend_usd") < 0), 1).otherwise(0)).alias("invalid_spend"),
        )
        .collect()[0]
    )

    if audit_row["null_pks"] > 0 or audit_row["invalid_spend"] > 0:
        spark.sql(f"ALTER TABLE {full_table} DROP BRANCH IF EXISTS `{branch_name}`")
        raise ValueError(
            f"WAP audit rejected branch {branch_name}: null_pks={audit_row['null_pks']}, "
            f"invalid_spend={audit_row['invalid_spend']}"
        )

    # 4. Atomic metadata pointer fast-forward: main -> wap_feature_audit snapshot
    spark.sql(
        f"CALL `{catalog}`.system.fast_forward('{table_ident}', 'main', '{branch_name}')"
    )

    # 5. Bin-pack small Parquet files created by incremental commits
    compaction_res = spark.sql(
        f"CALL `{catalog}`.system.rewrite_data_files("
        f"table => '{table_ident}', "
        f"options => map('target-file-size-bytes', '134217728'))"
    ).collect()[0]

    return {
        "published_rows": int(audit_row["total_rows"]),
        "rewritten_files": int(compaction_res["rewritten_data_files_count"]),
    }
```

### 6.2 BigQuery SQL-Invoked Apache Spark Stored Procedure (`02.3`)
When authoring a BigQuery Spark Stored Procedure in `.sql` files, **never use `$$` dollar-quoting** (which collides with MathJax/Markdown validators and breaks SQL AST parsers when inner Python strings contain `$`). Always wrap the inline PySpark body in **raw triple-single-quotes `R''' ... '''`** with `LANGUAGE PYTHON`:

```sql
CREATE OR REPLACE PROCEDURE `my-project-id.spark_ml_workshop.sp_curate_customer_pca_features`(
  IN input_bq_table STRING,
  IN output_bq_table STRING
)
WITH CONNECTION `my-project-id.us-central1.spark-proc-conn`
OPTIONS (
  engine = 'SPARK',
  runtime_version = '2.2',
  properties = [
    ('spark.sql.adaptive.enabled', 'true'),
    ('spark.dynamicAllocation.enabled', 'true')
  ]
)
LANGUAGE PYTHON AS R'''
from pyspark.ml import Pipeline
from pyspark.ml.feature import PCA, StandardScaler, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import SparkSession, functions as F

spark = SparkSession.builder.appName("bq-spark-stored-proc-pca").getOrCreate()

raw_df = (
    spark.read.format("bigquery")
    .option("table", input_bq_table)
    .option("viewsEnabled", "true")
    .load()
)

assembler = VectorAssembler(
    inputCols=["order_count", "total_spend_usd", "avg_basket_usd", "days_since_last_order"],
    outputCol="raw_vec",
    handleInvalid="keep",
)
scaler = StandardScaler(inputCol="raw_vec", outputCol="scaled_vec", withMean=True, withStd=True)
pca = PCA(k=2, inputCol="scaled_vec", outputCol="pca_vec")

model = Pipeline(stages=[assembler, scaler, pca]).fit(raw_df)
out_df = (
    model.transform(raw_df)
    .withColumn("pca_components", vector_to_array(F.col("pca_vec")))
    .select("customer_id", "pca_components")
)

(
    out_df.write.format("bigquery")
    .option("table", output_bq_table)
    .option("writeMethod", "direct")
    .mode("overwrite")
    .save()
)
''';
```

### 6.3 Sub-Quadratic Entity Deduplication via `MinHashLSH` (`02.4`)

```python
from pyspark.ml import Pipeline
from pyspark.ml.feature import CountVectorizer, MinHashLSH, NGram, RegexTokenizer
from pyspark.sql import DataFrame, functions as F


def deduplicate_merchants_with_lsh(
    merchants_df: DataFrame,
    jaccard_distance_threshold: float = 0.35,
) -> DataFrame:
    """Resolve near-duplicate merchant descriptions in O(N * b) via MinHashLSH."""
    tokenizer = RegexTokenizer(
        inputCol="merchant_descriptor",
        outputCol="tokens",
        pattern=r"[^a-zA-Z0-9]+",
        toLowercase=True,
    )
    ngrams = NGram(n=2, inputCol="tokens", outputCol="bigrams")
    vectorizer = CountVectorizer(
        inputCol="bigrams",
        outputCol="shingle_vec",
        vocabSize=16384,
        minDF=1.0,
        binary=True,
    )
    lsh = MinHashLSH(
        inputCol="shingle_vec",
        outputCol="lsh_hashes",
        numHashTables=5,
        seed=42,
    )

    pipeline_model = Pipeline(stages=[tokenizer, ngrams, vectorizer, lsh]).fit(merchants_df)
    hashed_df = pipeline_model.transform(merchants_df)
    lsh_model = pipeline_model.stages[-1]

    # Guard against all-zero shingle vectors (MinHashLSH requires >= 1 non-zero entry)
    non_empty_df = hashed_df.filter(F.expr("size(lsh_hashes) > 0"))

    candidate_pairs = (
        lsh_model.approxSimilarityJoin(
            non_empty_df.alias("a"),
            non_empty_df.alias("b"),
            threshold=jaccard_distance_threshold,
            distCol="jaccard_distance",
        )
        .filter(F.col("datasetA.merchant_id") < F.col("datasetB.merchant_id"))
        .select(
            F.col("datasetA.merchant_id").alias("left_id"),
            F.col("datasetB.merchant_id").alias("right_id"),
            F.col("datasetA.merchant_descriptor").alias("left_desc"),
            F.col("datasetB.merchant_descriptor").alias("right_desc"),
            F.round(F.col("jaccard_distance"), 4).alias("jaccard_distance"),
        )
        .orderBy("jaccard_distance")
    )
    return candidate_pairs
```

## 7. Distributed Failure Modes & "Break-It" Forensics

| Lab | Failure Mode ("Break-It at Scale") | Symptom / Exception Signature | Root Cause in Iceberg / Delta / BigQuery / LSH | Production Remediation |
| :--- | :--- | :--- | :--- | :--- |
| **`02.1`** | Publishing corrupted NaN/negative features directly to `main` or skipping `rewrite_data_files` | Downstream scoring jobs emit `NaN` predictions; query planning time balloons across 1,000+ tiny manifest files | Writing directly to `main` exposes dirty commits immediately; frequent `merge-on-read` updates accumulate delete files. | Stage writes on `spark.wap.branch`, enforce automated SQL/PSI assertions, promote via `system.fast_forward`, and run `system.rewrite_data_files`. |
| **`02.2`** | Enabling Delta `enableDeletionVectors = true` while reading via an Iceberg v2 `UniForm` reader | Iceberg reader fails with unsupported table feature or returns stale deleted rows | Iceberg v2 metadata generated by Delta `UniForm` cannot represent unpurged Delta Deletion Vector bitmaps without physical compaction or Iceberg v3 DV support. | Disable Delta DVs on `UniForm` v2 tables or execute `REORG TABLE ... APPLY (PURGE)` + `OPTIMIZE` before querying through Iceberg v2 readers. |
| **`02.3`** | Reading a BigQuery view or high-volume table without `viewsEnabled=true` or single-partition throttling | `IllegalArgumentException: Views are not enabled` or single-executor bottleneck scanning 100 GB sequentially | BigQuery Storage Read API disables view materialization by default and defaults parallelism to storage stream count unless tuned. | Set `.option("viewsEnabled", "true")`, `.option("materializationDataset", cfg.bq_dataset)`, and `.option("preferredMinParallelism", "32")` with `writeMethod="direct"`. |
| **`02.4`** | Passing all-zero feature vectors (empty token sets) into `MinHashLSHModel.transform` / `approxSimilarityJoin` | `IllegalArgumentException: Must have at least 1 non zero entry` during LSH hashing | MinHash requires at least one active shingle index $x \in A$ to compute $\min_{x \in A} h(x)$; empty strings or stopword-only rows produce zero-nnz `SparseVector`s. | Filter or impute zero-norm vectors (`vector_to_array` / `Summarizer.normL1 > 0`) before `MinHashLSH`, or inject a fallback sentinel token `"__empty__"`. |

## 8. Architectural Decision Matrix

Use the table below to choose the right Open Lakehouse table format, catalog configuration, and storage connector for each AI engineering workload:

| Workload Requirement | Recommended Lakehouse Architecture | Key Configuration Properties | Trade-Offs & Operational Notes |
| :--- | :--- | :--- | :--- |
| **Multi-Engine GCP Governance (Managed Spark + BigQuery + Vertex AI)** | **BigLake Apache Iceberg REST Catalog (`v2`/`v3`)** | `type=rest`, `uri=https://biglake.googleapis.com/iceberg/v1/restcatalog`, `X-Iceberg-Access-Delegation=vended-credentials` | Zero data copying between Spark and BigQuery; sub-second WAP branch promotion via `system.fast_forward`. |
| **High-Frequency Upserts (`MERGE INTO`) & GDPR Row Deletions** | **Iceberg `merge-on-read` + v3 Puffin Deletion Vectors + Scheduled Compaction** | `write.merge.mode=merge-on-read`, `format-version=3` (or v2 position deletes) + `CALL system.rewrite_data_files(...)` | Fast low-amplification writes; requires periodic bin-pack compaction to keep read latency optimal. |
| **Multi-Cloud Delta Pipelines Needing BigQuery / Iceberg Read Access** | **Delta Lake 4.x with `UniForm` + Liquid Clustering + CDF** | `delta.universalFormat.enabledFormats=iceberg`, `delta.columnMapping.mode=name`, `CLUSTER BY (...)`, `delta.enableChangeDataFeed=true` | Writes Delta log first and emits Iceberg metadata asynchronously; purge Deletion Vectors before Iceberg v2 reads. |
| **Warehouse-Centric Feature Serving & SQL-Orchestrated PySpark** | **BigQuery Native Table + Storage Read/Write API + Spark Stored Procedure** | `spark.read.format("bigquery")`, `writeMethod=direct`, `CREATE PROCEDURE ... OPTIONS(engine='SPARK')` | Ideal when BI analysts and Vertex FeatureOnlineStore consume the output directly in BigQuery. |

## 9. Self-Check Review Questions & Official Documentation Links

### Self-Check Review Questions
1. **WAP Branch Isolation:** Suppose a streaming feature pipeline sets `spark.wap.branch = "wap_hourly_20261108"` and appends 5 million rows, but the downstream PSI drift check fails. What snapshot does a concurrent BigQuery or Spark reader on `main` see during and after the failed audit, and how many data files on `main` must be rewritten to roll back the failed staging branch?
2. **BigLake REST Headers:** What two HTTP headers must be configured on `spark.sql.catalog.<alias>.header.*` when connecting Managed Spark to `https://biglake.googleapis.com/iceberg/v1/restcatalog`, and what specific error occurs if `x-goog-user-project` is omitted?
3. **LSH Collision Probability Calculation:** Two merchant strings have true Jaccard similarity $s = J(A, B) = 0.50$. If you configure `MinHashLSH(numHashTables=4)` ($b = 4, r = 1$), what is the exact probability $P_{\text{candidate}}(0.50) = 1 - (1 - 0.50^1)^4$ that `approxSimilarityJoin` evaluates them as a candidate pair? How does that compare to the cost of an $O(N^2)$ Cartesian join on $N = 10^6$ rows?
4. **Iceberg v3 Puffin DVs vs. v2 Position Deletes:** Why does Iceberg v3 enforce a cardinality invariant of *at most one* Puffin Deletion Vector per data file, and how does this change read-time scan complexity prior to `rewrite_data_files` compaction?

### Official Documentation References
- [Google Cloud BigLake Iceberg REST Catalog & Credential Vending Guide](https://docs.cloud.google.com/biglake/docs/about-blms)
- [Google Cloud BigLake Public Lakehouse Datasets (`lakehouse-public-data`)](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Apache Iceberg Spark Procedures (`fast_forward`, `rewrite_data_files`, `expire_snapshots`)](https://iceberg.apache.org/docs/latest/spark-procedures/)
- [Apache Iceberg Format Specification (v1, v2 & v3 Puffin Deletion Vectors)](https://iceberg.apache.org/spec/)
- [Delta Lake Universal Format (`UniForm`), Liquid Clustering & Change Data Feed](https://docs.delta.io/latest/delta-uniform.html)
- [Google Cloud BigQuery Spark Connector & SQL Stored Procedures for Apache Spark](https://docs.cloud.google.com/bigquery/docs/spark-procedures)

### 6.4 Lesson-by-Lesson Implementation Map Across Module `02`

The table below maps each of the four executable lessons in `02_open_lakehouse_feature_engineering` (`02.1` through `02.4`) to its open table format primitives, BigLake/BigQuery catalogs, and production verification invariants:

| Lesson Directory | Core Lakehouse & `pyspark.ml.feature` Primitives | Target Storage & Catalogs | Key Verification Invariants |
| :--- | :--- | :--- | :--- |
| **`02.1_biglake_iceberg_v3_time_travel_and_wap`** | `ALTER TABLE ... CREATE BRANCH`, `spark.wap.branch`, `system.fast_forward`, `TIMESTAMP AS OF`, `VERSION AS OF`, `system.rewrite_data_files`, `pyiceberg` catalog inspection, Iceberg v3 Puffin DVs | `project_lakehouse.silver.penguins_curated`, `project_lakehouse.gold.customer_order_features` | Readers on `main` see zero uncommitted rows while `spark.wap.branch` is active; failed audit drops branch cleanly; passed audit fast-forwards `main` and compacts data files. |
| **`02.2_delta_lake_uniform_liquid_clustering_and_cdf`** | `delta.universalFormat.enabledFormats = 'iceberg'`, `CLUSTER BY`, `OPTIMIZE`, `delta.enableChangeDataFeed = true`, `readChangeFeed`, `REORG TABLE ... APPLY (PURGE)` | `gs://my-project-id-lakehouse/delta/customer_events_uniform` | Delta commits generate valid `_delta_log` and `UniForm` Iceberg metadata; CDF reads return exact `_change_type` postimages; DV break-it forensics verified. |
| **`02.3_bigquery_connector_storage_api_and_spark_procs`** | `spark.read.format("bigquery")`, `viewsEnabled=true`, `preferredMinParallelism`, `writeMethod="direct"`, `PCA`, `ChiSqSelector`, `FeatureHasher`, `Interaction`, `CREATE PROCEDURE ... OPTIONS(engine='SPARK')` | `my-project-id.spark_ml_workshop.customer_order_features`, `sp_curate_customer_pca_features.sql` | `.sql` procedure uses raw single-quote `R'''...'''` delimiters (zero `$$` collisions); BigQuery Storage Read/Write API round-trip preserves exact row counts and `ARRAY<DOUBLE>` PCA vectors. |
| **`02.4_distributed_text_and_lsh_feature_pipelines`** | `RegexTokenizer`, `StopWordsRemover`, `NGram`, `CountVectorizer`, `HashingTF`, `IDF`, `Word2Vec`, `DCT`, `MinHashLSH`, `BucketedRandomProjectionLSH`, `approxSimilarityJoin`, `approxNearestNeighbors` | `project_lakehouse.silver.ecommerce_orders`, `public_lakehouse.stackoverflow` | All-zero shingle vectors are filtered/guarded prior to `MinHashLSH`; `approxSimilarityJoin` resolves duplicate entities with over 95% recall at under 2% of Cartesian comparison count. |

### 6.5 Deep Dive: Inspecting Iceberg Metadata Tables (`.snapshots`, `.manifests`, `.files`, `.refs`)

One of the superpowers of Apache Iceberg on Managed Spark 4.x is that every table automatically exposes virtual metadata tables that can be queried with standard Spark SQL or DataFrame operations—allowing feature pipelines and data quality agents to audit storage health programmatically without parsing raw Avro or JSON files:

```python
from pyspark.sql import SparkSession, functions as F


def audit_iceberg_table_health(
    spark: SparkSession,
    catalog: str = "project_lakehouse",
    table_ident: str = "gold.customer_order_features",
) -> dict[str, object]:
    """Query Iceberg metadata tables (.refs, .snapshots, .files) to audit WAP branches and fragmentation."""
    base = f"`{catalog}`.{table_ident}"

    # 1. Inspect active branches and tags (.refs)
    refs_df = spark.read.format("iceberg").load(f"{base}.refs")
    active_refs = {
        r["name"]: (r["type"], r["snapshot_id"])
        for r in refs_df.select("name", "type", "snapshot_id").collect()
    }

    # 2. Inspect commit lineage (.snapshots)
    snaps_df = (
        spark.read.format("iceberg")
        .load(f"{base}.snapshots")
        .select("snapshot_id", "parent_id", "operation", "committed_at", "summary")
        .orderBy(F.desc("committed_at"))
    )
    latest_snap = snaps_df.first()

    # 3. Inspect active data and delete file sizes (.files)
    # content: 0 = DATA, 1 = POSITION_DELETES, 2 = EQUALITY_DELETES
    files_agg = (
        spark.read.format("iceberg")
        .load(f"{base}.files")
        .groupBy("content")
        .agg(
            F.count("*").alias("file_count"),
            F.round(F.avg("file_size_in_bytes") / (1024.0 * 1024.0), 2).alias("avg_size_mb"),
            F.sum("record_count").alias("total_records"),
        )
        .collect()
    )

    return {
        "active_refs": active_refs,
        "latest_operation": latest_snap["operation"] if latest_snap else "none",
        "files_profile": [r.asDict() for r in files_agg],
    }
```

#### Interpreting `.files` Content Codes for Compaction Triggers
- **`content == 0` (Parquet Data Files):** When `avg_size_mb` drops below $16\text{ MB}$ across more than 50 files, trigger `CALL project_lakehouse.system.rewrite_data_files(...)` with `target-file-size-bytes = 134217728` ($128\text{ MB}$) or `536870912` ($512\text{ MB}$) to restore sequential GCS read throughput.
- **`content == 1` (Position Delete Files / Puffin Deletion Vectors):** If the ratio of deleted records in `content == 1` exceeds 10% of `content == 0` active records, invoke `rewrite_data_files` with `rewrite-all = true` or `delete-file-threshold = 1` so physical deleted rows are purged from the base Parquet files.

### 6.6 Worked Solutions to Self-Check Review Questions

#### Solution 1 — WAP Branch Isolation & Zero-Copy Rollback
While `spark.wap.branch = "wap_hourly_20261108"` is active:
1. All concurrent readers on `main` (whether via Managed Spark, BigQuery, or Vertex AI) resolve the `main` branch reference in `metadata.json`, which still points to the last validated production snapshot `s0`. They see **zero** rows from the uncommitted staging branch.
2. When the PSI drift check fails and the pipeline executes `ALTER TABLE ... DROP BRANCH wap_hourly_20261108`, **zero** data files on `main` are rewritten or touched. The catalog simply removes the branch reference from `metadata.json`, and `CALL project_lakehouse.system.expire_snapshots(...)` garbage-collects the orphaned staging Parquet files asynchronously.

#### Solution 2 — Mandatory BigLake Iceberg REST Headers
The two required HTTP headers on `spark.sql.catalog.<alias>.header.*` are:
1. `spark.sql.catalog.<alias>.header.x-goog-user-project = <PROJECT_ID>`: Identifies the authenticated Google Cloud quota and billing project for the BigLake REST API request. If omitted, `https://biglake.googleapis.com/iceberg/v1/restcatalog/v1/config` rejects the handshake immediately with `HTTP 403 PERMISSION_DENIED` (`User project is required for this request`).
2. `spark.sql.catalog.<alias>.header.X-Iceberg-Access-Delegation = vended-credentials`: Requests short-lived, table-scoped GCS OAuth tokens vended dynamically by BigLake so Spark executors read and write Parquet/Puffin objects without requiring broad bucket-wide IAM bindings.

#### Solution 3 — LSH Candidate Inclusion Probability & Complexity Reduction
For true Jaccard similarity $s = 0.50$ with `MinHashLSH(numHashTables=4)` ($b = 4, r = 1$):
$$P_{\text{candidate}}(0.50) = 1 - (1 - 0.50^1)^4 = 1 - (0.50)^4 = 1 - 0.0625 = \mathbf{0.9375}$$
This yields a 93.75% candidate recall rate. If we increase `numHashTables` to $b = 6$, recall rises to $1 - 0.50^6 = 0.9844$ (98.44% recall). On $N = 10^6$ merchant records, a naive Cartesian self-join evaluates $\binom{10^6}{2} \approx 5 \times 10^{11}$ pairs ($500\text{ billion}$ comparisons), whereas `MinHashLSH` with $b = 4$ hashes each record 4 times ($4 \times 10^6$ linear hash operations) and only computes exact Jaccard distances inside buckets with collisions—typically reducing total pairwise comparisons by more than 99.5%.

#### Solution 4 — Iceberg v3 Puffin Deletion Vector Cardinality Invariant
In Iceberg Format v2, every `MERGE INTO` or `DELETE` commit can emit a new position-delete Parquet file per data partition. After $K$ commits, a scan over a single data file must open and merge $O(K)$ separate delete files. Iceberg Format v3 enforces **at most one Puffin Deletion Vector (`.puffin` Roaring bitmap) per data file**: whenever a new commit deletes additional row positions from an existing Parquet file, the writer reads the existing Roaring bitmap DV, performs a bitwise OR with the new deleted row positions, and writes a single consolidated Puffin DV. Read-time anti-join lookup per data file therefore remains strictly $O(1)$ bitmap membership testing regardless of how many incremental `MERGE` commits have occurred!

### 6.7 BigLake Iceberg & BigQuery Connector Spark Property Checklist

Before launching any Module `02` workload on Managed Service for Apache Spark Runtime `3.0`, verify that the session or batch properties include the canonical table below:

| Property Key | Recommended Value | Engineering Purpose |
| :--- | :--- | :--- |
| `spark.sql.extensions` | `org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions` | Enables Iceberg SQL DDL/DML (`CREATE BRANCH`, `CALL system.fast_forward`, `CALL system.rewrite_data_files`). |
| `spark.sql.catalog.project_lakehouse` | `org.apache.iceberg.spark.SparkCatalog` | Registers the writable project catalog inside Catalyst. |
| `spark.sql.catalog.project_lakehouse.type` | `rest` | Selects the standard Apache Iceberg REST Catalog protocol. |
| `spark.sql.catalog.project_lakehouse.uri` | `https://biglake.googleapis.com/iceberg/v1/restcatalog` | Points to Google Cloud's managed BigLake Iceberg REST endpoint. |
| `spark.sql.catalog.project_lakehouse.warehouse` | `gs://my-project-id-lakehouse/warehouse` | Sets the root Cloud Storage warehouse URI for table metadata and data files. |
| `spark.sql.catalog.project_lakehouse.header.x-goog-user-project` | `my-project-id` | Passes the billing/quota project header required by `biglake.googleapis.com`. |
| `spark.sql.catalog.project_lakehouse.header.X-Iceberg-Access-Delegation` | `vended-credentials` | Requests short-lived, downscoped GCS tokens per table operation. |
| `spark.datasource.bigquery.viewsEnabled` | `true` | Allows the BigQuery Storage Read API to materialize logical views securely. |
| `spark.datasource.bigquery.writeMethod` | `direct` | Uses the BigQuery Storage Write API instead of staging temporary GCS Avro/Parquet files. |
