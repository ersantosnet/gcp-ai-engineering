# 02.3 — Vector Indexes (IVF vs TREE_AH), STORING Columns & Index Governance

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Vector Indexes (IVF vs TREE_AH), STORING Columns & Index Governance** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Vector Indexes (IVF vs TREE_AH), STORING Columns & Index Governance**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Vector Indexes (IVF vs TREE_AH), STORING Columns & Index Governance**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`02-vector-search-embeddings-and-rag`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

## 1. Executive Summary
Accelerating Approximate Nearest Neighbor (ANN) vector search over millions of embeddings using CREATE VECTOR INDEX (IVF and Google ScaNN TREE_AH), pre-storing payload columns with STORING(), enabling hybrid search via lexical_search_columns, and auditing index coverage in INFORMATION_SCHEMA.VECTOR_INDEXES.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart TD
    EMB["Base Table with Embeddings<br/>(>= 5,000 rows for ANN Index Build)"] --> IDX["CREATE VECTOR INDEX<br/>STORING(title, category)<br/>OPTIONS(index_type='TREE_AH', distance_type='COSINE')"]
    IDX --> IVF["IVF Index<br/>(Inverted File Centroid Lists)"]
    IDX --> TAH["TREE_AH Index<br/>(Google ScaNN Asymmetric Hashing)"]
    IDX --> INF["INFORMATION_SCHEMA.VECTOR_INDEXES<br/>coverage_percentage & VECTOR_INDEX.STATISTICS"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Choosing Between `IVF` and `TREE_AH` Vector Indexes
BigQuery supports two Approximate Nearest Neighbor (ANN) vector index algorithms:

| Feature / Option | `IVF` (Inverted File) | `TREE_AH` (Google ScaNN Tree + Asymmetric Hashing) |
| :--- | :--- | :--- |
| **Algorithm** | $k$-means clustering of embeddings into `num_lists` inverted lists | Multi-level quantization tree with asymmetric product quantization |
| **Best For** | Medium-sized datasets (`5,000` to `10M` vectors), fast index build | Large-scale production RAG (`1M` to `100M+` vectors), high query QPS |
| **Key Tuning Option** | `ivf_options = '{"num_lists": 500}'` | `tree_ah_options = '{"leaf_node_embedding_count": 1000, "normalization_type": "L2"}'` |
| **Minimum Table Size** | `5,000` rows (smaller tables automatically use exact brute-force) | `5,000` rows |

### 2. Crucial Performance Optimization: `STORING(...)` & `lexical_search_columns`
- **`STORING(col1, col2)`**: Embeds payload metadata columns directly inside the vector index leaves so `VECTOR_SEARCH` never has to perform a random base-table row lookup after finding the top-$k$ nearest neighbors!
- **`lexical_search_columns = ['title', 'article_excerpt']`**: Enables combined keyword + vector **Hybrid Search** via `AI.SEARCH(..., mode => 'HYBRID')`.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Vector Indexes (IVF vs TREE_AH), STORING Columns & Index Governance`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Introduction to vector indexes in BigQuery](https://docs.cloud.google.com/bigquery/docs/vector-index-intro) | `vector-index-intro` |
| [Create and manage vector indexes](https://docs.cloud.google.com/bigquery/docs/vector-index) | `vector-index` |
| [INFORMATION_SCHEMA.VECTOR_INDEXES view](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-indexes) | `information-schema-vector-indexes` |
| [INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS view](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-index-columns) | `information-schema-vector-index-columns` |
| [INFORMATION_SCHEMA.VECTOR_INDEX_OPTIONS view](https://docs.cloud.google.com/bigquery/docs/information-schema-vector-index-options) | `information-schema-vector-index-options` |
| [VECTOR_INDEX functions reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/vectorindex_functions) | `reference/standard-sql/vectorindex_functions` |
| [Audit logs: VectorIndexCreation.Reason](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexCreation.Reason) | `reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexCreation.Reason` |
| [Audit logs: VectorIndexChange.Reason](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexChange.Reason) | `reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexChange.Reason` |
| [Audit logs: VectorIndexDeletion.Reason](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexDeletion.Reason) | `reference/auditlogs/rest/Shared.Types/BigQueryAuditMetadata.VectorIndexDeletion.Reason` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
