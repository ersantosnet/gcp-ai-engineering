# 🔍 Vector Search Topologies: Vector Search 1.0 (ScaNN) vs. Agent Retrieval (2.0) vs. RagManagedDb vs. BigQuery

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Understanding the structural data flow and resource boundaries between competing **Gemini Enterprise Agent Platform** services prevents costly re-architectures and SLA violations.

---

## 🏛️ System Topology Diagram

```mermaid
flowchart TD
    subgraph VS2["Option 1: Agent Retrieval (Vector Search 2.0)"]
        DOC["Raw Text + Structured Metadata"] --> COL["Collection & DataObject<br/>(Unified Vector + Payload Storage)"]
        COL --> AUTO["Gemini Auto-Embeddings"]
        COL --> RRF["Hybrid Search (Dense + Sparse RRF)<br/>+ Server-Side VertexRanker"]
    end

    subgraph VS1["Option 2: Vector Search 1.0 (ScaNN IndexEndpoint)"]
        EMB["Pre-Computed Float Embeddings"] --> SCANN["ScaNN TreeAH Index<br/>(Batch Index vs Streaming Index)"]
        SCANN --> ID_OUT["Returns Neighbor IDs Only<br/>(Requires Secondary DB Lookup)"]
    end

    subgraph RAGDB["Option 3: RagManagedDb (Spanner-Backed) & Option 4: BigQuery VECTOR_SEARCH"]
        SPAN["RagManagedDb (Cloud Spanner)<br/>Transactional HA + CMEK"]
        BQV["BigQuery VECTOR_SEARCH<br/>(Analytical Batch SQL RAG)"]
    end
```

---

## ⚖️ Architectural Trade-Off & Decision Matrix

| Dimension | Agent Retrieval (`Vector Search 2.0`) | Vector Search 1.0 (`ScaNN`) | `RagManagedDb` (Spanner) | BigQuery `VECTOR_SEARCH` |
|---|---|---|---|---|
| **Storage Architecture** | **Unified `Collection` & `DataObject` (Vectors + JSON Payload)** | Vector IDs + restricted filter tokens (`embedding_metadata`) | Managed Regional Cloud Spanner | Native BigQuery Columnar Table |
| **Embedding Generation** | **Automatic (`Gemini Auto-Embeddings`) or Bring-Your-Own** | Bring-Your-Own (`float[]` / sparse) | Automatic via RAG Engine | `AI.GENERATE_EMBEDDING` SQL |
| **Hybrid Search & Reranking** | **Native Dense + Sparse RRF + `VertexRanker`** | Manual hybrid token weighting, client rerank | Managed via `ragCorpora` | SQL `VECTOR_SEARCH` + filter |
| **Latency & QPS Profile** | **~5–12 ms p99**, high online QPS | **~2–6 ms p99**, extreme 100k+ QPS | **~10–20 ms p99**, strong consistency | **300–900 ms**, analytical batch |
| **When to Choose** | New AI/ML applications needing payload storage, auto-embeddings & RRF | Ultra-scale (>100M vectors) pure ANN where payload lives in Bigtable/Redis | Regulated enterprise RAG requiring Spanner HA & CMEK | Offline enrichment & SQL analytics |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Platform Terminology & Vertex AI Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
