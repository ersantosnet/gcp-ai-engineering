# Architecture Blueprint 07: Stateful Streaming (`transformWithState`), Vertex AI `FeatureOnlineStore`, KFP v2, Managed Spark MCP & Google ADK `2.x` Capstone Topology

> **Scope:** Module 07 (`` `07_enterprise_mlops_and_agentic_spark` ``) — Spark 4.x Arbitrary Stateful Streaming (`transformWithState` & `StatefulProcessor` over RocksDB), Vertex AI `FeatureOnlineStore` Online/Offline Parity, Vertex AI Pipelines (`DataprocPySparkBatchOp`) + Model Registry, Public Managed Spark & BigQuery MCP Servers (`dataproc.googleapis.com/mcp`, `bigquery.googleapis.com/mcp`), and the Google ADK `2.x` `Workflow` Capstone
> **Navigation:** [Workshop README](../README.md) | [Architecture 00](./00_gold_standard_workshop_blueprint.md) | Companion Lecture: `` `lectures/07_enterprise_mlops_feature_store_kfp_mcp_and_adk_capstone.md` `` | [Cheatsheet 05](../cheatsheets/05_finops_dws_flex_start_aqe_and_teardown_checklist.md)

## 1. Architectural Context: Closing the Loop from Real-Time Streaming to Autonomous Lakehouse Agents

Production AI engineering does not end when a model is trained in a notebook. Enterprise systems must solve three operational lifecycle challenges:
1. **Online/Offline Feature Skew & Stateful Streaming:** Computing rolling velocity features (e.g., 15-minute zone surge ratio, payment decline bursts) in SQL for batch training and re-implementing them in Java/Go for online serving introduces subtle logic skew. Furthermore, legacy PySpark `applyInPandasWithState` lacked native composite state primitives (`ValueState`, `ListState`, `MapState`), fine-grained event-time timers, and low-overhead RocksDB column-family isolation.
2. **Reproducible Serverless MLOps Pipelines:** Model retraining must be orchestrated as a versioned, serverless DAG that runs data validation, distributed Spark training, evaluation gating, and model registration without manual intervention.
3. **Governed Agentic Lakehouse Operations (MCP + Google ADK `2.x`):** When feature drift (Population Stability Index $\text{PSI} \ge 0.20$) or a data quality anomaly occurs, autonomous SRE/MLOps agents need governed, least-privilege access to inspect BigQuery tables and launch remediation Spark batches—with mandatory human-in-the-loop (HITL) approval before mutating production assets.

## 2. Spark 4.x `transformWithState` (`StatefulProcessor`) to Vertex AI `FeatureOnlineStore` Topology

```mermaid
flowchart LR
    subgraph StreamIngest["1. Structured Streaming Event-Time Ingestion"]
        S1["Real-Time Trip / Payment Stream<br/>(withWatermark('event_ts', '10 minutes'))"]
        S2["Key Grouping<br/>(groupBy('pickup_zone_id'))"]
        S1 --> S2
    end

    subgraph RocksDBState["2. Spark 4.x transformWithState (StatefulProcessor + RocksDB)"]
        SP["ZoneVelocityStatefulProcessor<br/>(handleInputRows & handleExpiredTimer)"]
        VS["ValueState / ListState / MapState<br/>(RocksDB Native Column Families)"]
        TM["Event-Time TimerValues<br/>(registerTimer(watermark + TTL) -> Zero State Leak)"]
        SP <--> VS & TM
    end

    subgraph FeatureDualSink["3. Zero-Skew Offline & Online Feature Store Sync"]
        BQ["BigQuery Feature Table<br/>(spark_ml_workshop.zone_realtime_features)<br/>Point-in-Time Historical Training Source"]
        FG["Vertex AI FeatureGroup & FeatureView<br/>(Cron / Continuous Sync)"]
        FOS["Vertex AI FeatureOnlineStore<br/>(Bigtable / Optimized • < 10ms p99 Online Lookup)"]
        BQ --> FG --> FOS
    end

    S2 --> SP --> BQ
```

### Why Spark 4.x `transformWithState` Replaces Legacy `flatMapGroupsWithState`
- **Rich Composite State Primitives:** `pyspark.sql.streaming.StatefulProcessor` exposes typed `ValueState`, `ListState`, and `MapState` handles backed by separate column families in the **RocksDB State Store Provider** (`spark.sql.streaming.stateStore.providerClass = org.apache.spark.sql.execution.streaming.state.RocksDBStateStoreProvider`). Updating a single map entry no longer requires deserializing and rewriting the entire key's state blob.
- **Explicit Event-Time & Processing-Time Timers:** `StatefulProcessorContext.registerTimer(expiry_ms)` and `handleExpiredTimer(key, timer_values, expired_timer_info)` guarantee that inactive keys are evicted deterministically as the watermark advances, preventing unbounded RocksDB checkpoint growth.

## 3. Serverless Vertex AI Pipelines (KFP v2 `DataprocPySparkBatchOp`) & Model Registry DAG

```mermaid
flowchart TB
    subgraph KFPDAG["Vertex AI Pipelines Serverless KFP v2 DAG (07.2)"]
        K1["1. Lakehouse Snapshot & Drift Gate Component<br/>(Computes PSI across Iceberg WAP snapshot-id)"]
        K2["2. DataprocPySparkBatchOp (google_cloud_pipeline_components)<br/>(Submits Serverless Spark 3.0 / L4 GPU Training Batch<br/>batch_id='spark-ml-train-...' with hyphens only)"]
        K3["3. Champion-Challenger Evaluation Component<br/>(Compares Challenger ROC-AUC & Brier Score vs. Champion)"]
        K4["4. Vertex AI Experiments & Model Registry Upload<br/>(aiplatform.log_metrics() + aiplatform.Model.upload())"]

        K1 -->|"PSI >= 0.20 or Scheduled Run"| K2 --> K3
        K3 -->|"ROC-AUC >= Champion + 0.005"| K4
    end
```

### Critical `DataprocPySparkBatchOp` Naming Contract
- Google Cloud Dataproc Serverless enforces RFC-1035 hyphenated batch IDs matching `^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`.
- **Never Use Underscores in `batch_id`:** Passing `batch_id="spark_ml_batch_01"` causes the Dataproc Serverless API to reject the KFP step with `HTTP 400 INVALID_ARGUMENT: Batch ID must contain only lowercase letters, numbers, and hyphens`. Always sanitize `batch_id = raw_id.lower().replace("_", "-")`.

## 4. Public Managed Spark & BigQuery MCP + Google ADK `2.x` `Workflow` Capstone Topology

In Lessons `07.3` and `07.4`, we connect **Google Agent Development Kit (`google-adk >= 2.0.0`)** graph-based `Workflow` orchestration to Google Cloud's official hosted **Model Context Protocol (MCP)** endpoints:
- **Google Cloud Managed Spark / Dataproc MCP Endpoint:** `https://dataproc.googleapis.com/mcp`
- **Google Cloud BigQuery MCP Endpoint:** `https://bigquery.googleapis.com/mcp`
- **Required IAM Role & OAuth Scope:** Callers authenticate via Application Default Credentials (`https://www.googleapis.com/auth/cloud-platform`) with IAM role `roles/mcp.toolUser` alongside least-privilege `roles/dataproc.viewer` / `roles/dataproc.Editor` and `roles/bigquery.dataViewer`.

```mermaid
sequenceDiagram
    autonumber
    participant Trigger as "Drift Alert / SRE Operator"
    participant WF as "Google ADK 2.x Workflow Graph<br/>(FunctionNode -> ParallelWorker -> JoinNode)"
    participant BQMCP as "Hosted BigQuery MCP Server<br/>(https://bigquery.googleapis.com/mcp)"
    participant SparkMCP as "Hosted Managed Spark MCP Server<br/>(https://dataproc.googleapis.com/mcp)"
    participant HITL as "ADK 2.x RequestInput Node<br/>(Human-in-the-Loop Approval Gate)"
    participant Agent as "LlmAgent (gemini-3.8-flash)<br/>+ Remediation Batch Launcher"

    Trigger->>WF: "1. Start Lakehouse Reliability Workflow (table='project_lakehouse.silver.trips')"
    WF->>BQMCP: "2a. Parallel branch A: Inspect BigQuery feature drift & schema metadata via McpToolset"
    WF->>SparkMCP: "2b. Parallel branch B: List recent Dataproc Serverless batches & event-log diagnostics"
    BQMCP-->>WF: "Feature PSI report (fare_amount PSI = 0.28 > 0.20 threshold)"
    SparkMCP-->>WF: "Last batch status & Iceberg WAP branch snapshot lineage"
    WF->>WF: "3. JoinNode merges telemetry into structured IncidentContext in session state"
    WF->>Agent: "4. AgentNode (gemini-3.8-flash) synthesizes RCA & proposes WAP compaction + retraining batch"
    Agent->>HITL: "5. Suspend Workflow at RequestInput('Approve Serverless Spark retraining batch?')"
    HITL-->>WF: "Operator approves with signed confirmation"
    WF->>SparkMCP: "6. Submit governed Serverless Spark retraining batch & record in .spark_ml_lab_state.json"
```

## 5. Enterprise MLOps & Agentic Orchestration Decision Matrix

| Architectural Component | Technology Choice in Workshop | Primary Alternative | Why This Choice Wins for Cloud-Native Lakehouse AI |
| :--- | :--- | :--- | :--- |
| **Streaming Feature Aggregation** | Spark 4.x `transformWithState` (`StatefulProcessor` + RocksDB) | Stateless micro-batch SQL windows or legacy `flatMapGroupsWithState` | Supports composite `ValueState`/`ListState`/`MapState` column families and explicit event-time TTL timers with zero OOM state leaks |
| **Low-Latency Online Serving** | Vertex AI `FeatureOnlineStore` (Bigtable / Optimized) synced from BigQuery | Custom Redis cluster + bespoke Kafka sync consumers | Managed sub-10ms online lookup with automatic point-in-time offline/online parity from the same BigQuery table |
| **Pipeline Orchestration** | Vertex AI Pipelines (KFP v2) + `DataprocPySparkBatchOp` | Self-hosted Airflow VM polling SSH scripts | 100% serverless DAG execution with native Vertex Lineage, Experiments, and Model Registry integration |
| **Cloud Infrastructure Tooling for Agents** | Hosted Google Cloud MCP (`https://dataproc.googleapis.com/mcp` & `https://bigquery.googleapis.com/mcp`) | Custom unvalidated Python `subprocess.run("gcloud ...")` wrappers | Standardized JSON-RPC 2.0 MCP tool schemas enforced by IAM `roles/mcp.toolUser`, Cloud Audit Logs, and Security Command Center |
| **Multi-Agent Graph & HITL Control** | Google ADK `2.x` `Workflow` (`FunctionNode`, `AgentNode`, `ParallelWorker`, `JoinNode`, `RequestInput`) | Free-form autonomous LLM loops without graph checkpoints | Deterministic DAG topology, parallel fan-out/fan-in via `JoinNode`, and first-class graph suspension at `RequestInput` before mutating cloud state |

## 6. Reference Code Blueprint & Module 07 Lesson Alignment

```python
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.workflow import FunctionNode, JoinNode, RequestInput, Workflow
from pyspark.sql.streaming import StatefulProcessor, StatefulProcessorHandle

# 1. Spark 4.x StatefulProcessor with ValueState & Event-Time TTL Timer
class ZoneSurgeProcessor(StatefulProcessor):
    def init(self, handle: StatefulProcessorHandle) -> None:
        self.trip_count = handle.getValueState("trip_count", "long")

    def handleInputRows(self, key, rows, timer_values):
        current = self.trip_count.get() or 0
        updated = current + sum(1 for _ in rows)
        self.trip_count.update(updated)
        yield (key[0], updated, timer_values.getCurrentWatermarkInMs())

    def handleExpiredTimer(self, key, timer_values, expired_timer_info):
        self.trip_count.clear()
        return iter(())

# 2. Google ADK 2.x Lakehouse Reliability Workflow with Public Managed Spark & BigQuery MCP
SPARK_MCP_URL = "https://dataproc.googleapis.com/mcp"
BQ_MCP_URL = "https://bigquery.googleapis.com/mcp"

remediation_agent = LlmAgent(
    name="lakehouse_sre_agent",
    model="gemini-3.8-flash",
    instruction="Diagnose Lakehouse PSI feature drift and prepare governed Serverless Spark retraining.",
)
```

| Lesson Directory | Architectural Focus | Key MLOps, Streaming & Agentic Primitives |
| :--- | :--- | :--- |
| `` `07.1_structured_streaming_transformwithstate_and_vertex_feature_store` `` | Stateful streaming over RocksDB & sub-10ms online serving | `transformWithState`, `StatefulProcessor`, `ValueState`, Vertex `FeatureOnlineStore` |
| `` `07.2_vertex_ai_pipelines_kfp_mlflow_and_model_registry` `` | Serverless KFP v2 DAG orchestration & Champion-Challenger gating | `DataprocPySparkBatchOp` (hyphenated `batch_id`), Vertex Experiments, `Model.upload()` |
| `` `07.3_managed_spark_mcp_server_and_iam_security_posture` `` | Public hosted Google Cloud MCP endpoints & IAM least-privilege | `https://dataproc.googleapis.com/mcp`, `https://bigquery.googleapis.com/mcp`, `McpToolset` |
| `` `07.4_adk2_agentic_lakehouse_reliability_capstone` `` | 100-point Google ADK `2.x` `Workflow` Capstone & automated grader | `Workflow`, `FunctionNode`, `AgentNode`, `JoinNode`, `RequestInput`, `07.4/grade.py` |

## 7. Production Checklist & Official Documentation References

- [ ] Always pair `withWatermark(event_time_col, delay_threshold)` with `StatefulProcessor` timers in `transformWithState` so expired keys are evicted from RocksDB.
- [ ] Sanitize all Dataproc Serverless `batch_id` strings to lowercase alphanumeric characters and hyphens (`^[a-z0-9][a-z0-9-]{2,61}[a-z0-9]$`).
- [ ] Gate every mutating agent action (submitting a Serverless Spark batch, fast-forwarding an Iceberg `main` branch, or promoting a Vertex Model Registry version) behind an ADK `2.x` `RequestInput` HITL node and IAM Policy Intelligence least-privilege check.
- [ ] Run `07.4/grade.py` (`100/100` rubric) and `infra/teardown_lakehouse.py` after completing the Capstone to verify zero orphaned resources.

### Official Documentation Links
- [Apache Spark 4.x Structured Streaming & `transformWithState` Guide](https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html)
- [Google Cloud Vertex AI Feature Store & `FeatureOnlineStore` Documentation](https://docs.cloud.google.com/vertex-ai/docs/featurestore/latest/overview)
- [Google Cloud Vertex AI Pipelines & `DataprocPySparkBatchOp` Reference](https://docs.cloud.google.com/vertex-ai/docs/pipelines/introduction)
- [Google Cloud Managed Service for Apache Spark MCP Server Reference](https://docs.cloud.google.com/dataproc-serverless/docs/reference/mcp/overview)
- [Google Agent Development Kit (ADK 2.x) Workflows & MCP Documentation](https://adk.dev/)
