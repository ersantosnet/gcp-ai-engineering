# 01.1 — Generative AI Overview, Connections & Remote Models

> **Module**: [`01-generative-ai-and-managed-sql-functions`](../README.md)
> **Grounded NotebookLM Partition**: `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

## 1. Executive Summary
Connecting BigQuery to Vertex AI endpoints using Cloud Resource Connections ('DEFAULT') and registering remote foundation, partner, tuned, and open models via CREATE MODEL ... REMOTE WITH CONNECTION.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    BQ["BigQuery Engine<br/>(SQL Query Coordinator)"] -->|"Uses IAM Service Account"| CONN["Cloud Resource Connection<br/>('DEFAULT' or us.vertex_conn)"]
    CONN -->|"Vertex AI Prediction API"| GEM["Vertex AI Endpoints<br/>(gemini-2.5-flash, gemini-2.5-pro, Claude, Llama)"]
    GEM -->|"Structured / Text Response"| BQ
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Architectural Foundations: How BigQuery Calls Vertex AI
BigQuery executes generative AI workloads without moving table data out of BigQuery storage:
1. **Zero-DDL Managed Connection (`'DEFAULT'`)**: Modern BigQuery AI functions (`AI.GENERATE`, `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.EMBED`) can use the built-in `'DEFAULT'` connection automatically or reference an explicit Cloud Resource Connection (`us.vertex_ai_conn`).
2. **Remote Model Entities (`CREATE MODEL ... REMOTE WITH CONNECTION`)**: When using table-valued functions like `AI.GENERATE_TABLE`, `AI.GENERATE_TEXT`, or `AI.GENERATE_EMBEDDING`, you register a lightweight metadata pointer in BigQuery (`CREATE OR REPLACE MODEL bq_ai_workshop.gemini_flash_model REMOTE WITH CONNECTION DEFAULT OPTIONS(endpoint = 'gemini-2.5-flash')`).
3. **Supported Model Families**:
   - **Google Gemini Models**: `gemini-2.5-flash`, `gemini-2.5-pro`.
   - **Partner & Open Models (MaaS / Vertex AI Model Garden)**: Anthropic Claude, Llama, Mistral (`bigqueryml-syntax-create-remote-model-open`).
   - **Supervised Tuned Models & Custom HTTPS Endpoints**: `bigqueryml-syntax-create-remote-model-tuned` and `bigqueryml-syntax-create-remote-model-https`.

### 2. Mandatory Syntax & Best Practices (`bigquery-ai-ml` Skill)
- Always use `CREATE SCHEMA IF NOT EXISTS bq_ai_workshop;` before creating models.
- Always specify `'DEFAULT'` for `REMOTE WITH CONNECTION DEFAULT` unless a custom connection is mandated by VPC-SC policy.
- Always inspect input tables with `ML.DESCRIBE_DATA` and `SELECT ... LIMIT 5` prior to invoking remote LLM endpoints.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Generative AI Overview, Connections & Remote Models`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation & NotebookLM References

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
