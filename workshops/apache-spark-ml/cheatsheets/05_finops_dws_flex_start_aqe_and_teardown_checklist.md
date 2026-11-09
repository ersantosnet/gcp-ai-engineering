# Cheatsheet 05: FinOps, Adaptive Query Execution (AQE), C4A Axion ARM, DWS Flex Start, Safety Gates & Deterministic Teardown Checklist

> **Quick Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Architecture 03](../architectures/03_lightning_engine_gluten_velox_and_axion_arm_topology.md) | [Architecture 06](../architectures/06_variant_rag_dlp_model_armor_and_cross_engine_genai_topology.md) | [Architecture 07](../architectures/07_streaming_feature_store_kfp_managed_spark_mcp_and_adk_topology.md)

## 1. Adaptive Query Execution (AQE) & Storage-Partitioned Join (SPJ) Tuning Table

Use these configurations on Managed Spark `3.0` and `2.3` Premium Lightning Engine to eliminate skewed-partition stragglers and shuffle bottlenecks:

| Spark SQL Configuration Flag | Production Value | What It Solves |
| :--- | :--- | :--- |
| `spark.sql.adaptive.enabled` | `true` | Re-optimizes physical query plans at stage boundaries using live shuffle map statistics |
| `spark.sql.adaptive.coalescePartitions.enabled` | `true` | Merges tiny post-shuffle partitions to prevent thousands of small files in Iceberg |
| `spark.sql.adaptive.advisoryPartitionSizeInBytes` | `64MB` (`67108864`) | Target post-coalesce partition size for balanced executor task duration |
| `spark.sql.adaptive.skewJoin.enabled` | `true` | Automatically splits hot keys (`PULocationID = JFK_Airport`) into parallel sub-tasks |
| `spark.sql.adaptive.skewJoin.skewedPartitionFactor` | `5` | Flags a partition as skewed if its size exceeds $5 \times \text{median partition size}$ |
| `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes` | `64MB` | Minimum byte floor before AQE splits a skewed partition ($\max(5 \times \text{median}, 64\text{ MB})$) |
| `spark.sql.autoBroadcastJoinThreshold` | `32MB` | Converts SortMergeJoin to zero-shuffle `BroadcastHashJoin` when dimension table $< 32\text{ MB}$ |
| `spark.sql.sources.v2.bucketing.enabled` | `true` | Enables Iceberg **Storage-Partitioned Joins (SPJ)** when both tables share bucket specs |
| `spark.sql.sources.v2.bucketing.pushPartValues.enabled` | `true` | Pushes partition key values across sides when one table has missing bucket values |
| `spark.sql.iceberg.planning.preserve-data-grouping` | `true` | Preserves Iceberg bucket grouping during file scan planning for SPJ |

### Manual Key Salting Pattern (When AQE Cannot Split Non-Equi or UDAF Skew)
```python
from pyspark.sql import functions as F

SALT_BUCKETS = 16
# 1. Salt the skewed fact table uniformly across 0..15
salted_fact_df = fact_df.withColumn("salt", (F.rand(seed=42) * SALT_BUCKETS).cast("int")).withColumn(
    "salted_zone_key", F.concat_ws("_", F.col("PULocationID"), F.col("salt"))
)
# 2. Explode the smaller lookup table across all 16 salt values
salted_dim_df = dim_df.withColumn(
    "salt", F.explode(F.array([F.lit(i) for i in range(SALT_BUCKETS)]))
).withColumn("salted_zone_key", F.concat_ws("_", F.col("PULocationID"), F.col("salt")))
```

## 2. Cloud FinOps Matrix: Serverless DCUs, C4A Axion ARM & DWS Flex Start

| FinOps Control Mechanism | Configuration / API Parameter | Cost & Reliability Benefit |
| :--- | :--- | :--- |
| **Interactive Session TTL** | `ttl="3600s"` (1 hour) and `idle_ttl="1800s"` (30 mins) on `ManagedSparkSession` | Guarantees abandoned notebook sessions self-terminate (`<\$0.10` typical lesson cost) |
| **Dynamic Workload Scheduler (DWS) Flex Start** | `allocationTimeout="1800s"` on L4 GPU Batches & GCE GPU clusters | Atomic all-or-nothing GPU provisioning; zero partial-node charges while waiting in queue |
| **GCE L4 GPU Auto-Expiration (`05.2`)** | `--max-idle=30m` (`max_idle="1800s"`) + `--no-address` on `3.0-ml-ubuntu24` | Hardware failsafe deletes idle `g2-standard-8` L4 GPU clusters automatically after 30 minutes |
| **Google C4A Axion ARM (`c4a-standard-*`)** | `c4a-standard-8` / `c4a-highmem-16` on Dataproc GCE CPU clusters | Up to **30–45% better price-performance** vs. legacy x86 machines on feature ETL |
| **Serverless Autotuning (`03.3`, `07.2`)** | `scenarios=["SCALING", "BROADCAST_HASH_JOIN", "MEMORY"]` | Automatically rightsizes executor RAM and shuffle partitions on recurring KFP v2 batches |
| **Micro-Batched GenAI / DLP Calls (`06.1`)** | `mapInPandas` with batch size $B \in [32, 128]$ + `gemini-3.5-flash-lite` for bulk triage | Cuts HTTPS RPC overhead by **64x–128x** and reduces token spend by up to **70%** |

## 3. Cloud DLP, Regional Model Armor, Vertex Gemini & Public MCP Endpoints Reference

| Google Cloud Service | Canonical Endpoint / Identifier | Mandatory Configuration Rule |
| :--- | :--- | :--- |
| **BigLake Iceberg REST Catalog** | `https://biglake.googleapis.com/iceberg/v1/restcatalog` | Always pass `header.x-goog-user-project=my-project-id` and `header.X-Iceberg-Access-Delegation=vended-credentials` |
| **Cloud Sensitive Data Protection (DLP)** | `dlp.googleapis.com` (`google.cloud.dlp_v2.DlpServiceClient`) | Inspect & redact `EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER` before LLM calls |
| **Regional Google Cloud Model Armor** | `modelarmor.us-central1.rep.googleapis.com` | **MUST use regional `rep.googleapis.com` endpoint**; never mix `model_armor_config` with legacy `safety_settings` |
| **Active Vertex AI Gemini Models** | `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon` | Always use active Vertex AI Gemini 3.x / 4.x model identifiers (`tools/check_retired_models.py`) |
| **Active Multimodal Embedding Model** | `gemini-embedding-2` | Produces unified 768-d L2-normalized vectors across text and image modalities (`06.2`) |
| **Public Managed Spark MCP Server** | `https://dataproc.googleapis.com/mcp` | Requires IAM `roles/mcp.toolUser` + `https://www.googleapis.com/auth/cloud-platform` ADC scope (`07.3`, `07.4`) |
| **Public BigQuery MCP Server** | `https://bigquery.googleapis.com/mcp` | Requires IAM `roles/mcp.toolUser` + `roles/bigquery.dataViewer` / `roles/bigquery.jobUser` (`07.3`, `07.4`) |

## 4. Owner-Scoped Resource Ledger & Zero-Orphan Teardown Runbook

Every cloud resource created by `spark_ml_lab` is recorded in `workshops/apache-spark-ml/.spark_ml_lab_state.json` under an `fcntl.flock` exclusive lock with an `owner_tag` (e.g., `"m4"`, `"m5_05_2"`, `"bootstrap"`).

```bash
# 1. Preview teardown plan offline without mutating cloud state (--dry-run)
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/teardown_lakehouse.py --dry-run

# 2. Tear down only a specific module/lesson owner tag (safe during concurrent development)
workshops/apache-spark-ml/.venv/bin/python -c '
from spark_ml_lab.teardown import teardown_owner
print(teardown_owner("m5_05_2"))
'

# 3. Full post-workshop deterministic teardown (sessions, batches, GCE GPU clusters, online stores)
workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/infra/teardown_lakehouse.py
```

### Post-Class Zero-Orphan Verification Checklist
- [ ] **Dataproc Serverless Interactive Sessions:** Zero `CREATING` or `ACTIVE` sessions in `us-central1`.
- [ ] **Dataproc Serverless Batches:** Zero `PENDING` or `RUNNING` batches in `us-central1`.
- [ ] **Dataproc GCE L4 GPU Clusters (`05.2`):** Zero active GCE clusters in `us-central1`, `us-east4`, `us-west1`, or `us-east1`.
- [ ] **Vertex AI `FeatureOnlineStore` (`07.1`):** Online serving nodes scaled down or deleted via `teardown_lakehouse.py`.
- [ ] **Local Ledger & Git Hygiene:** `.spark_ml_lab_state.json` shows `0` active resources, and `.env` / `.spark_ml_lab_state.json` / `*.tfstate*` remain gitignored.

## 5. Programmatic AQE & Shuffle Skew Diagnostic Snippet

```python
from pyspark.sql import SparkSession

def configure_aqe_for_skewed_lakehouse_joins(spark: SparkSession) -> dict[str, str]:
    """Configures Spark 4.x Adaptive Query Execution (AQE) for skewed feature joins."""
    aqe_settings = {
        "spark.sql.adaptive.enabled": "true",
        "spark.sql.adaptive.coalescePartitions.enabled": "true",
        "spark.sql.adaptive.advisoryPartitionSizeInBytes": "64m",
        "spark.sql.adaptive.skewJoin.enabled": "true",
        "spark.sql.adaptive.skewJoin.skewedPartitionFactor": "5",
        "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": "256m",
        "spark.sql.autoBroadcastJoinThreshold": "10m",
    }
    for key, val in aqe_settings.items():
        spark.conf.set(key, val)
    return {key: spark.conf.get(key) for key in aqe_settings}
```

## 6. FinOps Unit-Economics Formulas (`Lesson 03.3`)

$$\text{Throughput}_{\text{per-vCPU}} = \frac{N_{\text{rows processed}}}{\Delta t_{\text{stage (sec)}} \cdot N_{\text{vCPU}}}$$

$$\text{Price-Performance Ratio} = \frac{\text{Throughput}_{\text{C4A Axion}} / \text{Cost}_{\text{C4A (USD/hr)}}}{\text{Throughput}_{\text{x86 Baseline}} / \text{Cost}_{\text{x86 (USD/hr)}}}$$

| Compute Family | Processor Architecture | Attached Block Storage | Target Lakehouse / ML Workload |
| :--- | :--- | :--- | :--- |
| **`c4a-standard-*`** | Google Axion ARM64 (`Neoverse V2`) | `hyperdisk-balanced` | High-efficiency Parquet/Iceberg ETL, AQE joins, and CPU feature preparation (`03.3`) |
| **`c4-standard-*` / `n2-standard-*`** | x86_64 (`Intel Emerald Rapids / Cascade Lake`) | `pd-balanced` / `hyperdisk-balanced` | Baseline x86 comparison and legacy x86-only native wheel dependencies |
| **`g2-standard-*` + `nvidia-l4`** | x86_64 + NVIDIA L4 (`24 GB` Ada Lovelace) | `pd-ssd` + Local NVMe Scratch | Distributed GPU `SparkXGBClassifier`, `TorchDistributor` DDP, and DeepSpeed ZeRO-2 (`04.2`, `05.2`) |

## 7. Official Documentation References

- [Apache Spark 4.x SQL Performance Tuning & Adaptive Query Execution](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Google Cloud Dataproc Serverless Autotuning & Cost Optimization](https://docs.cloud.google.com/dataproc-serverless/docs/guides/autotuning)
- [Google Cloud Dynamic Workload Scheduler (DWS) Flex Start](https://docs.cloud.google.com/compute/docs/gpus/schedule-gpus-dws)
- [Google Cloud Managed Service for Apache Spark MCP Server Reference](https://docs.cloud.google.com/dataproc-serverless/docs/reference/mcp/overview)

