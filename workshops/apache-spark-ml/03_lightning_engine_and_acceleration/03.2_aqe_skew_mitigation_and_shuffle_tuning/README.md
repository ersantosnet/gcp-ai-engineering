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

## 3. Adaptive Query Execution (AQE) Runtime Mechanics & Mathematical Thresholds

When `spark.sql.adaptive.enabled=true`, Catalyst pauses execution at each `ShuffleQueryStageExec` boundary, inspects the real runtime map-output statistics (`bytesByPartitionId`), and re-optimizes the downstream physical plan.

### 3.1 Post-Shuffle Partition Coalescing (`coalescePartitions`)
Without AQE, a static `spark.sql.shuffle.partitions=200` on a filtered $64\text{ MB}$ intermediate stage spawns 200 tiny $320\text{ KB}$ tasks dominated by scheduling and GCS I/O overhead. AQE merges adjacent small shuffle partitions up to target advisory size $B_{\text{target}}$ (`spark.sql.adaptive.advisoryPartitionSizeInBytes`, default $64\text{ MB}$):
$$P_{\text{coalesced}} = \max \left( P_{\min}, \left\lceil \frac{\sum_{i=1}^{P_{\text{initial}}} B_i}{B_{\text{target}}} \right\rceil \right)$$

### 3.2 Dynamic Skew Join Detection (`optimizeSkewedJoin`)
Let $B_1, B_2, \dots, B_P$ denote the byte sizes of the $P$ post-shuffle partitions on the left side of a `SortMergeJoin`, and let $\tilde{B} = \text{median}(B_1, \dots, B_P)$ be the median partition size. AQE classifies partition $i$ as **skewed** if and only if it exceeds **both** the relative factor $\gamma$ (`spark.sql.adaptive.skewJoin.skewedPartitionFactor`, default `5.0`) and the absolute byte floor $B_{\text{min}}$ (`spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes`, default `256MB`):

$$\text{IsSkewed}(B_i) \iff B_i > \max \left( B_{\text{min}}, \gamma \cdot \tilde{B} \right)$$

When partition $i$ is flagged as skewed, AQE splits it into $K_i = \lceil B_i / B_{\text{target}} \rceil$ sub-partitions of approximately $B_{\text{target}}$ bytes each and replicates the matching partition from the opposite join side $K_i$ times so all $K_i$ sub-joins execute in parallel across the cluster.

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
- **Fact Table ($R_{\text{fact}}$):** Append a deterministic salt integer $s_{\text{bucket}} \in \lbrace 0, 1, \dots, N - 1 \rbrace$:
  $$s_{\text{bucket}} = \operatorname{pmod}(\operatorname{hash}(k_{\text{fact}}), N)$$
- **Dimension Table ($R_{\text{dim}}$):** Replicate skewed keys across all $N$ salt values via `F.explode(F.sequence(F.lit(0), F.lit(N - 1)))`, and join on `(PULocationID, salt_bucket)`.

### 5.2 Two-Stage Salted Aggregation
To compute an exact sum or count over a skewed key `k`:
1. **Stage 1 (Partial Salted Rollup):** Group by `(k, salt_bucket)` to compute partial counts $c_{k, s}$ across $N$ parallel reducers:
   $$c_{k, s} = \sum_{i \in (k, s)} 1, \qquad s \in \lbrace 0, \dots, N - 1 \rbrace$$
2. **Stage 2 (Final Unsalted Rollup):** Group the $N$-times smaller intermediate table by `k` alone:
   $$C_k = \sum_{s=0}^{N-1} c_{k, s}$$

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

### 9.3 Sizing the Salt Factor $N$ Without Exploding the Dimension Table
When salting a join between fact table $R_{\text{fact}}$ and dimension table $R_{\text{dim}}$:
- Replicating $R_{\text{dim}}$ across $N$ salt buckets multiplies the dimension table byte footprint by $N$:
  $$B_{\text{dim, salted}} = N \cdot B_{\text{dim}}$$
- To ensure the salted dimension table still qualifies for a zero-shuffle `BroadcastHashJoinExec`, choose $N$ such that:
  $$N \cdot B_{\text{dim}} \le \texttt{spark.sql.autoBroadcastJoinThreshold} \quad (\text{e.g., } 32\text{ MiB})$$
- For our NYC Taxi zone dimension table ($265$ zones, $< 50\text{ KiB}$), setting $N = 8$ produces only $265 \times 8 = 2,120$ dimension rows ($< 400\text{ KiB}$), easily fitting inside `F.broadcast(salted_dim_df)` while cutting the hot key (`PULocationID = 237`) max-to-median skew ratio from $13.97\times$ down to $1.76\times$.

### 9.4 Selective Hot-Key Salting Pattern (Advanced Optimization)
When the right-side table is too large to broadcast ($B_{\text{right}} > 100\text{ MiB}$) and you cannot afford to replicate every key $N$ times:
1. Identify only the top-$K$ heavy-hitter keys $\mathcal{H} = \lbrace k_1, \dots, k_K \rbrace$ (for example `PULocationID IN (237, 236, 161)`).
2. Assign a random/hash salt $s \in \lbrace 0, \dots, N-1 \rbrace$ on $R_{\text{fact}}$ **only** when `key.isin(H)`, and assign $s = 0$ for all non-skewed keys.
3. Replicate **only** rows in $R_{\text{right}}$ where `key.isin(H)` across $0 \dots N-1$, leaving the remaining 99% of $R_{\text{right}}$ unsalted ($s = 0$).

### 9.5 Tuning `advisoryPartitionSizeInBytes` & Initial Shuffle Partitions
Even with AQE `coalescePartitions.enabled = true`, choosing the right `advisoryPartitionSizeInBytes` prevents both over-coalescing (too few tasks per executor core) and under-coalescing (excessive scheduler RPC overhead):

| Total Stage Shuffle Volume | Recommended `advisoryPartitionSizeInBytes` | Recommended Initial `spark.sql.shuffle.partitions` | Resulting Post-Coalesce Task Count |
| :--- | :---: | :---: | :---: |
| Small ($< 2\text{ GiB}$) | `32MB` (`33554432b`) | `200` | $16$ – $64$ tasks |
| Medium ($2\text{ GiB}$ – $100\text{ GiB}$) | `64MB` (`67108864b`) | `400` – `1000` | $64$ – $1,600$ tasks |
| Large ($100\text{ GiB}$ – $2\text{ TiB}$) | `128MB` (`134217728b`) | `2000` – `8000` | $800$ – $16,000$ tasks |
| Extra-Large ($> 2\text{ TiB}$) | `256MB` (`268435456b`) | `10000+` (or `auto`) | $8,000+$ tasks |

- **Rule of Thumb:** Keep `advisoryPartitionSizeInBytes` between `32MB` and `128MB` for ML feature engineering pipelines so vectorized Arrow/Parquet writers emit well-sized row groups without exhausting executor off-heap memory.

## 10. Pre-Submission Self-Check for Lesson `03.2`
- [ ] AQE (`spark.sql.adaptive.enabled=true`), partition coalescing (`coalescePartitions.enabled=true`), and skew join splitting (`skewJoin.enabled=true`, `skewedPartitionFactor=3.0`) are configured.
- [ ] Iceberg DataSourceV2 Storage-Partitioned Join properties (`spark.sql.sources.v2.bucketing.enabled=true`, `pushPartValues.enabled=true`) are enabled.
- [ ] `apply_deterministic_key_salting` validates `num_salt_buckets >= 2`, salts the fact table via `F.pmod(F.hash(...), N)`, expands the dimension table via `F.explode(F.sequence(0, N - 1))`, and joins with `F.broadcast()`.
- [ ] Two-stage salted aggregation (`groupBy(key, salt_bucket)` $\to$ `groupBy(key)`) preserves exact row-count and revenue parity.
- [ ] Remote `ManagedSparkSession` is torn down via `teardown_owner("03_2_aqe_skew_salting")`.

