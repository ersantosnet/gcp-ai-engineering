# Lesson 03.2 — Adaptive Query Execution (AQE), Skew Join Mitigation, Iceberg SPJ & Deterministic Key Salting

> **Module 03 · Lightning Engine, Native Query Execution, AQE Skew Mitigation & Axion/DWS FinOps**
> **Cloud Runtime:** Managed Service for Apache Spark Runtime `3.0` (`ManagedSparkSession` over Spark Connect gRPC)
> **Lakehouse Assets:** `` `project_lakehouse`.silver.nyc_taxi_sample ``, `` `nyc_taxi_iceberg`.public_data.nyc_taxicab ``, and `` `project_lakehouse`.silver.ecommerce_orders ``

## 1. Learning Objectives

By the end of this lesson, you will be able to:
1. Configure **Adaptive Query Execution (AQE)** (`spark.sql.adaptive.enabled=true`) to coalesce post-shuffle partitions (`coalescePartitions`), convert mid-plan sort-merge joins into broadcast hash joins (`autoBroadcastJoinThreshold`), and split straggler skew partitions dynamically (`spark.sql.adaptive.skewJoin.enabled=true`).
2. Eliminate full-table network shuffles across co-partitioned BigLake Iceberg tables using **Apache Iceberg Storage-Partitioned Joins (SPJ)** (`spark.sql.sources.v2.bucketing.enabled=true`, `spark.sql.sources.v2.bucketing.pushPartValues.enabled=true`).
3. Implement **Deterministic $N$-Bucket Key Salting** (`salt_bucket = F.pmod(F.hash(key), F.lit(N))`) for extreme Zipfian skew (such as Manhattan pickup zone `PULocationID = 237` in NYC Taxi trips) where pre-join `GROUP BY` or multi-way skewed joins exceed single-executor memory.
4. Apply explicit `F.broadcast()` hints to small lookup dimensions and diagnose why disabling broadcast joins (`autoBroadcastJoinThreshold = -1`) without skew mitigation triggers straggler spill-to-disk bottlenecks.

## 2. End-to-End Architecture: Four-Tier Shuffle & Skew Elimination Funnel

The diagram below shows the four complementary mechanisms Spark 4.x uses to prevent Zipfian keys from stalling distributed feature pipelines:

```mermaid
flowchart TB
    subgraph Input["Skewed Lakehouse Tables (Zipfian Key Distribution: PULocationID=237)"]
        Fact["Large Fact Table<br/>project_lakehouse.silver.nyc_taxi_sample"]
        Dim["Zone / Tariff Lookup Table<br/>or Co-Bucketed Iceberg Dimension"]
    end

    subgraph Tier1["Tier 1 — Explicit Broadcast Hash Join (F.broadcast)"]
        BHJ["Dim <= autoBroadcastJoinThreshold (or F.broadcast)<br/>Zero Fact-Side Shuffle"]
    end

    subgraph Tier2["Tier 2 — Iceberg Storage-Partitioned Join (SPJ)"]
        SPJ["spark.sql.sources.v2.bucketing.enabled=true<br/>pushPartValues.enabled=true<br/>Co-Located Bucket Scans (Zero Shuffle Exchange)"]
    end

    subgraph Tier3["Tier 3 — Runtime AQE Skew Join Splitting"]
        AQE["spark.sql.adaptive.skewJoin.enabled=true<br/>Splits Straggler Partitions > max(Threshold, Factor * Median)<br/>& Replicates Matching Right-Side Sub-Partitions"]
    end

    subgraph Tier4["Tier 4 — Deterministic N-Bucket Key Salting"]
        Salt["Fact: salt = pmod(hash(row_id), N)<br/>Dim: explode(sequence(0, N - 1)) as salt<br/>Join & Two-Stage Salted GroupBy Rollup"]
    end

    Fact --> Tier1
    Dim --> Tier1
    Tier1 -->|"Dim too large to broadcast"| Tier2
    Tier2 -->|"Tables not co-bucketed"| Tier3
    Tier3 -->|"Extreme pre-agg or multi-key skew"| Tier4
```

## 🧠 Intuition First

### AQE Partition Coalescing & Skew-Join Splitting
- **What it does:** Pauses at each shuffle boundary, inspects actual map-output byte counts, merges tiny partitions, and splits oversized join stragglers across parallel tasks while replicating the matching probe partition.
- **Why you care:** A single skewed pickup zone can stall 199 idle executors while spilling gigabytes to disk, whereas tiny post-filter shuffle partitions waste scheduler RPCs and write small Parquet files.
- **Knob to turn:** Know how four distinct Spark 4.x partition and skew knobs interact:
  1. **`spark.sql.adaptive.coalescePartitions.parallelismFirst` defaults to `true`:** By default, Spark favors cluster parallelism (`minPartitionSize = 1 MB`) and **overrides `spark.sql.adaptive.advisoryPartitionSizeInBytes` (`64 MB`)** during coalescing unless you explicitly set `spark.sql.adaptive.coalescePartitions.parallelismFirst=false`.
  2. **File scan vs. post-shuffle advisory size:** `spark.sql.files.maxPartitionBytes` (`128 MB` default) sizes initial **file-scan** splits before any shuffle, whereas `spark.sql.adaptive.advisoryPartitionSizeInBytes` (`64 MB` default) governs post-shuffle coalescing (when `parallelismFirst=false`) and sets the floor for skew-join splits.
  3. **Dual skew-join gate:** AQE flags a join partition as skewed only when it exceeds **both** `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes` (`256 MB` default) **and** `spark.sql.adaptive.skewJoin.skewedPartitionFactor` (`5.0` default) times the median, then splits it toward `max(advisoryPartitionSizeInBytes, mean(non_skewed_partitions))` along map-output block boundaries.
  4. **Optional accurate map-status tracking:** `spark.shuffle.accurateBlockSkewedFactor` defaults to **`-1.0`** (off; note the **`spark.shuffle.*`** namespace, **not** `spark.sql.adaptive.*`). Setting it equal to `skewedPartitionFactor` records exact byte sizes for large shuffle blocks instead of lossy compressed map-status estimates.
- **Formula:**
  $$\text{IsSkewed}(B_i) \iff B_i > \max\left(B_{\text{threshold}}, \gamma \cdot \operatorname{median}(B)\right)$$
- **Python intuition:**
  ```python
  skew_cutoff = max(threshold_mb, skew_factor * float(np.median(part_mb)))
  non_skewed = [b for b in part_mb if b <= skew_cutoff]
  split_target_mb = max(advisory_mb, float(np.mean(non_skewed)))  # OptimizeSkewedJoin targetSize
  approx_tasks = math.ceil(max(part_mb) / split_target_mb)       # approximate (block-aligned)
  ```
- **Worked example:** For shuffle partitions `[10, 14, 15, 18, 450] MB` with a tuned `64 MB` floor and `5.0x` factor, median is `15 MB`, `skew_cutoff = max(64, 75) = 75 MB`, non-skewed mean is `14.25 MB`, `split_target_mb = max(64, 14.25) = 64 MB`, and the `450 MB` straggler splits into roughly `7`–`8` parallel tasks along map-output block boundaries.
- **Go deeper:** [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Folder 00 README](../../../../learning/00-math-for-ai/README.md)

### Deterministic N-Bucket Key Salting & Two-Stage Rollup
- **What it does:** Appends a deterministic `0 .. N-1` bucket ID to hot keys so pre-join `GROUP BY` reductions and extreme Zipfian joins spread evenly across `N` reducers.
- **Why you care:** AQE `skewJoin` only splits **join** consumers after map blocks are written; a heavy single-key `GROUP BY PULocationID` still funnels every Manhattan zone `237` trip into one reducer unless salted before the shuffle.
- **Knob to turn:** `num_salt_buckets` (`N >= 2`, e.g. `8`), chosen so replicating the lookup dimension `N` times (`N * dim_bytes`) stays within `spark.sql.autoBroadcastJoinThreshold` (`32 MiB`).
- **Python intuition:**
  ```python
  salted = fact_df.withColumn("salt_bucket", F.pmod(F.hash(F.monotonically_increasing_id()), F.lit(N)))
  partial = salted.groupBy("PULocationID", "salt_bucket").agg(F.sum("total_amount").alias("part_rev"))
  exact_rollup = partial.groupBy("PULocationID").agg(F.sum("part_rev").alias("total_revenue"))
  ```
- **Go deeper:** [Distributed aggregation and parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

## 4. Apache Iceberg Storage-Partitioned Joins (SPJ)

When two BigLake Iceberg tables share a compatible partition transform (such as `bucket(16, user_id)` or `day(pickup_ts)`), Spark 4.x can bypass the `Exchange hashpartitioning` shuffle completely via **Storage-Partitioned Joins (SPJ)**:

| Spark SQL Configuration Property | Recommended Value | Purpose in BigLake Iceberg SPJ |
| :--- | :--- | :--- |
| `spark.sql.sources.v2.bucketing.enabled` | `true` | Enables DataSourceV2 storage-partitioned scan alignment |
| `spark.sql.sources.v2.bucketing.pushPartValues.enabled` | `true` | Pushes partition key values across sides when bucket counts or missing buckets differ |
| `spark.sql.requireAllClusterKeysForCoPartition` | `false` | Allows SPJ when join predicates cover a superset of the table partition keys |
| `spark.sql.sources.v2.bucketing.partiallyClusteredDistribution.enabled` | `true` | Splits oversized storage buckets on one side without shuffling the entire table |

## 5. Deterministic $N$-Bucket Key Salting for Extreme Zipfian Skew

Why do we still need **deterministic key salting** when AQE `skewJoin` exists?
1. AQE `skewJoin` only splits skewed **join** stages; it cannot split a skewed single-key `GROUP BY` reduction or window function before the shuffle write occurs.
2. When a hot key (such as `PULocationID = 237` representing Upper East Side South in Manhattan) accounts for more than 15% of all rows, salting distributes the hot key uniformly across $N$ composite buckets `(key, salt_bucket)`:

### 5.1 Salted Fact-to-Dimension Join
- **Fact Table (`fact_df`):** Assign each row a deterministic bucket in `0 .. N - 1` via `F.pmod(F.hash(F.monotonically_increasing_id()), F.lit(N))`.
- **Dimension Table (`dim_df`):** Replicate lookup keys across all `N` buckets via `F.explode(F.sequence(F.lit(0), F.lit(N - 1)))` and join on `["PULocationID", "salt_bucket"]` with `F.broadcast()`.

### 5.2 Two-Stage Salted Aggregation
To compute an exact count or sum over a hot key `k` without overloading one reducer:
1. **Stage 1 (Partial Salted Rollup):** Run `groupBy("PULocationID", "salt_bucket")` so `N` parallel tasks compute partial counts and sums.
2. **Stage 2 (Final Unsalted Rollup):** Run `groupBy("PULocationID")` over the `N`-times smaller partial summary to recover exact totals.

## 6. Official Documentation References

- [Apache Spark 4.x SQL Performance Tuning — Adaptive Query Execution (AQE)](https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution)
- [Apache Spark 4.x Optimizing Skew Join in AQE](https://spark.apache.org/docs/latest/sql-performance-tuning.html#optimizing-skew-join)
- [Apache Iceberg Spark Queries & Storage-Partitioned Joins](https://iceberg.apache.org/docs/latest/spark-configuration/)
- [Google Cloud Managed Service for Apache Spark Tuning Guide](https://docs.cloud.google.com/dataproc-serverless/docs/guides/properties)

## 7. Lesson Artifacts & Execution Commands

| Artifact | Purpose | Verification / Execution Command |
| :--- | :--- | :--- |
| [`03.2_aqe_skew_mitigation_and_shuffle_tuning.ipynb`](03.2_aqe_skew_mitigation_and_shuffle_tuning.ipynb) | 5-badge, 8-stage interactive cloud notebook with Stage 5 Unmitigated Straggler Skew Break-It and sanitized outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio |
| [`demo.py`](demo.py) | Standalone Cloud PySpark CLI script (AQE `coalescePartitions`/`skewJoin`, Iceberg SPJ properties, $N$-bucket key salting, `F.broadcast`) | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.2_aqe_skew_mitigation_and_shuffle_tuning/demo.py --dry-run` |
| [`exercise.py`](exercise.py) | Learner `TODO` scaffold for AQE skew config, deterministic salting, and broadcast joins | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.2_aqe_skew_mitigation_and_shuffle_tuning/exercise.py` |
| [`solution.py`](solution.py) | Complete reference solution for `exercise.py` | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/03_lightning_engine_and_acceleration/03.2_aqe_skew_mitigation_and_shuffle_tuning/solution.py --dry-run` |

## 8. Selecting the Optimal Skew & Shuffle Mitigation Strategy

Not every join or aggregation requires explicit $N$-bucket salting. Use the decision table below to select the lowest-complexity technique that eliminates straggler tasks:

| Workload Pattern | Dimension / Right-Table Size | Skew Ratio ($\max / \text{median}$) | Recommended Primary Strategy | Secondary / Fallback Strategy |
| :--- | :--- | :---: | :--- | :--- |
| **Fact $\bowtie$ Small Dimension** | $\le 32\text{ MiB}$ | Any ($1\times$ to $100\times$) | Explicit `F.broadcast(dim_df)` (`BroadcastHashJoinExec`, zero fact shuffle) | Increase `spark.sql.autoBroadcastJoinThreshold` up to `64MB` if driver/executor memory permits |
| **Fact $\bowtie$ Co-Bucketed Iceberg Table** | $> 100\text{ MiB}$ | Moderate ($\le 5\times$) | Iceberg **Storage-Partitioned Join (SPJ)** (`v2.bucketing.enabled=true`, `pushPartValues.enabled=true`) | Pair with `partiallyClusteredDistribution.enabled=true` to split oversized buckets |
| **Fact $\bowtie$ Arbitrary Large Table** | $> 100\text{ MiB}$ | Moderate to High ($3\times$ to $12\times$) | **AQE Skew Join** (`adaptive.skewJoin.enabled=true`, `skewedPartitionFactor=3.0`) | Tune `skewedPartitionThresholdInBytes` down to `16MB`–`32MB` for medium datasets |
| **Heavy Single-Key `GROUP BY` or Extreme Hot-Key Join** | Any | Extreme ($> 12\times$) | **Deterministic $N$-Bucket Key Salting** (`F.pmod(F.hash(...), N)`) + Two-Stage Rollup |Selective hot-key salting (salt only top-$K$ heavy-hitter keys identified via `approx_count_distinct` / frequent items) |

## 9. Stage 5 Break-It Playbook & Physical Plan Inspection

### 9.1 Diagnosing Unmitigated Straggler Skew in Spark UI
When `spark.sql.autoBroadcastJoinThreshold = -1` and `spark.sql.adaptive.skewJoin.enabled = false` on a Zipfian key distribution (`PULocationID = 237` with $13.97\times$ max-to-median skew):
1. **Task Duration Distribution:** 95th percentile task duration is $< 1.5\text{ s}$, while the maximum task duration (the single reducer assigned `hash(237) mod P`) is $10\times$–$15\times$ longer.
2. **Shuffle Spill (Memory & Disk):** The straggler task exceeds its execution memory share inside `ExternalAppendOnlyMap` or `UnsafeExternalSorter`, spilling gigabytes to scratch disk.
3. **Fail-Fast Salting Guardrail:** In `demo.py` and `solution.py`, `apply_deterministic_key_salting` enforces `num_salt_buckets >= 2` (raising `ValueError: num_salt_buckets must be >= 2` if `num_salt_buckets <= 1`) so callers never incur dimension-expansion overhead without actually splitting the hot key.

### 9.2 Verifying AQE & SPJ in `df.explain("formatted")`
When inspecting physical plans on Managed Spark Runtime `3.0`:
- **`AdaptiveSparkPlan isFinalPlan=true`:** Confirms AQE runtime re-optimization executed after shuffle map stages completed.
- **`AQEShuffleRead coalesced` / `skewed`:** Confirms AQE merged small partitions and split skewed partitions exceeding `3.0 * median`.
- **`BatchScan ... (Storage-Partitioned)` without `Exchange`:** Confirms DataSourceV2 Iceberg SPJ eliminated the shuffle exchange across co-bucketed tables.

### 9.3 Sizing the Salt Factor `N` Without Exploding the Dimension Table
When salting a join between `fact_df` and `dim_df`:
- Replicating `dim_df` across `N` salt buckets scales its memory footprint linearly (`salted_dim_bytes = N * dim_bytes`), so keep `N * dim_bytes <= spark.sql.autoBroadcastJoinThreshold` (for example `32 MiB`) to preserve a zero-shuffle `BroadcastHashJoinExec`.
- For our NYC Taxi zone lookup (`265` zones, `< 50 KiB`), `N = 8` produces `265 * 8 = 2,120` rows (`< 400 KiB`), fitting comfortably inside `F.broadcast(salted_dim_df)` while dropping `PULocationID = 237` max-to-median skew from `13.97x` to `1.76x`.

### 9.4 Selective Hot-Key Salting Pattern (Advanced Optimization)
When the right-side table exceeds `100 MiB` and cannot be replicated `N` times in full:
1. Identify only the top-$K$ heavy-hitter keys (for example `PULocationID IN (237, 236, 161)`).
2. Assign a `0 .. N - 1` salt on `fact_df` **only** when `key.isin(hot_keys)`, keeping `salt = 0` on all other keys.
3. Replicate **only** matching `hot_keys` rows on the right-side table across `0 .. N - 1`, leaving the remaining `99%` of keys unsalted (`salt = 0`).

### 9.5 Tuning `advisoryPartitionSizeInBytes`, `parallelismFirst` & File Scan Splits
Remember that `spark.sql.adaptive.coalescePartitions.parallelismFirst` defaults to **`true`**, which prioritizes core utilization over merging partitions all the way up to `advisoryPartitionSizeInBytes`. The target post-coalesce task counts below apply **when `spark.sql.adaptive.coalescePartitions.parallelismFirst=false`** (while initial Parquet/Iceberg scan splits are sized separately by `spark.sql.files.maxPartitionBytes`, default `128 MB`):

| Total Stage Shuffle Volume | Recommended `advisoryPartitionSizeInBytes` | Recommended Initial `spark.sql.shuffle.partitions` | Post-Coalesce Tasks (`parallelismFirst=false`) |
| :--- | :---: | :---: | :---: |
| Small (`< 2 GiB`) | `32MB` (`33554432b`) | `200` | `16` – `64` tasks |
| Medium (`2 GiB` – `100 GiB`) | `64MB` (`67108864b`) | `400` – `1000` | `64` – `1,600` tasks |
| Large (`100 GiB` – `2 TiB`) | `128MB` (`134217728b`) | `2000` – `8000` | `800` – `16,000` tasks |
| Extra-Large (`> 2 TiB`) | `256MB` (`268435456b`) | `10000+` (or `auto`) | `8,000+` tasks |

- **Rule of Thumb:** Keep `advisoryPartitionSizeInBytes` between `32MB` and `128MB` (with `parallelismFirst=false` on write-consolidation stages) so Arrow/Parquet writers emit healthy row groups, and set `spark.shuffle.accurateBlockSkewedFactor` (default `-1.0`) equal to `skewedPartitionFactor` when compressed shuffle map statuses mask skewed blocks.

## 10. Pre-Submission Self-Check for Lesson `03.2`
- [ ] AQE (`spark.sql.adaptive.enabled=true`), partition coalescing (`coalescePartitions.enabled=true`), and skew join splitting (`skewJoin.enabled=true`, `skewedPartitionFactor=3.0`) are configured.
- [ ] Iceberg DataSourceV2 Storage-Partitioned Join properties (`spark.sql.sources.v2.bucketing.enabled=true`, `pushPartValues.enabled=true`) are enabled.
- [ ] `apply_deterministic_key_salting` validates `num_salt_buckets >= 2`, salts the fact table via `F.pmod(F.hash(...), N)`, expands the dimension table via `F.explode(F.sequence(0, N - 1))`, and joins with `F.broadcast()`.
- [ ] Two-stage salted aggregation (`groupBy(key, salt_bucket)` $\to$ `groupBy(key)`) preserves exact row-count and revenue parity.
- [ ] Remote `ManagedSparkSession` is torn down via `teardown_owner("03_2_aqe_skew_salting")`.

