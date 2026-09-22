# 02.2 — Autonomous Embedding Generation & Ad-Hoc AI.SIMILARITY

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **— Autonomous Embedding Generation & Ad-Hoc AI.SIMILARITY** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **— Autonomous Embedding Generation & Ad-Hoc AI.SIMILARITY**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **— Autonomous Embedding Generation & Ad-Hoc AI.SIMILARITY**.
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
Eliminating manual embedding ETL pipelines by declaring GENERATED ALWAYS AS (AI.EMBED(...)) STORED OPTIONS(asynchronous = TRUE) columns on BigQuery tables, and computing zero-index pairwise semantic similarity with AI.SIMILARITY.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    INS["INSERT / MERGE / Streaming Rows<br/>into knowledge_base_auto_embed"] --> AUTO["BigQuery Background Daemon<br/>GENERATED ALWAYS AS (AI.EMBED(...)) STORED"]
    AUTO --> COL["content_embedding STRUCT<br/>(result ARRAY<FLOAT64>, status STRING)"]
    COL --> SIM["AI.SIMILARITY(text1, text2)<br/>or AI.SEARCH(TABLE, 'source_col', query)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Autonomous Embedding Generation (`GENERATED ALWAYS AS ... STORED`)
Maintaining embeddings manually when rows are inserted or updated (`INSERT`, `UPDATE`, `MERGE`, or Storage Write API streaming) traditionally requires complex scheduled jobs.
BigQuery's **Autonomous Embedding Generation** lets you declare a generated column directly in `CREATE TABLE` DDL:
```sql
CREATE OR REPLACE TABLE `bq_ai_workshop.kb_articles_autonomous` (
  doc_id STRING,
  title STRING,
  body STRING,
  body_embedding STRUCT<result ARRAY<FLOAT64>, status STRING>
    GENERATED ALWAYS AS (
      AI.EMBED(body, connection_id => 'DEFAULT', endpoint => 'text-embedding-005')
    ) STORED OPTIONS (asynchronous = TRUE)
);
```
- Whenever new rows arrive or `body` is updated, BigQuery asynchronously invokes `AI.EMBED` in the background and populates `body_embedding.result`!

### 2. Zero-Index Pairwise Cosine Similarity (`AI.SIMILARITY`)
For ad-hoc comparisons between two strings or small filtered subsets (`< 500` rows), `AI.SIMILARITY(content1, content2, endpoint => 'text-embedding-005')` embeds both inputs on the fly and returns their scalar cosine similarity (`-1.0` to `1.0`).

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Autonomous Embedding Generation & Ad-Hoc AI.SIMILARITY`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Autonomous embedding generation in BigQuery](https://docs.cloud.google.com/bigquery/docs/autonomous-embedding-generation) | `autonomous-embedding-generation` |
| [AI.SIMILARITY syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-similarity) | `reference/standard-sql/bigqueryml-syntax-ai-similarity` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
