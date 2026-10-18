# 01.1 — Generative AI Overview, Connections & Remote Models

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Generative AI Overview, Connections & Remote Models** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Generative AI Overview, Connections & Remote Models**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Generative AI Overview, Connections & Remote Models**.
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
Connecting BigQuery to Vertex AI endpoints using Cloud Resource Connections ('DEFAULT') and registering remote foundation, partner, tuned, and open models via CREATE MODEL ... REMOTE WITH CONNECTION.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    BQ["BigQuery Engine<br/>(SQL Query Coordinator)"] -->|"Uses IAM Service Account"| CONN["Cloud Resource Connection<br/>('DEFAULT' or us.vertex_conn)"]
    CONN -->|"Vertex AI Prediction API"| GEM["Vertex AI Endpoints<br/>(gemini-3.8-flash, gemini-4-argon, Claude, Llama)"]
    GEM -->|"Structured / Text Response"| BQ
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Architectural Foundations: How BigQuery Calls Vertex AI
BigQuery executes generative AI workloads without moving table data out of BigQuery storage:
1. **Zero-DDL Managed Connection (`'DEFAULT'`)**: Modern BigQuery AI functions (`AI.GENERATE`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.EMBED`) can use the built-in `'DEFAULT'` connection automatically or reference an explicit Cloud Resource Connection (`us.vertex_ai_conn`).
2. **Remote Model Entities (`CREATE MODEL ... REMOTE WITH CONNECTION`)**: When using table-valued functions like `AI.GENERATE_TABLE`, `AI.GENERATE_TEXT`, or `AI.GENERATE_EMBEDDING`, you register a lightweight metadata pointer in BigQuery (`CREATE OR REPLACE MODEL bq_ai_workshop.gemini_flash_model REMOTE WITH CONNECTION DEFAULT OPTIONS(endpoint = 'gemini-3.8-flash')`).
3. **Supported Model Families**:
   - **Google Gemini Models**: `gemini-3.8-flash`, `gemini-4-argon`.
   - **Partner & Open Models (MaaS / Vertex AI Model Garden)**: Anthropic Claude, Llama, Mistral (`bigqueryml-syntax-create-remote-model-open`).
   - **Supervised Tuned Models & Custom HTTPS Endpoints**: `bigqueryml-syntax-create-remote-model-tuned` and `bigqueryml-syntax-create-remote-model-https`.

### 2. Mandatory Syntax & Best Practices (`bigquery-ai-ml` Skill)
- Always use `CREATE SCHEMA IF NOT EXISTS bq_ai_workshop;` before creating models.
- Use `REMOTE WITH CONNECTION DEFAULT` in `CREATE MODEL ... REMOTE` DDL, and **omit** `connection_id` in scalar/TVF `AI.*` calls (`AI.GENERATE`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.EMBED`) so BigQuery uses the project's default connection automatically (passing the literal string `connection_id => 'DEFAULT'` raises `Invalid connection_id 'DEFAULT'`). Pass an explicit `connection_id => 'LOCATION.CONNECTION_ID'` (e.g., `'us.vertex_ai_conn'`) only when required by VPC Service Controls or a custom IAM Service Account.
- Always inspect input tables with `ML.DESCRIBE_DATA` and `SELECT ... LIMIT 5` prior to invoking remote LLM endpoints.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Generative AI Overview, Connections & Remote Models`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [Generative AI overview in BigQuery](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview) | `generative-ai-overview` |
| [Introduction to AI in BigQuery](https://docs.cloud.google.com/bigquery/docs/ai-introduction) | `ai-introduction` |
| [Gemini in BigQuery overview](https://docs.cloud.google.com/bigquery/docs/gemini-overview) | `gemini-overview` |
| [Set up Gemini in BigQuery](https://docs.cloud.google.com/bigquery/docs/gemini-set-up) | `gemini-set-up` |
| [Gemini supported locations](https://docs.cloud.google.com/bigquery/docs/gemini-locations) | `gemini-locations` |
| [Permissions for AI functions](https://docs.cloud.google.com/bigquery/docs/permissions-for-ai-functions) | `permissions-for-ai-functions` |
| [Remote model tutorial in BigQuery ML](https://docs.cloud.google.com/bigquery/docs/bigquery-ml-remote-model-tutorial) | `bigquery-ml-remote-model-tutorial` |
| [CREATE MODEL for remote Vertex AI Services](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-service) | `reference/standard-sql/bigqueryml-syntax-create-remote-model-service` |
| [CREATE MODEL for open models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-open) | `reference/standard-sql/bigqueryml-syntax-create-remote-model-open` |
| [CREATE MODEL for tuned models](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-tuned) | `reference/standard-sql/bigqueryml-syntax-create-remote-model-tuned` |
| [CREATE MODEL for custom HTTPS endpoints](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-remote-model-https) | `reference/standard-sql/bigqueryml-syntax-create-remote-model-https` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
