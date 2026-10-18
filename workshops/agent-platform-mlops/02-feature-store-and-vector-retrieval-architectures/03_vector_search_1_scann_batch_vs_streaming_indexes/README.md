# 🏛️ Lesson 02.3: Vector Search 1.0 (ScaNN) — `TreeAH` vs. `BruteForce` & Batch Indexes vs. Streaming Indexes

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Google's **ScaNN (Scalable Nearest Neighbors)** algorithm powers billion-scale vector search across Google Search and YouTube. In Vector Search 1.0 (`MatchingEngineIndex`), choosing between `TreeAH` (Asymmetric Hashing) vs. `BruteForce` and **Batch Update** vs. **Streaming Update** determines your recall-vs-latency frontier and index update freshness.

---

## 🎯 Learning Objectives

By completing **Lesson 02.3: Vector Search 1.0 (ScaNN) — `TreeAH` vs. `BruteForce` & Batch Indexes vs. Streaming Indexes**, you will be able to:
1. **Compare All Platform Options ("More Than One Way To Do It"):** Analyze the architectural trade-offs, p99 latency SLAs, throughput ceilings, and monthly cost models across all 3 options on **Gemini Enterprise Agent Platform**.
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
    DEC["Architectural Decision:<br/>02.3"] --> OPT1["Option 1:<br/>Vector Search 1.0 — ScaNN `TreeAH` Batch Index"]
    DEC["Architectural Decision:<br/>02.3"] --> OPT2["Option 2:<br/>Vector Search 1.0 — ScaNN `TreeAH` Streaming Index"]
    DEC["Architectural Decision:<br/>02.3"] --> OPT3["Option 3:<br/>Vector Search 1.0 — Exact `BruteForce` Index"]
```

---

## ⚖️ Multi-Option Trade-Off & Comparison Matrix ("More Than One Way To Do It")

| Option / Approach | SDK / Resource Abstraction | Latency / Performance Profile | Cost Model | ✅ Pros | ⚠️ Cons / Trade-Offs | 🎯 When to Choose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Vector Search 1.0 — ScaNN `TreeAH` Batch Index** | `MatchingEngineIndex` (`IndexUpdateMethod.BATCH_UPDATE`) | **2.5 – 5.0 ms p99** at 95%+ recall | Lowest per-replica serving cost (compressed quantization) | Highest QPS per dollar for 10M–1B+ vectors, quantization compresses memory footprint by 4x–8x | Updates require full or delta background compaction rebuilds (minutes to hours) | Large catalog embeddings updated nightly or hourly via batch pipelines |
| **Vector Search 1.0 — ScaNN `TreeAH` Streaming Index** | `MatchingEngineIndex` (`IndexUpdateMethod.STREAM_UPDATE`) | **3.5 – 6.5 ms p99** | Slightly higher memory overhead for uncompacted buffer + stream ingestion fee | Real-time `upsert_datapoints` / `remove_datapoints` visible within seconds | Requires periodic background compaction; returns IDs + limited `embedding_metadata` | Real-time news, fraud patterns, or user session embeddings requiring sub-second freshness |
| **Vector Search 1.0 — Exact `BruteForce` Index** | `BruteForceConfig` | 15 – 80 ms (scales $O(N)$) | Small shard footprint for `<100k` vectors | **100.0% exact recall guarantee** (ground-truth evaluation baseline), zero hyperparameter tuning (`leaf_node_embedding_count`) | Latency degrades linearly above ~200k vectors | Small high-precision datasets (`<100k` vectors) or ground-truth Recall@K evaluation benchmarking |

---

## 💻 Production SDK Configuration Blueprint

```python
from google.cloud import aiplatform

scann_streaming_index = aiplatform.MatchingEngineIndex.create_tree_ah_index(
    display_name="product-catalog-scann-stream",
    dimensions=768,
    approximate_neighbors_count=50,
    distance_measure_type="DOT_PRODUCT_DISTANCE",
    leaf_node_embedding_count=1000,
    leaf_nodes_to_search_percent=7,
    index_update_method="STREAM_UPDATE",
)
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
| **Vector Search 1.0 (ScaNN) Overview** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/overview) |
| **Create and Manage Vector Search Indexes** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/create-manage-index](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/create-manage-index) |
| **Configure ScaNN Index Parameters** | [https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/configure-index](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/configure-index) |
