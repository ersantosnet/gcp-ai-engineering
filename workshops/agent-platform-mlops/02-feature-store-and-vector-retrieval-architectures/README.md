# 📦 Module 02: Feature Store Architectures (BigQuery-Native Optimized vs. Bigtable) & Vector Search (1.0 ScaNN vs. 2.0 Agent Retrieval)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Compare all 4 ways to engineer and serve features in production (BigQuery-native FeatureOnlineStore with Optimized vs. Bigtable serving, Legacy EntityType Featurestore, and In-Container CPR) and all 5 ways to index and retrieve vectors (Vector Search 1.0 ScaNN vs. Agent Retrieval 2.0 vs. FeatureOnlineStore Embeddings vs. RagManagedDb vs. BigQuery VECTOR_SEARCH).

## 🎯 Learning Objectives

By completing **Module 02: Feature Store Architectures (BigQuery-Native Optimized vs. Bigtable) & Vector Search (1.0 ScaNN vs. 2.0 Agent Retrieval)**, you will be able to:
1. Evaluate every competing architectural pattern on **Gemini Enterprise Agent Platform** for this MLOps domain using structured Pros/Cons/SLA/Cost decision matrices.
2. Execute the 4 hands-on sub-module demos (`demo.py` and `demo.ipynb`) and validate quantitative latency and TCO trade-offs.
3. Solve the 4 enterprise architecture & SDK engineering exercises (`exercise_and_solution.py`).

## 🛠️ Required Resources & Prerequisites

- **Local Execution (`--dry-run` Simulation Default):** Python `3.11+` (`uv` or `python3` with `pandas`, `numpy`, `matplotlib`). Runs in `<2 seconds` with $0 cloud cost.
- **Live GCP Sandbox (`--live` Mode):** Google Cloud Project with `aiplatform.googleapis.com` and `bigquery.googleapis.com` enabled.

---

## 🗺️ Sub-Modules in Module 02: Feature Store Architectures (BigQuery-Native Optimized vs. Bigtable) & Vector Search (1.0 ScaNN vs. 2.0 Agent Retrieval)

- **[`02.1 — Lesson 02.1: BigQuery-Native Feature Store — `FeatureGroup`, `FeatureView` & Point-in-Time Correctness`](./01_bq_native_feature_store_feature_groups_and_views/README.md)** ([`demo.py`](./01_bq_native_feature_store_feature_groups_and_views/demo.py) | [`demo.ipynb`](./01_bq_native_feature_store_feature_groups_and_views/demo.ipynb) | [`exercise_and_solution.py`](./01_bq_native_feature_store_feature_groups_and_views/exercise_and_solution.py))
- **[`02.2 — Lesson 02.2: Online Feature Serving Trade-Offs — `FeatureOnlineStore` (Optimized `<2ms` vs. Bigtable `~6ms`) vs. Legacy vs. In-Container CPR`](./02_online_feature_serving_bigtable_vs_optimized_vs_legacy/README.md)** ([`demo.py`](./02_online_feature_serving_bigtable_vs_optimized_vs_legacy/demo.py) | [`demo.ipynb`](./02_online_feature_serving_bigtable_vs_optimized_vs_legacy/demo.ipynb) | [`exercise_and_solution.py`](./02_online_feature_serving_bigtable_vs_optimized_vs_legacy/exercise_and_solution.py))
- **[`02.3 — Lesson 02.3: Vector Search 1.0 (ScaNN) — `TreeAH` vs. `BruteForce` & Batch Indexes vs. Streaming Indexes`](./03_vector_search_1_scann_batch_vs_streaming_indexes/README.md)** ([`demo.py`](./03_vector_search_1_scann_batch_vs_streaming_indexes/demo.py) | [`demo.ipynb`](./03_vector_search_1_scann_batch_vs_streaming_indexes/demo.ipynb) | [`exercise_and_solution.py`](./03_vector_search_1_scann_batch_vs_streaming_indexes/exercise_and_solution.py))
- **[`02.4 — Lesson 02.4: Agent Retrieval (Vector Search 2.0) vs. Vector Search 1.0 vs. `FeatureOnlineStore` vs. `RagManagedDb` vs. BigQuery`](./04_agent_retrieval_vector_search_2_vs_ragmanageddb_vs_bq/README.md)** ([`demo.py`](./04_agent_retrieval_vector_search_2_vs_ragmanageddb_vs_bq/demo.py) | [`demo.ipynb`](./04_agent_retrieval_vector_search_2_vs_ragmanageddb_vs_bq/demo.ipynb) | [`exercise_and_solution.py`](./04_agent_retrieval_vector_search_2_vs_ragmanageddb_vs_bq/exercise_and_solution.py))

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Agent Platform Pipelines Introduction](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/pipelines/introduction)
- [Agent Retrieval (Vector Search 2.0)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview)
