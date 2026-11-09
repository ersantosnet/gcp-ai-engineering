# Lesson 07.1 — Spark 4.2 Structured Streaming `transformWithState` (`StatefulProcessor`) & Vertex AI `FeatureOnlineStore` Parity

> **Lesson Metadata:** **Module 07 (`07_enterprise_mlops_and_agentic_spark`)** · **Estimated Time:** 50 minutes · **Level:** Advanced Production MLOps · **Runtime:** Google Cloud Managed Service for Apache Spark `3.0` (Apache Spark `4.2` over gRPC Spark Connect) + Vertex AI Feature Store · **Est. Cloud Cost:** `\$0.06 – \$0.15` per incremental `availableNow` micro-batch sync

## 💡 Why This Matters

Real-time fraud detection, dynamic surge pricing, and personalized ranking models rely on low-latency rolling behavioral features (such as a pickup zone's 15-minute trip velocity, exponentially weighted moving average tip ratio, and payment decline burst count). In legacy architectures, teams faced two brittle hazards:

1. **Monolithic Streaming State & Unbounded Memory Growth:** Legacy Spark 2.x/3.x `flatMapGroupsWithState` and `applyInPandasWithState` serialized all per-key state into a single monolithic struct and supported only a single timer per key. Appending one event to a key's state required deserializing and rewriting the entire state blob, and missing a watermark timer caused RocksDB checkpoints to grow without bound until executors crashed with out-of-memory errors.
2. **Training-Serving Feature Skew:** Data engineers wrote PySpark or SQL batch windows for offline training while backend engineers re-implemented the rolling aggregations in Java or Go over Redis for online inference. Subtle differences in window boundary alignment or null handling silently degraded online model precision.

**Apache Spark 4.2** and **Google Cloud Vertex AI Feature Store** eliminate both failure modes:
- **`pyspark.sql.streaming.StatefulProcessor` & `transformWithState`:** Spark 4.2 provides first-class composite state primitives (`ValueState`, `ListState`, `MapState`) backed by separate RocksDB column families and explicit event-time timers (`StatefulProcessorHandle.registerTimer` and `handleExpiredTimer`) paired with `withWatermark` and bounded incremental execution (`trigger(availableNow=True)`).
- **Dual-Tier BigLake Iceberg $\leftrightarrow$ Vertex AI `FeatureOnlineStore` Sync:** The exact same streaming output writes to a BigLake Iceberg / BigQuery gold table (serving as the point-in-time historical offline spine) and syncs via `FeatureGroup`, `FeatureView`, and `FeatureViewBigQuerySource` into Vertex AI `FeatureOnlineStore` for sub-10ms online serving with zero logic skew.

## 🎯 Learning Objectives

By completing this lesson, you will be able to:
1. Author a Spark 4.2 `StatefulProcessor` (`from pyspark.sql.streaming import StatefulProcessor, StatefulProcessorHandle`) implementing `init`, `handleInputRows`, `handleExpiredTimer`, and `close`.
2. Combine event-time watermarking (`withWatermark("event_timestamp", "10 minutes")`), `transformWithState`, and `trigger(availableNow=True)` to materialize bounded micro-batch streaming features into BigLake Iceberg (`project_lakehouse.gold.streaming_taxi_features`).
3. Configure Vertex AI Feature Store resources (`from vertexai.resources.preview.feature_store import FeatureGroup, FeatureOnlineStore, FeatureView, FeatureViewBigQuerySource`) to sync offline BigQuery / BigLake feature views into an online serving store.
4. Quantify online-vs-offline feature parity ($\max |f_{\text{online}} - f_{\text{offline}}| < 10^{-6}$) and compute multi-bin Population Stability Index ($\text{PSI}$) across streaming windows.
5. Diagnose and remediate missing-watermark state retention leaks and late-event timer boundary faults in **Stage 5 ("💥 Break-It at Scale")**.

## 🧮 Conceptual Foundation & Mathematical Formulation

### 1. Event-Time Watermark Progression & RocksDB Timer Eviction

Let $e_i = (k_i, x_i, \tau_i)$ denote a streaming trip event for zone key $k_i$ with fare/tip payload $x_i$ and event timestamp $\tau_i$. With a watermark delay threshold $\delta_{\text{delay}}$ (`withWatermark("event_timestamp", "10 minutes")`), the global watermark $W_b$ after micro-batch $b$ is:

$$W_b = \max\left(W_{b-1}, \max_{i \in \text{Batch}_b}(\tau_i) - \delta_{\text{delay}}\right)$$

Inside `StatefulProcessor.handleInputRows`, each active key $k$ updates its rolling exponentially weighted moving average (`EWMA`) tip ratio $m_t(k)$ with decay factor $\alpha \in (0, 1)$:

$$m_t(k) = \alpha \cdot r_t(k) + (1 - \alpha) \cdot m_{t-1}(k), \qquad r_t(k) = \frac{\text{tip}_t}{\max(\text{fare}_t, 0.01)}$$

and registers an event-time expiry timer at $T_{\text{exp}}(k) = \tau_{\text{max}}(k) + \Delta_{\text{TTL}}$. When the watermark advances such that $T_{\text{exp}}(k) \le W_b$, `handleExpiredTimer` fires, emits the finalized window summary row with `evicted_on_watermark = True`, and calls `self._rolling_state.clear()`, bounding RocksDB state size to active keys within the watermark horizon.

### 2. Online/Offline Parity & Population Stability Index ($\text{PSI}$)

For any entity key $k$ at sync snapshot timestamp $t_{\text{sync}}$, online/offline feature skew is bounded by:

$$\Delta_{\text{skew}}(k) = \left\lvert f_{\text{online}}(k, t_{\text{sync}}) - f_{\text{offline}}(k, t_{\text{sync}}) \right\rvert \le 10^{-6}$$

To monitor distributional stability between reference window distribution $P = (p_1, \dots, p_B)$ and current streaming window distribution $Q = (q_1, \dots, q_B)$ across $B = 10$ quantile bins:

$$\text{PSI}(P, Q) = \sum_{b=1}^{B} (p_b - q_b) \ln\left(\frac{p_b}{q_b}\right)$$

where $\text{PSI} < 0.10$ indicates stable traffic, $0.10 \le \text{PSI} < 0.25$ indicates moderate drift, and $\text{PSI} \ge 0.25$ triggers automated retraining in Lesson `07.2`.

### 3. Spark 4.2 `transformWithState` vs. Legacy Stateful Operators

| Capability | Spark 4.2 `transformWithState` (`StatefulProcessor`) | Legacy `flatMapGroupsWithState` / `applyInPandasWithState` | Architectural Advantage |
| :--- | :--- | :--- | :--- |
| **Public Python Import Path** | `from pyspark.sql.streaming import StatefulProcessor, StatefulProcessorHandle` | Legacy GroupState callback signature | Direct top-level public API in `pyspark.sql.streaming` |
| **Composite State Primitives** | `getValueState`, `getListState`, `getMapState` | Single monolithic state tuple/struct per key | RocksDB column-family isolation avoids $O(L^2)$ list/map rewrite amplification |
| **Multi-Timer Management** | `handle.registerTimer(expiry_ms)` + `handleExpiredTimer` | Single timeout timestamp per key | Supports separate session-close and hard-TTL eviction timers simultaneously |
| **Incremental Batch Trigger** | `.trigger(availableNow=True)` | Continuous long-lived polling loop | Processes all available backlog in bounded micro-batches and terminates cleanly |

## 🏗️ Distributed Execution & Dual-Tier Feature Store Topology

```mermaid
sequenceDiagram
    participant Source as "BigLake Iceberg Streaming Source<br/>(withWatermark 10 minutes)"
    participant Proc as "Spark 4.2 StatefulProcessor<br/>(transformWithState + RocksDB)"
    participant Gold as "BigLake Iceberg & BigQuery Gold Table<br/>(streaming_taxi_features)"
    participant Vertex as "Vertex AI FeatureOnlineStore<br/>(FeatureGroup + FeatureView)"

    Source->>Proc: "1. Group by pickup_location_id & stream micro-batch rows"
    Proc->>Proc: "2. handleInputRows: update ValueState (count, fare, EWMA tip ratio) & registerTimer"
    Proc->>Proc: "3. Watermark advances (W_b >= T_exp): handleExpiredTimer emits & clears expired state"
    Proc->>Gold: "4. trigger(availableNow=True) commits micro-batch to Iceberg Gold table"
    Gold->>Vertex: "5. FeatureViewBigQuerySource syncs latest entity features to FeatureOnlineStore"
    Vertex-->>Proc: "6. Verify online/offline parity (max_abs_skew < 1e-6) & register in ledger"
```

## 🛠️ Implementation Walkthrough (`demo.py` & `solution.py`)

1. **Public `pyspark.sql.streaming` & Vertex AI Feature Store Imports:**
   ```python
   from pyspark.sql.streaming import StatefulProcessor, StatefulProcessorHandle
   from vertexai.resources.preview.feature_store import (
       FeatureGroup,
       FeatureOnlineStore,
       FeatureView,
       FeatureViewBigQuerySource,
   )
   ```
2. **StatefulProcessor Implementation (`TaxiZoneRollingStatefulProcessor`):**
   Maintains per-zone rolling trip count, cumulative fare, EWMA tip ratio, and event-time expiry timers (`handle.registerTimer`), evicting expired state deterministically in `handleExpiredTimer`.
3. **Dual-Tier Feature Store Sync & Ledger Registration:**
   Builds the Vertex AI `FeatureOnlineStore` specification (`FeatureGroup`, `FeatureView`, `FeatureViewBigQuerySource`), records the online store in `.spark_ml_lab_state.json` via `record_resource(kind="feature_online_store", ...)`, and cleans it up deterministically via `teardown_owner(OWNER_TAG, config=cfg)`.

## 💥 Stage 5: Break-It at Scale — Failure Modes & Production Guardrails

### Failure Mode 1: Event-Time Timer Registration Without `withWatermark`
- **Symptom:** Registering event-time timers (`timeMode="EventTime"`) on a streaming DataFrame without calling `.withWatermark("event_timestamp", "10 minutes")` causes Catalyst analysis to reject the query (`AnalysisException: Event time watermark is not defined`) or prevents timers from ever firing, leaking RocksDB state indefinitely.
- **Production Remediation:** Always enforce a pre-flight validation gate ensuring `withWatermark` is configured with a positive delay threshold before invoking `transformWithState`.

### Failure Mode 2: Late Out-of-Order Events Behind the Watermark Horizon
- **Symptom:** Events arriving with $\tau_i \le W_b$ after a downstream network partition are silently dropped or corrupt closed window aggregates if timer eviction is not guarded.
- **Production Remediation:** Track `dropped_late_events` vs. `admitted_events` and size the watermark delay $\delta_{\text{delay}}$ to the 99.9th percentile ingestion lag ($10\text{ minutes}$).

## 🧭 8-Stage Interactive Notebook & CLI Walkthrough

| Stage | Notebook / Script Section | Core APIs Exercised | Verification Assertion |
| :---: | :--- | :--- | :--- |
| **1** | Step-0 Environment & Streaming Preflight | `verify_gcp_preflight`, `build_spark_properties` | `SPARK_CONNECT_MODE_ENABLED=1` and BigLake Iceberg catalog properties configured |
| **2** | `TaxiZoneRollingStatefulProcessor` Design | `StatefulProcessor`, `StatefulProcessorHandle`, `getValueState` | Typed `ROLLING_STATE_SCHEMA` and `STREAMING_OUTPUT_SCHEMA` registered |
| **3** | Watermarked `transformWithState` Micro-Batch | `withWatermark("event_timestamp", "10 minutes")`, `transformWithState`, `trigger(availableNow=True)` | 3 active NYC Taxi pickup zones aggregated with EWMA tip ratios |
| **4** | Dual-Tier Sync to Vertex AI `FeatureOnlineStore` | `FeatureOnlineStore`, `FeatureGroup`, `FeatureView`, `FeatureViewBigQuerySource` | Online/offline `max_abs_skew <= 1e-6` and $\text{PSI} < 0.10$ |
| **5** | Break-It at Scale: Missing Watermark Guard | `build_streaming_feature_sync_config(cfg, watermark_delay="")` | Deterministic `ValueError` caught and sanitized |
| **6** | Headless Diagnostic Visualization | `plot_metric_comparison` (`Agg` backend) | Per-zone EWMA tip ratio chart saved to `nb_07_1_streaming_parity.png` |
| **7** | Reference Solution Verification | `solution.main()` | All streaming and feature parity assertions pass |
| **8** | Scoped Resource Ledger Teardown | `teardown_owner(OWNER_TAG)`, `list_resources` | `0` active orphan resources remaining in `.spark_ml_lab_state.json` |

## ⚙️ RocksDB State Store & `availableNow` Trigger Tuning Checklist

When running `transformWithState` on Google Cloud Managed Service for Apache Spark (Serverless runtime `3.0` / `Spark 4.2`):

1. **RocksDB State Store Provider**:
   - Configure `spark.sql.streaming.stateStore.providerClass=org.apache.spark.sql.execution.streaming.state.RocksDBStateStoreProvider` so keyed `ValueState`, `ListState`, and `MapState` handles spill to local NVMe SSDs rather than JVM heap memory.
   - Enable changelog checkpointing (`spark.sql.streaming.stateStore.rocksdb.changelogCheckpointing.enabled=true`) to minimize micro-batch commit latency against Cloud Storage (`gs://`).
2. **Bounded Cost with `.trigger(availableNow=True)`**:
   - Unlike a `processingTime="10 seconds"` trigger that keeps Serverless Spark executors allocated $24\times 7$, `.trigger(availableNow=True)` processes all available backlog in parallel micro-batches and terminates the compute job cleanly once caught up.
   - Pair `availableNow=True` with Vertex AI Feature Store scheduled syncs (`cron_schedule="TZ=UTC */15 * * * *"`) so BigLake Iceberg Gold tables and `FeatureOnlineStore` stay synchronized within your latency SLA without idle compute waste.
3. **Training-Serving Parity Audit**:
   - Before promoting any downstream model, sample entity keys across pickup zones and verify that the BigQuery historical feature spine and `FeatureOnlineStore` online vectors satisfy:
     $$\max_{k \in \mathcal{K}} \left\Vert \mathbf{f}_{\text{online}}(k) - \mathbf{f}_{\text{offline}}(k) \right\Vert_{\infty} \le 10^{-6}$$
   - Monitor the 10-bin Population Stability Index (PSI) on each feature (`rolling_trip_count`, `rolling_avg_fare`, `ewma_tip_ratio`) and trigger Lesson `07.2` KFP retraining whenever $\text{PSI} \ge 0.25$.

## 📂 Lesson Files & Execution Runbook

| File | Role | How to Run |
| :--- | :--- | :--- |
| [`07.1_structured_streaming_transformwithstate_and_feature_store.ipynb`](./07.1_structured_streaming_transformwithstate_and_feature_store.ipynb) | 5-badge 8-stage interactive cloud notebook with sanitized execution outputs | Open in Colab / Colab Enterprise / Workbench / BigQuery Studio or run locally |
| [`demo.py`](./demo.py) | Headless CLI execution of `StatefulProcessor`, `transformWithState`, and `FeatureOnlineStore` parity check | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.1_structured_streaming_transformwithstate_and_feature_store/demo.py` |
| [`exercise.py`](./exercise.py) | Fast-startup (`< 0.15s`) learner stub for building the watermarked streaming & `FeatureOnlineStore` sync config | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.1_structured_streaming_transformwithstate_and_feature_store/exercise.py` |
| [`solution.py`](./solution.py) | Complete reference solution verifying watermark timer eviction, PSI, and `FeatureOnlineStore` sync parity | `workshops/apache-spark-ml/.venv/bin/python workshops/apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.1_structured_streaming_transformwithstate_and_feature_store/solution.py` |

## 📚 Official Apache Spark & Google Cloud Documentation References

| Topic | Official Documentation URL | Architectural Relevance |
| :--- | :--- | :--- |
| **Apache Spark 4.2 Structured Streaming Guide** | `https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html` | Event-time watermarks, `transformWithState`, and `availableNow` triggers |
| **PySpark `pyspark.sql.streaming.StatefulProcessor`** | `https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.streaming.StatefulProcessor.html` | Public `StatefulProcessor` and `StatefulProcessorHandle` lifecycle API |
| **Vertex AI Feature Store Overview** | `https://docs.cloud.google.com/vertex-ai/docs/featurestore/latest/overview` | BigQuery offline spine + `FeatureOnlineStore` architecture |
| **Vertex AI `FeatureOnlineStore` & `FeatureView` Sync** | `https://docs.cloud.google.com/vertex-ai/docs/featurestore/latest/manage-feature-views` | `FeatureGroup`, `FeatureView`, and `FeatureViewBigQuerySource` online serving |

---
**Navigation:** [⬅️ Back to Module 07 Overview](../README.md) · [Next: Lesson 07.2 — Vertex AI Pipelines (KFP v2), PSI Drift & Model Registry ➡️](../07.2_vertex_pipelines_kfp_and_model_registry/README.md)
