# ⚡ Feature Store Topologies: BigQuery-Native (Optimized vs. Bigtable) vs. Legacy vs. In-Container CPR

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Understanding the structural data flow and resource boundaries between competing **Gemini Enterprise Agent Platform** services prevents costly re-architectures and SLA violations.

---

## 🏛️ System Topology Diagram

```mermaid
flowchart TD
    subgraph OPT1["Option 1: BQ-Native FeatureOnlineStore (Optimized Serving)"]
        BQ1[("BigQuery Tables/Views")] --> FG1["FeatureGroup & FeatureView"]
        FG1 -->|"Scheduled/Continuous Sync"| FOS_O["Optimized Online Store<br/>(<2ms p99 + Vector KNN)"]
    end

    subgraph OPT2["Option 2: BQ-Native FeatureOnlineStore (Bigtable Serving)"]
        BQ2[("BigQuery Tables/Views")] --> FG2["FeatureGroup & FeatureView"]
        FG2 -->|"Scheduled/Continuous Sync"| FOS_BT["Bigtable Online Store<br/>(~5-10ms p99, Massive Write Scale)"]
    end

    subgraph OPT3["Option 3: Legacy EntityType Featurestore (Dual Ingestion)"]
        STREAM["Kafka / PubSub / Dataflow"] --> LEG_ON["Legacy Online Store"]
        STREAM --> LEG_OFF["Legacy Offline Storage"]
    end

    subgraph OPT4["Option 4: Stateless In-Container Transformation (CPR / Pipeline)"]
        REQ["Prediction Request Payload"] --> CPR["CustomPredictionRoutine (CPR)<br/>Scikit-Learn ColumnTransformer"]
        CPR --> MODEL["Model Inference"]
    end
```

---

## ⚖️ Architectural Trade-Off & Decision Matrix

| Dimension | BQ-Native `FeatureOnlineStore` (Optimized) | BQ-Native `FeatureOnlineStore` (Bigtable) | Legacy `EntityType` Featurestore | In-Container `CPR` / `Pipeline` |
|---|---|---|---|---|
| **Source of Truth** | BigQuery (Zero data duplication) | BigQuery (Zero data duplication) | Proprietary dual-storage | Request payload only |
| **Online p99 Latency** | **< 2 ms** | **5 – 10 ms** | 6 – 12 ms | **< 0.5 ms** (in-process) |
| **Embedding / ANN Lookup** | **Yes (Built-in KNN)** | No | No | No |
| **Historical Point-in-Time Join** | **Yes (`FeatureView` time-travel)** | **Yes (`FeatureView` time-travel)** | Yes (`batch_serve_to_bq`) | Manual SQL required |
| **Pros** | Fastest lookups, zero-copy BQ, supports embeddings | High write ingestion throughput, familiar Bigtable scaling | Legacy compatibility | $0 extra storage cost, zero network hop |
| **Cons** | Slightly longer index build on sync | Higher p99 tail latency than Optimized | Deprecated dual-write architecture | Cannot look up historical customer state not in request |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Platform Terminology & Vertex AI Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
