# 🚀 Training, HPO & Pipeline Orchestration Decision Matrix

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Use this quick-reference decision card during architecture reviews and design interviews to select the optimal **Gemini Enterprise Agent Platform** pattern based on quantitative SLAs and cost constraints.

---

| Dimension | `CustomJob` (Serverless) | `Ray on Agent Platform` | `Agent Platform Vizier` | `Agent Platform Pipelines (KFP v2)` | `Cloud Composer (Airflow)` |
|---|---|---|---|---|---|
| **Core Abstraction** | `WorkerPoolSpec` Container Job | Distributed Python Actor Cluster | Black-Box Study (`StudySpec`) | Containerized ML Artifact DAG | General Cross-Cloud Scheduler |
| **Artifact Lineage (`ML Metadata`)** | Optional | Via Experiments | Native Trial Metrics | **Automatic (`Dataset`, `Model`, `Metrics`)** | Manual XComs |
| **Step Execution Caching** | No | In-memory Ray Object Store | Trial history | **Automatic Content-Hash Caching** | No native ML artifact cache |
| **Warm Compute Support** | ✅ `PersistentResource` | ✅ `PersistentResource` | N/A (Service API) | Per-step `PersistentResource` | GKE Autopilot Workers |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Machine Learning Python SDK Reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref)
