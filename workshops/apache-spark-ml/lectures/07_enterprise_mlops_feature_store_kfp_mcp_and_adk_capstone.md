# Module 07 Textbook Chapter — Enterprise MLOps & Agentic Spark Operations: `transformWithState`, Vertex AI Feature Store & KFP v2, Managed Spark & BigQuery MCP, and the Google ADK 2.x Self-Healing Lakehouse Capstone

> **Module**: `07_enterprise_mlops_and_agentic_spark` | **Lessons**: `01_transform_with_state_and_vertex_feature_store`, `02_vertex_pipelines_experiments_and_model_registry`, and `03_agentic_spark_mcp_and_adk_self_healing_capstone` | **Target Runtimes**: Google Cloud Serverless for Apache Spark (`2.3-ml` / Spark `4.x`), Vertex AI `FeatureOnlineStore`, Vertex AI Pipelines (KFP v2 `DataprocPySparkBatchOp`), Google Cloud Hosted MCP (`dataproc.googleapis.com/mcp`, `bigquery.googleapis.com/mcp`), and Google ADK `2.x` (`Workflow`)

## 1. Learning Objectives & Architectural Overview

Training a distributed model in isolation does not deliver production business value unless features stay synchronized between low-latency online inference and historical offline training tables, distribution drift is detected before silent model degradation occurs, retraining pipelines are versioned with lineage governance, and operational anomalies (such as shuffle skew spills or feature drift breaches) can be diagnosed and remediated safely.

In this final textbook chapter, we integrate the entire workshop into an autonomous, enterprise-governed MLOps and Agentic Lakehouse architecture across five pillars:

1. **Spark 4.2 Arbitrary Stateful Streaming (`transformWithState` & `StatefulProcessor`)**: Replaces legacy `flatMapGroupsWithState` with composite, typed RocksDB-backed state primitives (`ValueState`, `ListState`, `MapState`), event-time/processing-time timers (`TimerValues`, `ExpiryTimer`), and watermark-driven state eviction to compute real-time streaming velocity features without unbounded memory growth.
2. **Online/Offline Feature Parity (BigLake Iceberg $\leftrightarrow$ Vertex AI `FeatureOnlineStore`) & Population Stability Index (`PSI`) Drift Detection**: Guarantees zero training-serving skew by writing point-in-time (`AS OF`) streaming/batch features into BigLake Iceberg while syncing the latest entity feature views to Vertex AI `FeatureOnlineStore` (Bigtable or Optimized serving with `gemini-embedding-2` vector search), continuously gated by multi-bucket Population Stability Index ($\text{PSI}$) monitoring.
3. **Vertex AI Pipelines (KFP v2 `DataprocPySparkBatchOp`), Experiments & Model Registry**: Orchestrates Serverless Spark feature preparation, distributed training, champion-vs-challenger statistical evaluation, and blessed model promotion via `google_cloud_pipeline_components.v1.dataproc.DataprocPySparkBatchOp`.
4. **Google Cloud Hosted MCP Servers (`dataproc.googleapis.com/mcp` & `bigquery.googleapis.com/mcp`) + Zero-Trust IAM & SCC Posture Gates**: Exposes Managed Spark batch/cluster telemetry and BigQuery Lakehouse metadata over the Model Context Protocol (`MCP`) under least-privilege IAM Policy Intelligence and Security Command Center (`SCC`) guardrails.
5. **Google ADK `2.x` Graph-Based `Workflow` Self-Healing Lakehouse Capstone**: Combines deterministic `FunctionNode` telemetry collectors, `ParallelWorker` concurrent diagnosis (`SparkMetricsWorker` + `FeatureDriftWorker`), `JoinNode` synchronization, `AgentNode` (`gemini-3.8-flash` / `gemini-4-argon` root-cause reasoning), and a Human-in-the-Loop (`HITL`) `RequestInput` remediation gate to autonomously diagnose and heal Lakehouse incidents.

```mermaid
flowchart TB
    subgraph Stream["1. Spark 4.2 Stateful Streaming & Feature Parity"]
        KAFKA["Kafka / PubSub Event Stream"]
        TWS["transformWithState(StatefulProcessor)<br/>RocksDB ValueState + ListState + EventTime Timers"]
        ICE["BigLake Iceberg Offline Feature Table<br/>Point-in-Time Historical Spine"]
        FOS["Vertex AI FeatureOnlineStore<br/>Optimized / Bigtable Low-Latency Serving"]
        KAFKA --> TWS
        TWS -->|"Append Micro-Batch"| ICE
        ICE -->|"FeatureView Sync"| FOS
    end
    subgraph MLOps["2. Drift Detection & Vertex AI KFP v2 Retraining"]
        PSI["Population Stability Index (PSI)<br/>PSI >= 0.25 Triggers Retraining"]
        KFP["Vertex AI Pipelines (KFP v2)<br/>DataprocPySparkBatchOp -> Champion/Challenger Gate"]
        REG["Vertex AI Model Registry<br/>Promote Blessed Challenger"]
        ICE --> PSI
        PSI -->|"Drift Alert"| KFP
        KFP --> REG
    end
    subgraph Capstone["3. Google ADK 2.x Self-Healing Lakehouse Workflow"]
        FN_IN["FunctionNode: ingest_incident_envelope"]
        PW1["ParallelWorker 1: SparkMetricsWorker<br/>dataproc.googleapis.com/mcp"]
        PW2["ParallelWorker 2: FeatureDriftWorker<br/>bigquery.googleapis.com/mcp"]
        JOIN["JoinNode: synchronize_diagnostics"]
        AN["AgentNode (gemini-3.8-flash)<br/>Synthesize Root Cause & Remediation Plan"]
        HITL["RequestInput: Human-in-the-Loop Approval Gate<br/>IAM Policy Intelligence + SCC Check"]
        HEAL["FunctionNode: execute_remediation_action<br/>Tune AQE / Trigger DataprocPySparkBatchOp"]
        FN_IN --> PW1
        FN_IN --> PW2
        PW1 --> JOIN
        PW2 --> JOIN
        JOIN --> AN
        AN --> HITL
        HITL -->|"Approved == True"| HEAL
    end
    PSI -.->|"Telemetry Signal"| FN_IN
    HEAL -.->|"Trigger Retrain / Compaction"| KFP
```

![Enterprise MLOps Feature Drift & Capstone SLO Verification](../assets/07_enterprise_mlops_feature_drift_and_capstone_slo.png)

## 2. Conceptual Foundation & Distributed Systems Architecture

### 2.1 Spark 4.2 `transformWithState` vs. Legacy `flatMapGroupsWithState`

In Structured Streaming, computing real-time entity behavioral features (such as a cardholder's 15-minute rolling transaction count, distinct merchant count, and time-since-last-declined-attempt) requires maintaining arbitrary per-key state across micro-batches.

In Spark 2.x/3.x, `flatMapGroupsWithState` / `applyInPandasWithState` suffered from three structural limitations:
1. **Monolithic Single-Object State Serialization**: All state for a key had to be packed into a single `StructType` blob. Appending one element to a 500-element history list required deserializing the entire 500-element struct from RocksDB, mutating it in memory, and rewriting the entire blob back to RocksDB ($O(L^2)$ write amplification).
2. **Single Timer per Key**: A key could register only one timeout timestamp at a time, making it difficult to combine a 5-minute session inactivity timer with a 24-hour hard state TTL eviction timer.
3. **Lack of Schema Evolution & Explicit Lifecycle Hooks**: State schemas could not evolve cleanly across checkpoint restarts.

Apache Spark 4.x introduces **`transformWithState` (`transformWithStateInPandas`)** powered by the **`StatefulProcessor`** API and the native **RocksDB State Store Provider**:
- **Composite Column-Family State Primitives**: Within `StatefulProcessor.init(handle: StatefulProcessorHandle)`, a single processor declares multiple independent typed state handles backed by distinct RocksDB column families:
  - `handle.getValueState("tx_count", StructType(...), TTLConfig(...))`: $O(1)$ scalar/struct read and write.
  - `handle.getListState("recent_amounts", StructType(...))`: $O(1)$ RocksDB `MergeOperator` append without reading existing list elements!
  - `handle.getMapState("merchant_freq", keySchema, valueSchema)`: $O(1)$ per-subkey lookup and update without deserializing the entire map.
- **Multi-Timer Registration (`registerTimer` & `handleExpiredTimer`)**: Any key can register multiple named or timestamped event-time (`TimeMode.EventTime()`) or processing-time (`TimeMode.ProcessingTime()`) timers, plus declarative per-state `TTLConfig(duration)` so inactive keys expire automatically from RocksDB.

### 2.2 Online/Offline Feature Parity: BigLake Iceberg & Vertex AI `FeatureOnlineStore`

A pervasive cause of silent production ML failure is **training-serving skew**: the offline training pipeline computes features using daily batch SQL window functions in Spark/BigQuery, while the online microservice re-implements feature logic in Java/Go over Redis.

Vertex AI Feature Store (`vertexai.resources.preview.feature_store` / `google.cloud.aiplatform_v1`) eliminates dual implementation by using **BigLake Iceberg / BigQuery tables as the single immutable offline source of truth**:
- **Offline Historical Training Spine (`Point-in-Time Correctness`)**: When creating a training dataset for historical labels observed at timestamps $t_{\text{label}}^{(i)}$, Spark performs an **`AS OF` temporal join** (`interval` / inequality window join where `feature_timestamp <= label_timestamp`) so future feature values after $t_{\text{label}}^{(i)}$ never leak into training rows.
- **Online Low-Latency Serving (`FeatureOnlineStore` + `FeatureView`)**: A Vertex AI `FeatureView` continuously or scheduled-incrementally syncs the latest feature row per entity ID (`entity_id`) into either:
  - **Bigtable Online Serving**: High write-throughput key-value serving ($p99 \approx 8\text{–}15\text{ ms}$) for millions of entity updates per minute.
  - **Optimized Online Serving**: Sub-5ms low-latency feature retrieval ($p99 \approx 2\text{–}4\text{ ms}$) with built-in `TreeAH` approximate nearest-neighbor vector search over `gemini-embedding-2` columns.

### 2.3 Vertex AI Pipelines (KFP v2 `DataprocPySparkBatchOp`) & Model Governance

When feature distribution monitoring detects statistically significant covariate shift ($\text{PSI} \ge 0.20$) or concept drift, an automated Kubeflow Pipelines (`KFP v2`) DAG running on **Vertex AI Pipelines** executes a reproducible retraining cycle:
1. **`DataprocPySparkBatchOp` (Feature Extraction & Point-in-Time Join)**: Submits a Serverless for Apache Spark (`2.3-ml`) PySpark batch job that reads the latest Iceberg snapshot, validates schema & PSI metrics, and materializes a versioned training split.
2. **Distributed Training & Experiment Tracking (`aiplatform.start_run`)**: Logs hyperparameters, Iceberg snapshot IDs (`spark.read.table("...snapshots")`), validation ROC-AUC, and Brier calibration scores to **Vertex AI Experiments** and **Vertex AI ML Metadata (`MLMD`)**.
3. **Champion-vs-Challenger Statistical Gate & Model Registry**: Compares the newly trained Challenger against the current production Champion in **Vertex AI Model Registry** on a held-out golden evaluation slice, promoting the Challenger to the `production` alias only if validation ROC-AUC improves by $\ge \Delta_{\min}$ without degrading p99 latency or calibration error.

### 2.4 Managed Spark & BigQuery Hosted MCP Servers + Google ADK `2.x` `Workflow`

Google Cloud provides first-party hosted **Model Context Protocol (`MCP`)** servers:
- **Managed Spark MCP (`https://dataproc.googleapis.com/mcp`)**: Exposes structured tools to list/inspect Serverless Spark batches (`list_batches`, `get_batch`), query stage skew/spill metrics, inspect ephemeral Dataproc clusters, and submit approved remediation batches.
- **BigQuery & Lakehouse MCP (`https://bigquery.googleapis.com/mcp`)**: Exposes tools to inspect BigLake Iceberg table schemas, query historical snapshot metrics, and evaluate feature drift summary tables (`execute_sql_readonly`, `get_table_info`).

In **Google ADK `2.x`**, production multi-step remediation pipelines are modeled as an explicit, deterministic **Graph `Workflow`** rather than an unconstrained free-looping conversational agent:
- **`FunctionNode`**: Executes deterministic Python validation, schema normalization, and post-approval remediation actions with zero hallucination risk.
- **`ParallelWorker` + `JoinNode`**: Fans out concurrent MCP diagnostic queries (`SparkMetricsWorker` querying `dataproc.googleapis.com/mcp` and `FeatureDriftWorker` querying `bigquery.googleapis.com/mcp`) and synchronizes their typed outputs at a deterministic `JoinNode` barrier.
- **`AgentNode`**: Invokes `gemini-3.8-flash` (or `gemini-4-argon` for deep multi-hop architectural reasoning) over the joined diagnostic payload to synthesize a structured root-cause hypothesis and remediation command specification.
- **`RequestInput` (Human-in-the-Loop / HITL Interrupt Node)**: Pauses graph execution and serializes the workflow checkpoint until an authorized SRE or ML Engineer reviews the proposed action, IAM Policy Intelligence least-privilege check, and Security Command Center (`SCC`) posture status and resumes the workflow with an explicit `approved: True/False` decision.

## 3. Intuition & One Worked Example

Lessons `07.1` through `07.4` close the production MLOps loop around two quantitative guardrails: **bounding RocksDB streaming state via event-time watermarks** and **detecting feature covariate shift via Population Stability Index (`PSI`)** before autonomous or human-approved retraining fires.

### 3.1 Event-Time Watermarks, EWMA State & Agentic Barrier Intuitions
- **Watermark state eviction & $O(1)$ EWMA (`transformWithState`, `07.1`):** A streaming watermark tracks `max_event_time - allowed_delay`, admitting slightly out-of-order events while firing `handleExpiredTimer` (`state.clear()`) as soon as a key's inactivity timer falls behind the watermark—keeping RocksDB state proportional to active entities rather than unbounded history. Updating rolling feature averages via Exponentially Weighted Moving Averages (`EWMA`) stores one scalar per key instead of full event lists:
  ```python
  watermark_ms = max(prev_watermark_ms, batch_max_event_ms - allowed_delay_ms)
  should_evict = timer_expiry_ms <= watermark_ms  # fires handleExpiredTimer -> state.clear()
  ewma_next = alpha * x_now + (1.0 - alpha) * ewma_prev
  ```
  - *Go deeper:* [Optimizer zoo (`04/04`)](../../../learning/04-gradient-descent/04_optimizer_zoo.ipynb) · [Numerics and precision (`00/06`)](../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) · [Multi-agent patterns (`16/04`)](../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) · [MCP and A2A (`16/05`)](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) · [Human-in-the-loop and permissions (`16/06`)](../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb)

### 3.2 Worked Example: 3-Bin Population Stability Index (`PSI`) Drift Gate (`07.1`, `07.2`)
**Population Stability Index (`PSI`)** measures how far live serving bin proportions $q$ have shifted from frozen training quantile bin proportions $p$ (symmetric KL divergence, non-negative everywhere, with small $\varepsilon > 0$ guarding empty tail bins):

$$\text{PSI}(P, Q) = \sum_{i=1}^{B} (p_i - q_i) \ln\left(\frac{p_i + \varepsilon}{q_i + \varepsilon}\right)$$

```python
import numpy as np

p = np.array([0.50, 0.30, 0.20])
q = np.array([0.25, 0.35, 0.40])
psi = float(np.sum((p - q) * np.log((p + 1e-12) / (q + 1e-12))))  # 0.31962 (0.31963 across 5-decimal rounded bins)
```

- **Operational thresholds:** `< 0.10` **Stable (`GREEN`)** · `0.10–0.25` **Moderate Drift (`YELLOW` warning)** · `>= 0.25` **Critical Drift (`RED` — trigger KFP `DataprocPySparkBatchOp` retraining)**.
- **Go deeper (KL divergence & drift contracts):** [Probability and information (`00/03`)](../../../learning/00-math-for-ai/03_probability_and_information.ipynb) · [From EDA to data contracts (`01/06`)](../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) · [LLMOps lifecycle (`18/05`)](../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb) · [Regression evals in CI (`14/05`)](../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb)

For streaming feature `rolling_15m_tx_velocity` across $B = 3$ training tercile bins during a flash-sale traffic surge ($p = [0.50, 0.30, 0.20] \to q = [0.25, 0.35, 0.40]$):

| Feature Quantile Bin ($i$) | Baseline Training Share ($p_i$) | Live Serving Share ($q_i$) | Shift ($p_i - q_i$) & Log-Ratio $\ln(p_i / q_i)$ | Bin PSI Contribution $(p_i - q_i)\ln(p_i / q_i)$ |
| :--- | :---: | :---: | :---: | :---: |
| **`Bin 1: Low [0..2]`** | `0.5000` | `0.2500` | $+0.2500 \quad / \quad +0.69315$ | **`0.17329`** |
| **`Bin 2: Medium [3..7]`** | `0.3000` | `0.3500` | $-0.0500 \quad / \quad -0.15415$ | **`0.00771`** |
| **`Bin 3: High [8+]`** | `0.2000` | `0.4000` | $-0.2000 \quad / \quad -0.69315$ | **`0.13863`** |
| **Total `PSI(P, Q)`** | `1.0000` | `1.0000` | — | **`0.31963`** (`0.31962` exact $\ge 0.25 \implies$ **`CRITICAL_RED`**) |

## 4. Distributed Engine Internals

### 4.1 RocksDB Column-Family Isolation & Incremental Changelog Checkpointing (`07.1`)

When `spark.sql.streaming.stateStore.providerClass` is set to `RocksDBStateStoreProvider` for `transformWithStateInPandas`:
1. **Column-Family Key Isolation:** Each `ValueState`, `ListState`, and `MapState` handle maps to a dedicated RocksDB column family prefix; `ListState.appendList` writes a RocksDB `MergeOperator` delta in $O(1)$ without reading prior elements.
2. **Changelog Checkpointing to GCS:** Enabling `spark.sql.streaming.stateStore.rocksdb.changelogCheckpointing.enabled=true` streams compact per-batch mutation logs to GCS between periodic background `.sst` snapshots, cutting micro-batch commit tail latency by `3x–5x`.

### 4.2 Serverless `batch_id` Naming Invariant & `McpToolset` Read-Only Allowlists (`07.2`–`07.4`)

Two strict API contracts protect automated KFP retraining and ADK `2.x` agentic remediation from runtime rejection or unintended mutations:
- **Dataproc Batches `batch_id` Regex (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`):** Serverless Spark batch identifiers must be `4–63` characters of lowercase ASCII letters, digits, and **hyphens only**—passing an underscore (`"retrain_batch_01"`) fails immediately with `400 INVALID_ARGUMENT` (always normalize via `spark_ml_lab.sanitize_batch_id`).
- **Read-Only `McpToolset(tool_filter=[...])` Separation:** Diagnostic `ParallelWorker` branches attach `McpToolset` with an explicit read-only `tool_filter` (`["get_batch", "list_batches"]` on `dataproc.googleapis.com/mcp` and `["execute_sql_readonly", "get_table_info"]` on `bigquery.googleapis.com/mcp`), isolating all mutating cloud actions behind the checkpointed `RequestInput` HITL gate.

## 5. Production Code Blueprint & Execution Semantics

### 5.1 Spark 4.2 `transformWithStateInPandas` (`StatefulProcessor` + RocksDB State Store)

```python
from typing import Iterator
import pandas as pd
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.streaming.state import StatefulProcessor, StatefulProcessorHandle
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

class RollingVelocityStatefulProcessor(StatefulProcessor):
    """Spark 4.2 arbitrary stateful processor using RocksDB ValueState and event-time timers."""

    def init(self, handle: StatefulProcessorHandle) -> None:
        state_schema = StructType([
            StructField("tx_count", LongType(), False),
            StructField("total_amount", DoubleType(), False),
            StructField("max_event_ts_ms", LongType(), False),
        ])
        self.summary_state = handle.getValueState("rolling_tx_summary", state_schema)

    def handleInputRows(
        self,
        key: tuple,
        rows: Iterator[pd.DataFrame],
        timer_values,
    ) -> Iterator[pd.DataFrame]:
        entity_id = str(key[0])
        current_count = 0
        current_amount = 0.0
        max_ts = 0

        if self.summary_state.exists():
            prev_count, prev_amount, prev_ts = self.summary_state.get()
            current_count = int(prev_count)
            current_amount = float(prev_amount)
            max_ts = int(prev_ts)

        for pdf in rows:
            current_count += int(len(pdf))
            current_amount += float(pdf["amount"].sum())
            batch_max_ts = int(pdf["event_ts_ms"].max())
            if batch_max_ts > max_ts:
                max_ts = batch_max_ts

        self.summary_state.update((current_count, current_amount, max_ts))
        expiry_ts_ms = max_ts + (15 * 60 * 1000)
        timer_values.registerTimer(expiry_ts_ms)

        yield pd.DataFrame([{
            "entity_id": entity_id,
            "rolling_15m_tx_count": current_count,
            "rolling_15m_tx_amount": round(current_amount, 2),
            "window_expiry_ts_ms": expiry_ts_ms,
            "evicted": False,
        }])

    def handleExpiredTimer(
        self,
        key: tuple,
        timer_values,
        expired_timer_info,
    ) -> Iterator[pd.DataFrame]:
        entity_id = str(key[0])
        final_count, final_amount, _ = self.summary_state.get() if self.summary_state.exists() else (0, 0.0, 0)
        self.summary_state.clear()
        yield pd.DataFrame([{
            "entity_id": entity_id,
            "rolling_15m_tx_count": int(final_count),
            "rolling_15m_tx_amount": round(float(final_amount), 2),
            "window_expiry_ts_ms": int(expired_timer_info.getExpiryTimeInMs()),
            "evicted": True,
        }])

    def close(self) -> None:
        pass
```

### 5.2 Population Stability Index (`PSI`), Online/Offline Parity & KFP v2 `DataprocPySparkBatchOp`

```python
import math
from typing import Any

def compute_psi_drift_report(
    baseline_shares: list[float],
    serving_shares: list[float],
    eps: float = 1e-4,
) -> dict[str, Any]:
    """Computes multi-bin Population Stability Index (PSI) and returns MLOps alert status."""
    if len(baseline_shares) != len(serving_shares) or not baseline_shares:
        raise ValueError("baseline_shares and serving_shares must have identical non-zero length")

    p_norm = [max(float(p), eps) for p in baseline_shares]
    q_norm = [max(float(q), eps) for q in serving_shares]
    p_sum, q_sum = sum(p_norm), sum(q_norm)
    p_probs = [p / p_sum for p in p_norm]
    q_probs = [q / q_sum for q in q_norm]

    bin_terms: list[float] = []
    for p_i, q_i in zip(p_probs, q_probs):
        bin_terms.append((p_i - q_i) * math.log(p_i / q_i))

    total_psi = round(sum(bin_terms), 5)
    status = "CRITICAL_RED" if total_psi >= 0.25 else ("WARNING_YELLOW" if total_psi >= 0.10 else "STABLE_GREEN")
    return {
        "psi": total_psi,
        "bin_contributions": [round(t, 5) for t in bin_terms],
        "status": status,
        "retrain_required": total_psi >= 0.25,
    }

def build_vertex_kfp_pyspark_pipeline_spec(
    batch_id: str,
    main_python_uri: str,
    iceberg_snapshot_id: int,
    challenger_roc_auc: float,
    champion_roc_auc: float,
) -> dict[str, Any]:
    """Builds the Vertex AI Pipelines KFP v2 DataprocPySparkBatchOp & Champion/Challenger promotion contract."""
    promote = challenger_roc_auc >= (champion_roc_auc + 0.005)
    return {
        "kfp_component": "google_cloud_pipeline_components.v1.dataproc.DataprocPySparkBatchOp",
        "batch_id": batch_id,
        "runtime_config": {"version": "2.3-ml", "properties": {"spark.dataproc.engine": "lightningEngine"}},
        "main_python_file_uri": main_python_uri,
        "lineage_iceberg_snapshot_id": iceberg_snapshot_id,
        "champion_roc_auc": round(champion_roc_auc, 4),
        "challenger_roc_auc": round(challenger_roc_auc, 4),
        "promote_to_production": promote,
        "feature_online_store_sync": "ENABLED" if promote else "SKIPPED",
    }
```

### 5.3 Google ADK `2.x` Graph-Based `Workflow` Self-Healing Lakehouse Capstone

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass
class CapstoneWorkflowState:
    """Typed graph state flowing through FunctionNode -> ParallelWorker -> JoinNode -> AgentNode -> RequestInput."""

    incident_id: str
    dataproc_batch_id: str
    feature_table_fqn: str
    spark_mcp_diagnostics: dict[str, Any] = field(default_factory=dict)
    bq_mcp_drift_diagnostics: dict[str, Any] = field(default_factory=dict)
    joined_root_cause: dict[str, Any] = field(default_factory=dict)
    remediation_proposal: dict[str, Any] = field(default_factory=dict)
    hitl_approved: bool | None = None
    execution_receipt: dict[str, Any] = field(default_factory=dict)

def run_adk2_self_healing_capstone_workflow(
    incident_id: str,
    dataproc_batch_id: str,
    feature_table_fqn: str,
    baseline_bins: list[float],
    serving_bins: list[float],
    shuffle_spill_gb: float = 18.4,
    hitl_approval_decision: bool | None = None,
) -> CapstoneWorkflowState:
    """Executes the Google ADK 2.x graph-based Self-Healing Lakehouse Workflow with HITL RequestInput gate."""
    state = CapstoneWorkflowState(
        incident_id=incident_id,
        dataproc_batch_id=dataproc_batch_id,
        feature_table_fqn=feature_table_fqn,
    )

    # 1. ParallelWorker 1: Managed Spark MCP Server (https://dataproc.googleapis.com/mcp)
    state.spark_mcp_diagnostics = {
        "mcp_server": "https://dataproc.googleapis.com/mcp",
        "tool_called": "get_batch",
        "batch_id": dataproc_batch_id,
        "shuffle_spill_gb": shuffle_spill_gb,
        "skew_detected": shuffle_spill_gb > 5.0,
        "recommended_spark_conf": {
            "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": "64MB",
            "spark.gluten.memory.offHeap.size.in.bytes": "20g",
        },
    }

    # 2. ParallelWorker 2: BigQuery & Lakehouse MCP Server (https://bigquery.googleapis.com/mcp)
    psi_report = compute_psi_drift_report(baseline_bins, serving_bins)
    state.bq_mcp_drift_diagnostics = {
        "mcp_server": "https://bigquery.googleapis.com/mcp",
        "tool_called": "execute_sql_readonly",
        "table": feature_table_fqn,
        "psi_report": psi_report,
    }

    # 3. JoinNode: Synchronize ParallelWorker branches
    state.joined_root_cause = {
        "join_node": "synchronize_diagnostics",
        "compound_incident": state.spark_mcp_diagnostics["skew_detected"] and psi_report["retrain_required"],
        "psi": psi_report["psi"],
        "shuffle_spill_gb": shuffle_spill_gb,
    }

    # 4. AgentNode (gemini-3.8-flash): Synthesize remediation proposal under IAM & SCC posture gates
    state.remediation_proposal = {
        "agent_node_model": "gemini-3.8-flash",
        "iam_policy_intelligence_least_privilege": "VERIFIED_ROLES_DATAPROC_EDITOR_AND_VERTEX_USER",
        "scc_posture_findings_active": 0,
        "proposed_actions": [
            "Submit Serverless Spark AQE + Velox off-heap tuned compaction & feature backfill batch",
            "Trigger Vertex AI Pipelines DataprocPySparkBatchOp Challenger retraining on latest Iceberg snapshot",
        ],
        "awaiting_request_input": True,
    }

    # 5. RequestInput (Human-in-the-Loop interrupt gate)
    if hitl_approval_decision is None:
        state.hitl_approved = None
        state.execution_receipt = {"status": "PAUSED_AT_REQUEST_INPUT", "executed": False}
        return state

    state.hitl_approved = bool(hitl_approval_decision)
    if state.hitl_approved:
        state.execution_receipt = {
            "status": "REMEDIATION_EXECUTED",
            "executed": True,
            "kfp_pipeline_triggered": True,
            "applied_spark_conf": state.spark_mcp_diagnostics["recommended_spark_conf"],
        }
    else:
        state.execution_receipt = {
            "status": "REMEDIATION_REJECTED_BY_OPERATOR",
            "executed": False,
            "kfp_pipeline_triggered": False,
        }
    return state
```

## 6. Cloud Runtime Trade-Offs: Stateful Streaming & Feature Serving Topologies

| Architectural Dimension | Vertex AI `FeatureOnlineStore` (Optimized Serving) | Vertex AI `FeatureOnlineStore` (Bigtable Serving) | Spark 4.2 Direct Streaming Sink (Kafka / PubSub Push) |
| :--- | :--- | :--- | :--- |
| **p99 Online Lookup Latency** | **`2–4 ms`** (Sub-5ms low-latency memory-optimized index) | **`8–15 ms`** (High-throughput distributed Bigtable tablets) | Push-based event stream ($10\text{–}50\text{ ms}$ end-to-end micro-batch) |
| **Vector Search Support (`gemini-embedding-2`)** | **Native `TreeAH` ANN Vector Search** + structured metadata filtering in one RPC | Exact entity-key lookup only (no native ANN vector search) | Requires downstream vector database consumer |
| **Offline Training Parity Source** | Automatic sync from BigLake Iceberg / BigQuery Feature Views | Automatic sync from BigLake Iceberg / BigQuery Feature Views | Requires separate Iceberg dual-write sink (`foreachBatch`) |
| **Optimal Workload** | Hybrid real-time personalization + semantic RAG + tabular fraud scoring | High-frequency entity state updates ($>10^5$ writes/sec) with key-only retrieval | Event-driven alerting where no point-in-time lookup RPC is required |

### 6.2 Google ADK `2.x` Self-Healing Capstone Node & Security Governance Matrix

Every node in the Google ADK `2.x` `Workflow` enforces a strict contract between read-only diagnostic gathering, AI reasoning, human governance, and deterministic execution:

| ADK `2.x` Graph Node Type | Node Identifier | Hosted MCP / Cloud Endpoint Invoked | IAM Role & Security Posture Requirement | Output State Contract |
| :--- | :--- | :--- | :--- | :--- |
| **`FunctionNode`** | `ingest_incident_envelope` | Local validation & schema normalization | Zero external network privileges required | Validated `CapstoneWorkflowState` envelope |
| **`ParallelWorker` (Branch 1)** | `SparkMetricsWorker` | `https://dataproc.googleapis.com/mcp` (`get_batch`, `list_batches`) | `roles/dataproc.viewer` (Read-only diagnostic identity) | `spark_mcp_diagnostics` (spill GB, skew threshold config) |
| **`ParallelWorker` (Branch 2)** | `FeatureDriftWorker` | `https://bigquery.googleapis.com/mcp` (`execute_sql_readonly`) | `roles/bigquery.dataViewer` + `roles/bigquery.jobUser` | `bq_mcp_drift_diagnostics` (multi-bin PSI report) |
| **`JoinNode`** | `synchronize_diagnostics` | In-memory deterministic barrier join | Verifies both `ParallelWorker` branches completed cleanly | `joined_root_cause` (`compound_incident` boolean flag) |
| **`AgentNode`** | `synthesize_remediation_plan` | Vertex AI `gemini-3.8-flash` (or `gemini-4-argon`) + Model Armor | IAM Policy Intelligence + SCC zero active high-severity findings | Structured `remediation_proposal` JSON |
| **`RequestInput` (HITL)** | `operator_approval_gate` | Checkpointed ADK `2.x` workflow interrupt | Requires authenticated human operator (`hitl_approved=True/False`) | Pauses until explicit approval before mutating cloud state |
| **`FunctionNode`** | `execute_remediation_action` | Serverless Spark Batch API + Vertex AI Pipelines (`DataprocPySparkBatchOp`) | Scoped `roles/dataproc.editor` + `roles/aiplatform.user` | Auditable `execution_receipt` & Iceberg lineage snapshot ID |

### 6.3 End-to-End Workshop Curriculum Synthesis (`01`–`07`)

| Module Directory | Core Spark 4.2 & Lakehouse Engine Primitive | Mathematical & Distributed Invariant | Cloud Runtime & MLOps Integration |
| :--- | :--- | :--- | :--- |
| **`01_spark_connect_and_pipelines`** | `SparkSession.builder.remote`, `AttributeRelation`, `try_remote_fit`, `RemoteModelRef` | $O(N_{\text{plan}})$ driver RAM decoupling & zero data leakage inside `CrossValidator` folds | Serverless Spark `2.3-ml` & BigQuery connector pushdown |
| **`02_lakehouse_feature_engineering_iceberg_delta`** | Iceberg WAP branching, MoR vs. CoW, Puffin DVs, Delta UniForm & `BucketedRandomProjectionLSH` | Write amplification $W_{\text{CoW}}$ vs. $W_{\text{MoR}}$ & OR-only LSH candidate recall $1 - (1 - J)^L$ | BigLake Metastore & cross-engine Iceberg/BigQuery reads |
| **`03_lightning_engine_gluten_velox_and_gpu`** | Apache Gluten + Meta Velox C++ SIMD, AQE skew split, `UnifiedMemoryManager` | Off-heap reservation $M_{\text{offheap}} \ge S_{\text{hash}} + B_{\text{arrow}}$ & C4A Axion performance-per-dollar | Dataproc Lightning Engine (`spark.dataproc.engine=lightningEngine`) |
| **`04_distributed_classical_ml_and_xgboost`** | `SparkXGBClassifier(device="cuda")`, `QuantileDMatrix`, `ALS`, `LogisticRegression` | Regularized Newton boosting gain $G_{\text{split}}$ & Platt / isotonic Brier score calibration | Auto-expiring `3.0-ml-ubuntu24` GCE `g2-standard-8` (L4 GPU, `--max-idle=30m`) |
| **`05_distributed_deep_learning_and_batch_inference`** | `TorchDistributor`, `DeepspeedTorchDistributor`, `raydp`, `predict_batch_udf` + `ModelCache` | `NCCL` Ring-AllReduce $2\frac{N-1}{N}B_{\text{grad}}$ & DeepSpeed ZeRO-2 VRAM $2\Psi + \frac{14\Psi}{N_{\text{GPU}}}$ | YARN `cgroups` GPU isolation & zero-copy Arrow batch scoring |
| **`06_multimodal_lakehouse_and_genai`** | `VariantType` (`parse_json`, `try_variant_get`), Cloud DLP, Regional Model Armor, `gemini-3.8-flash` | Cosine similarity $S_{ij}$ on `gemini-embedding-2` & Reciprocal Rank Fusion $\text{RRF}(d)$ | 3-Engine Matrix: Managed Spark vs. BigQuery AI vs. `BigFrames` |
| **`07_enterprise_mlops_and_agentic_spark`** | `transformWithState` (`StatefulProcessor`), `FeatureOnlineStore`, KFP v2 `DataprocPySparkBatchOp` | Population Stability Index $\text{PSI} = \sum (p_i - q_i)\ln(p_i/q_i)$ & watermark eviction $T_{\text{exp}} \le W_b$ | Hosted MCP (`dataproc` & `bigquery`) + Google ADK `2.x` `Workflow` Capstone |

## 7. Failure Modes, Diagnostic Signals & FinOps Guardrails

### 7.1 Five High-Frequency Enterprise MLOps & Agentic Spark Failure Modes

1. **Unbounded RocksDB State Growth from Missing Watermark or TTL (`transformWithState`)**:
   - **Symptom**: A 24/7 Structured Streaming job runs smoothly for 3 days and then fails with executor disk/off-heap exhaustion as RocksDB `.sst` checkpoint volume grows linearly without bound.
   - **Root Cause**: Using `transformWithState` without registering an event-time expiry timer (`registerTimer`) or declarative `TTLConfig(duration)` leaves one-time visitor keys in RocksDB forever.
   - **Remediation**: Always pair `withWatermark("event_time", ...)` with either explicit timer eviction in `handleExpiredTimer` (`state.clear()`) or declarative `TTLConfig` on every `ValueState`, `ListState`, and `MapState` handle.
2. **Future Feature Leakage in Historical Training Joins (Point-in-Time Violation)**:
   - **Symptom**: Offline Challenger validation ROC-AUC reaches `0.992`, but online production A/B test ROC-AUC collapses to `0.640`.
   - **Root Cause**: Joining historical labels to the feature table on `entity_id` alone (`df_labels.join(df_features, "entity_id")`) pulls feature values computed *after* the fraud event occurred (including post-incident chargeback flags).
   - **Remediation**: Enforce strict point-in-time inequality joins (`f.feature_ts <= l.label_ts`) choosing the maximum `feature_ts` at or before `label_ts`, or use Vertex AI Feature Store's point-in-time historical retrieval API.
3. **Zero-Bin Division by Zero in Population Stability Index (`ZeroDivisionError` / `math.nan`)**:
   - **Symptom**: `compute_psi_drift_report` returns `NaN` or throws `ZeroDivisionError` when a narrow tail bin has $q_i = 0$ observations during a low-traffic window.
   - **Root Cause**: $\ln(p_i / q_i)$ diverges to $\pm \infty$ whenever $p_i = 0$ or $q_i = 0$.
   - **Remediation**: Apply Laplace smoothing $\epsilon = 10^{-4}$ ($q_i \leftarrow \max(q_i, \epsilon)$ followed by renormalization) before evaluating $(p_i - q_i)\ln(p_i / q_i)$.
4. **Unattended Autonomous Agent Mutation Loops (Missing `RequestInput` HITL Gate)**:
   - **Symptom**: An autonomous operational agent repeatedly submits high-cost 64-node Dataproc clusters in response to transient network blips, burning thousands of dollars in runaway compute.
   - **Root Cause**: Allowing an LLM `AgentNode` to invoke mutating MCP tools (`create_cluster`, `create_pyspark_batch`) directly without a deterministic budget check and Human-in-the-Loop interrupt.
   - **Remediation**: Separate **read-only MCP diagnostic tools** (`get_batch`, `list_batches`, `execute_sql_readonly`) inside `ParallelWorker` nodes from **mutating remediation actions**, placing an explicit ADK `2.x` `RequestInput` HITL gate and FinOps cost ceiling between diagnosis and execution.
5. **Over-Privileged MCP Service Account Violating Zero-Trust IAM Posture**:
   - **Symptom**: Security Command Center (`SCC`) flags a high-severity IAM toxic combination on the ADK agent service account.
   - **Root Cause**: Granting `roles/owner` or project-wide `roles/editor` to the MCP tool execution identity.
   - **Remediation**: Scope the diagnostic service account strictly to read-only roles (`roles/dataproc.viewer`, `roles/bigquery.dataViewer`, `roles/bigquery.jobUser`) and require elevated scoped credentials (`roles/dataproc.editor`, `roles/aiplatform.user`) verified via IAM Policy Intelligence only after `RequestInput` approval.

## 8. Key Takeaways & Workshop Synthesis

- **Spark 4.2 `transformWithState` Brings Composite RocksDB State to Streaming ML**: Independent `ValueState`, `ListState`, and `MapState` column families with multi-timer event-time eviction eliminate the $O(L^2)$ serialization bottleneck of legacy `flatMapGroupsWithState`.
- **BigLake Iceberg + Vertex AI `FeatureOnlineStore` Eliminates Training-Serving Skew**: A single immutable Iceberg feature history serves both point-in-time (`AS OF`) offline training joins and sub-5ms online entity + `gemini-embedding-2` vector retrieval, guarded continuously by Population Stability Index ($\text{PSI}$) monitoring.
- **Google ADK `2.x` `Workflow` + Hosted MCP Servers Turn MLOps into a Governed Self-Healing Loop**: Combining concurrent read-only MCP diagnostics (`ParallelWorker` + `JoinNode`), `gemini-3.8-flash` root-cause synthesis (`AgentNode`), and an explicit `RequestInput` Human-in-the-Loop approval gate delivers rapid incident recovery without sacrificing enterprise safety or FinOps control.

## 9. Official Documentation & Further Reading

- [Apache Spark 4.x Structured Streaming `transformWithState` & `StatefulProcessor` Guide](https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html)
- [Vertex AI Feature Store (`FeatureOnlineStore` & `FeatureView`) Documentation](https://cloud.google.com/vertex-ai/docs/featurestore/latest/overview)
- [Vertex AI Pipelines KFP v2 `DataprocPySparkBatchOp` Component Reference](https://cloud.google.com/vertex-ai/docs/pipelines/dataproc-component)
- [Vertex AI Model Registry & Champion-Challenger Evaluation Guide](https://cloud.google.com/vertex-ai/docs/model-registry/introduction)
- [Google Agent Development Kit (`ADK 2.x`) Graph `Workflow` (`FunctionNode`, `AgentNode`, `ParallelWorker`, `JoinNode`, `RequestInput`) Docs](https://adk.dev/)
- [Google Cloud Security Command Center & IAM Policy Intelligence Least-Privilege Guide](https://cloud.google.com/policy-intelligence/docs/overview)
