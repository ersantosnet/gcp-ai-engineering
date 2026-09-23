# 🚀 Distributed Training & Compute Topologies: CustomJob vs. Ray on Agent Platform vs. PersistentResource

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Understanding the structural data flow and resource boundaries between competing **Gemini Enterprise Agent Platform** services prevents costly re-architectures and SLA violations.

---

## 🏛️ System Topology Diagram

```mermaid
flowchart LR
    subgraph EPHEM["Pattern A: Ephemeral Serverless CustomJob"]
        SUB1["Submit CustomJob"] --> PROV1["Provision VM / GPU Nodes<br/>(2-5 min Cold Start)"]
        PROV1 --> RUN1["Execute WorkerPoolSpecs<br/>(Chief + Workers + Parameter Servers)"]
        RUN1 --> TEAR1["Auto-Teardown on Completion"]
    end

    subgraph PERSIST["Pattern B: Warm PersistentResource Pool"]
        POOL["Reserved PersistentResource<br/>(Pre-Booted GPU/CPU Nodes)"] --> SUB2["Attach CustomJob or RayCluster<br/>(0-Second Cold Start!)"]
    end

    subgraph RAY["Pattern C: Ray on Agent Platform (RayCluster)"]
        HEAD["Ray Head Node<br/>(Dashboard + BigQuery Connector)"] --> W1["Ray Actor Worker 1"]
        HEAD --> W2["Ray Actor Worker N"]
    end
```

---

## ⚖️ Architectural Trade-Off & Decision Matrix

| Dimension | Serverless `CustomJob` (On-Demand) | `CustomJob` on `PersistentResource` | Ray on Agent Platform (`RayCluster`) | AutoML / BigQuery ML |
|---|---|---|---|---|
| **Cluster Startup Time** | 2 – 5 minutes per job | **~0 seconds** (warm pool) | **~0 seconds** (once active) | Managed serverless |
| **Programming Model** | Standard PyTorch `torchrun`, TF `MultiWorkerMirroredStrategy`, Sklearn | Same as `CustomJob` | `@ray.remote` tasks, Ray Train, Ray Tune, Ray Data | Declarative SQL / Config |
| **Interactive Debugging** | Log-based (`Cloud Logging`) | Log-based + Web Shell | **Interactive Ray Dashboard + Colab Enterprise attachment** | Automated metrics |
| **Pros** | Zero idle cost when no job is running | Eliminates cold start for iterative experimentation | Fine-grained Python actor parallelism & heterogeneous GPU/CPU steps | Fastest baseline time-to-value |
| **Cons** | Cold-start overhead on every run | Continuous hourly charge until pool is deleted | Cluster lifecycle management required | Less custom architecture flexibility |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Platform Terminology & Vertex AI Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
