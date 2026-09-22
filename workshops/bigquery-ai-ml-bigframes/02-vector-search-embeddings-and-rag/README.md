# 🧭 Module 02: Vector Search, Embeddings & Enterprise RAG in BigQuery


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Module 02: Vector Search, Embeddings & Enterprise RAG in BigQuery** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Module 02: Vector Search, Embeddings & Enterprise RAG in BigQuery**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 02: Vector Search, Embeddings & Enterprise RAG in BigQuery**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

Welcome to **Module 02** of the **BigQuery AI, BQML, Vector Search & BigFrames Workshop**!

In this module, you will master the complete semantic search and Retrieval-Augmented Generation (RAG) stack inside BigQuery: generating text, image, and multimodal embeddings (`AI.EMBED`, `AI.GENERATE_EMBEDDING`), configuring **Autonomous Embedding Generation** (`GENERATED ALWAYS AS (AI.EMBED(...)) STORED`), building `IVF` and ScaNN-powered `TREE_AH` vector indexes (`CREATE VECTOR INDEX`), running low-latency `VECTOR_SEARCH` and hybrid `AI.SEARCH`, and assembling an end-to-end PDF RAG pipeline in pure SQL.

---

## 🗺️ Module 02 Architecture & Learning Flow

```mermaid
flowchart LR
    subgraph L1["02.1 Text & Multimodal Embeddings"]
        A1["AI.EMBED (Scalar)"] --> A2["AI.GENERATE_EMBEDDING (TVF)"]
    end
    subgraph L2["02.2 Autonomous Embeddings"]
        B1["GENERATED ALWAYS AS (AI.EMBED) STORED"] --> B2["AI.SIMILARITY (Ad-Hoc Cosine)"]
    end
    subgraph L3["02.3 Vector Indexes (IVF vs TREE_AH)"]
        C1["CREATE VECTOR INDEX"] --> C2["STORING() & lexical_search_columns"]
    end
    subgraph L4["02.4 VECTOR_SEARCH & AI.SEARCH"]
        D1["VECTOR_SEARCH (ANN / Brute Force)"] --> D2["AI.SEARCH (VECTOR & HYBRID Modes)"]
    end
    subgraph L5["02.5 Enterprise PDF RAG Pipeline"]
        E1["GCS PDFs -> Chunks -> VECTOR_SEARCH"] --> E2["Grounded AI.GENERATE Answer"]
    end
    L1 --> L2 --> L3 --> L4 --> L5
```

---

## 📚 Sub-Module Catalog

| Sub-Module | Lesson Title | Folder | Key BigQuery Vector & RAG APIs |
| :---: | :--- | :--- | :--- |
| **02.1** | **Text, Image & Multimodal Embeddings** | [`01_text_and_multimodal_embeddings`](./01_text_and_multimodal_embeddings/README.md) | `AI.EMBED`, `AI.GENERATE_EMBEDDING`, `ML.GENERATE_EMBEDDING`, `text-embedding-005`, `multimodalembedding@001`, ONNX/TF embeddings. |
| **02.2** | **Autonomous Embedding Generation & `AI.SIMILARITY`** | [`02_autonomous_embedding_generation_and_similarity`](./02_autonomous_embedding_generation_and_similarity/README.md) | `GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE)` and pairwise `AI.SIMILARITY`. |
| **02.3** | **Vector Indexes (`IVF` vs `TREE_AH`) & Index Governance** | [`03_vector_indexes_ivf_tree_ah_and_governance`](./03_vector_indexes_ivf_tree_ah_and_governance/README.md) | `CREATE VECTOR INDEX`, `STORING(...)`, `lexical_search_columns`, `INFORMATION_SCHEMA.VECTOR_INDEXES`, `VECTOR_INDEX.STATISTICS`. |
| **02.4** | **`VECTOR_SEARCH` & Hybrid `AI.SEARCH`** | [`04_vector_search_and_hybrid_ai_search`](./04_vector_search_and_hybrid_ai_search/README.md) | `VECTOR_SEARCH` (`top_k`, `distance_type`, `fraction_lists_to_search`, `use_brute_force`) & `AI.SEARCH` (`mode => 'HYBRID'`). |
| **02.5** | **End-to-End Enterprise PDF RAG Pipeline** | [`05_end_to_end_enterprise_rag_pipeline`](./05_end_to_end_enterprise_rag_pipeline/README.md) | Complete RAG workflow combining PDF Object Tables, vector indexing, `VECTOR_SEARCH` retrieval, and grounded `AI.GENERATE`. |
