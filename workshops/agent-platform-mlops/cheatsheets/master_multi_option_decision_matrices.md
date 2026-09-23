# 📋 Master Multi-Option MLOps Decision Matrices ('More Than One Way To Do It')

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Use this quick-reference decision card during architecture reviews and design interviews to select the optimal **Gemini Enterprise Agent Platform** pattern based on quantitative SLAs and cost constraints.

---

### 1. Feature Store & Feature Transformation Options
| Option | p99 Latency | Zero-Copy BQ? | Embedding KNN? | Best For | Avoid When |
|---|---|---|---|---|---|
| **BQ `FeatureOnlineStore` (Optimized)** | `< 2 ms` | ✅ Yes | ✅ Yes | Ultra-low-latency online inference + hybrid feature/embedding lookup | Pure offline batch scoring |
| **BQ `FeatureOnlineStore` (Bigtable)** | `5–10 ms` | ✅ Yes | ❌ No | High-frequency streaming write updates + massive row scale | Sub-2ms tail SLA required |
| **Legacy `EntityType` Featurestore** | `6–12 ms` | ❌ No (Dual write) | ❌ No | Legacy v1 migrations only | All greenfield projects |
| **In-Container `CPR` / `Pipeline`** | `< 0.5 ms` | ✅ Stateless | ❌ No | Request-local math/string transforms (`StandardScaler`, `OneHotEncoder`) | Historical aggregations (e.g. `30d_user_spend`) |

### 2. Vector Search & Retrieval Options
| Option | Payload Storage | Auto-Embeddings | Hybrid RRF + Reranker | Best For | Avoid When |
|---|---|---|---|---|---|
| **Agent Retrieval (`Vector Search 2.0`)** | ✅ Unified `DataObject` | ✅ Gemini Native | ✅ Native RRF + `VertexRanker` | Modern RAG, agentic retrieval & metadata-filtered semantic search | Legacy ScaNN-only pipelines |
| **Vector Search 1.0 (`ScaNN`)** | ❌ ID + limited metadata | ❌ Bring-your-own | ⚠️ Manual token sparse/dense | 100M–1B+ pure vector ANN with external key-value store | Rapid prototyping without secondary DB |
| **`RagManagedDb` (Spanner)** | ✅ Managed Corpus | ✅ Managed | ✅ Managed | Regulated CMEK/HA enterprise document RAG | Custom non-RAG vector similarity |
| **BigQuery `VECTOR_SEARCH`** | ✅ Full SQL Table | ✅ `AI.GENERATE_EMBEDDING` | ❌ SQL post-filter | Analytical batch enrichment & million-row SQL joins | Sub-20ms online microservice calls |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Machine Learning Python SDK Reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref)
