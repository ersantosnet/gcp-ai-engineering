# 01.4 — Multimodal Object Tables & Cloud Run Remote Functions

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Multimodal Object Tables & Cloud Run Remote Functions** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Multimodal Object Tables & Cloud Run Remote Functions**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Multimodal Object Tables & Cloud Run Remote Functions**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module**: [`01-generative-ai-and-managed-sql-functions`](../README.md)
> **Grounded Theme Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

## 1. Executive Summary
Analyzing unstructured PDFs, invoices, audio, and images stored in Google Cloud Storage using BigLake Object Tables (ObjectRef) with AI.GENERATE, and extending BigQuery SQL with custom Cloud Run Remote Functions.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    GCS["Cloud Storage Bucket<br/>(gs://bucket/invoices/*.pdf, *.png)"] --> OBJ["BigLake Object Table<br/>(uri, content_type, md5_hash, size)"]
    OBJ -->|"Multimodal Prompt + ObjectRef"| GEN["AI.GENERATE / AI.GENERATE_TABLE<br/>(Gemini 2.5 Flash Multimodal)"]
    OBJ -->|"HTTP JSON Batch"| CR["Cloud Run Remote Function<br/>(Custom Python/Translation/OCR Microservice)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. BigLake Object Tables: Bringing Unstructured GCS Files into SQL
A **BigLake Object Table** is a read-only table index over unstructured objects in a Google Cloud Storage bucket (`gs://...`):
```sql
CREATE OR REPLACE EXTERNAL TABLE `bq_ai_workshop.invoice_pdfs_object_table`
WITH CONNECTION `DEFAULT`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
);
```
- Each row automatically exposes metadata columns (`uri`, `content_type`, `size`, `updated`, `md5_hash`, `metadata`) without copying the raw bytes into BigQuery storage.
- You can pass the object reference (`OBJ.GET_ACCESS_URL(ref, 'r')` or `STRUCT(uri, content_type)`) directly into `AI.GENERATE` or `AI.GENERATE_TABLE` for **multimodal visual/PDF extraction**!

### 2. Cloud Run Remote Functions (`REMOTE FUNCTION`)
When you need custom external API calls, specialized Python libraries, or real-time translation/enrichment services not native to SQL, `CREATE FUNCTION ... REMOTE WITH CONNECTION` sends vectorized JSON batches from BigQuery to a Cloud Run HTTP endpoint and returns the result column directly into your query.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Multimodal Object Tables & Cloud Run Remote Functions`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Run generative AI inference on Object Tables](https://docs.cloud.google.com/bigquery/docs/object-table-inference) | `object-table-inference` |
| [Process Object Tables with Remote Functions](https://docs.cloud.google.com/bigquery/docs/object-table-remote-function) | `object-table-remote-function` |
| [Work with Remote Functions in BigQuery](https://docs.cloud.google.com/bigquery/docs/remote-functions) | `remote-functions` |
| [Remote functions translation tutorial](https://docs.cloud.google.com/bigquery/docs/remote-functions-translation-tutorial) | `remote-functions-translation-tutorial` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
