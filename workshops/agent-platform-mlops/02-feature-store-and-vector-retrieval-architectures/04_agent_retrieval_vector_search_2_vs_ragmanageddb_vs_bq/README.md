# 🏛️ Lesson 02.4: Agent Retrieval (Vector Search 2.0) vs. Vector Search 1.0 vs. `FeatureOnlineStore` vs. `RagManagedDb` vs. BigQuery

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

With the introduction of **Agent Retrieval (formerly Vector Search 2.0)** alongside **Vector Search 1.0 (ScaNN)**, **`FeatureOnlineStore` Embeddings**, **`RagManagedDb` (Spanner)**, and **BigQuery `VECTOR_SEARCH`**, architects have 5 distinct vector engines on Google Cloud. Understanding unified payload storage (`DataObject`), Gemini Auto-Embeddings, and Hybrid RRF + `VertexRanker` is essential for picking the right engine.

---

## 🎯 Learning Objectives

By completing **Lesson 02.4: Agent Retrieval (Vector Search 2.0) vs. Vector Search 1.0 vs. `FeatureOnlineStore` vs. `RagManagedDb` vs. BigQuery**, you will be able to:
1. **Compare All Platform Options ("More Than One Way To Do It"):** Analyze the architectural trade-offs, p99 latency SLAs, throughput ceilings, and monthly cost models across all 5 options on **Gemini Enterprise Agent Platform**.
2. **Write Production SDK Configurations:** Implement clean `google.cloud.aiplatform` and `kfp` configurations via [`demo.py`](./demo.py) and [`demo.ipynb`](./demo.ipynb).
3. **Verify Architectural Decisions Quantitatively:** Complete the hands-on engineering challenge in [`exercise.py`](./exercise.py) & [`solution.py`](./solution.py).

---

## 🛠️ Required Resources & Prerequisites

- **Local Simulation Mode (`--dry-run` Default — 100% Free):**
  - Python `3.11+` (`pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` locally without incurring cloud billing.
- **Live Google Cloud Mode (`--live` Optional):**
  - GCP Project with `aiplatform.googleapis.com` enabled and Application Default Credentials (`gcloud auth application-default login`).

---

## 🏛️ Architectural Topology & Decision Flow

```mermaid
flowchart TD
    DEC["Architectural Decision:<br/>02.4"] --> OPT1["Option 1:<br/>Agent Retrieval (`Vector Search 2.0`)"]
    DEC["Architectural Decision:<br/>02.4"] --> OPT2["Option 2:<br/>Vector Search 1.0 (`ScaNN`)"]
    DEC["Architectural Decision:<br/>02.4"] --> OPT3["Option 3:<br/>`FeatureOnlineStore` (Optimized Embedding Search)"]
    DEC["Architectural Decision:<br/>02.4"] --> OPT4["Option 4:<br/>`RagManagedDb` (Cloud Spanner-Backed RAG)"]
    DEC["Architectural Decision:<br/>02.4"] --> OPT5["Option 5:<br/>BigQuery `VECTOR_SEARCH` (`TreeAH` / `IVF`)"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Agent Retrieval (`Vector Search 2.0`)** | `Collection` + `DataObject` (`vectorsearch_v1beta`) | **~5 – 12 ms p99** | Serverless Collection storage + query ops | **Unified vector + full JSON payload storage** (no second DB lookup!), **Gemini Auto-Embeddings**, native **Hybrid Search (Dense + Sparse RRF)** + server-side **`VertexRanker`** | Slightly higher per-query latency than raw ID-only ScaNN 1.0 at billion scale | Modern semantic search, RAG, multimodal retrieval, and agentic memory requiring rich JSON filtering & reranking |
| **Vector Search 1.0 (`ScaNN`)** | `MatchingEngineIndex` + `IndexEndpoint` | **~2 – 6 ms p99** | Dedicated `IndexEndpoint` VM replica hourly rate | Extreme 100k+ QPS pure vector ANN speed at 100M–1B+ scale | Stores only `datapoint_id` + small `embedding_metadata`; requires secondary Bigtable/Firestore/BQ lookup for full text | Ultra-high-QPS recommendation candidate generation (`Retrieval Stage 1`) |
| **`FeatureOnlineStore` (Optimized Embedding Search)** | `FeatureView` with `index_config` | **~2 – 4 ms p99** | Included in `FeatureOnlineStore` node cost | Combines **entity scalar feature lookup + nearest-neighbor embedding search in one service** synced from BigQuery | Scoped to entity-keyed BigQuery `FeatureGroup` tables | Two-tower recommendation systems & fraud models needing both user features and item ANN in one call |
| **`RagManagedDb` (Cloud Spanner-Backed RAG)** | `RagCorpus` with `RagManagedDbConfig` | **~10 – 20 ms p99** | Managed Spanner edition tier (`Basic` / `Enterprise`) | Regional Spanner high availability, transactional consistency, native CMEK, and automatic document chunking | Opinionated around RAG document chunks (`RagFile`) | Regulated enterprise RAG knowledge bases requiring Spanner HA & CMEK compliance |
| **BigQuery `VECTOR_SEARCH` (`TreeAH` / `IVF`)** | In-Warehouse SQL Function | **300 – 900 ms** | BigQuery SQL slot/bytes scanned ($0 idle cost) | Zero data movement, joins 10M+ vectors directly with petabyte SQL tables in one query | Analytical query latency (`~500ms`) is too high for synchronous `<20ms` microservice APIs | Batch semantic enrichment, entity deduplication, and analytical SQL RAG |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

# Agent Retrieval (Vector Search 2.0) Collection with Gemini Auto-Embeddings & Hybrid RRF
collection_spec = {
    "name": "projects/enterprise-mlops-prod/locations/us-central1/collections/enterprise_knowledge_v2",
    "vector_schema": {
        "dense_embedding": {"dimensions": 768, "auto_embedding_config": {"model_id": "gemini-embedding-001"}},
        "sparse_embedding": {"bm25_config": {}},
    },
    "ranking_config": {"vertex_ranker": {"model": "semantic-ranker-512@latest"}},
}
```

---

## 🧪 Hands-On Files in This Sub-Module

| File | Purpose | How to Run |
| :--- | :--- | :--- |
| **[`demo.py`](./demo.py)** | Quantitative Multi-Option Trade-Off Simulator, Headless Matplotlib Chart Generator & SDK Blueprint | `python3 demo.py --dry-run` |
| **[`demo.ipynb`](./demo.ipynb)** | Interactive Jupyter Notebook with Trade-Off DataFrames, Visualizations, `df_exercise` & `df_solution` | Open in Jupyter / Colab Enterprise / VS Code |
| **[`exercise.py`](./exercise.py) & [`solution.py`](./solution.py)** | Enterprise SLA & TCO Architecture Selection Challenge + Verified Reference Solution | `python3 solution.py` |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

| Documentation Guide / API Reference | Official URL |
| :--- | :--- |
| **Agent Retrieval (Vector Search 2.0) Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview) |
| **Hybrid Search & Reciprocal Rank Fusion in Vector Search 2.0** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/hybrid-search](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/hybrid-search) |
| **Vector Search 2.0 Collections & Data Objects REST Reference** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/reference/rest](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/reference/rest) |
| **RAG Engine & RagManagedDb Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview) |
