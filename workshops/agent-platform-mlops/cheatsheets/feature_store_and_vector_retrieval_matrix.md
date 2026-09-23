# ⚡ Feature Store & Vector Search Deep-Dive Comparison Matrix

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Use this quick-reference decision card during architecture reviews and design interviews to select the optimal **Gemini Enterprise Agent Platform** pattern based on quantitative SLAs and cost constraints.

---

| Capability | `FeatureOnlineStore` (Optimized) | `FeatureOnlineStore` (Bigtable) | `Vector Search 2.0` (`Collection`) | `Vector Search 1.0` (`ScaNN`) |
|---|---|---|---|---|
| **Primary Resource Type** | `FeatureOnlineStore` + `FeatureView` | `FeatureOnlineStore` + `FeatureView` | `Collection` + `DataObject` | `MatchingEngineIndex` + `IndexEndpoint` |
| **Data Ingestion Source** | BigQuery Table / View | BigQuery Table / View | Direct API / Batch Import | GCS JSONL / Avro / Streaming API |
| **Point-in-Time Training Joins** | ✅ Native via `FeatureView` | ✅ Native via `FeatureView` | N/A (Document/Object store) | N/A |
| **Online Lookup Protocol** | REST / gRPC `FetchFeatureValues` | REST / gRPC `FetchFeatureValues` | REST / gRPC `SearchDataObjects` | REST / gRPC `FindNeighbors` |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Machine Learning Python SDK Reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref)
