# 01.5 — Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization**.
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
Auditing prompt token volume prior to LLM execution using AI.COUNT_TOKENS, pushing SQL predicates below generative operators, deduplicating repeated inputs, and enforcing enterprise privacy and slot governance.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    RAW["10M Raw Table Rows"] -->|"1. SQL Predicate Pushdown & Deduplication"| DEDUP["15,000 Unique Prompts"]
    DEDUP -->|"2. Pre-Flight Token Audit"| TOK["AI.COUNT_TOKENS(...)<br/>Estimate Total Input Tokens & Cost"]
    TOK -->|"3. Approved Batch Execution"| GEN["AI.GENERATE / AI.CLASSIFY<br/>(gemini-3.8-flash)"]
    GEN -->|"4. Join Back to 10M Rows"| FINAL["Enriched Fact Table"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. The Golden Rules of Generative SQL Cost & Latency Optimization
Running `AI.GENERATE` naively over 10 million un-filtered rows will invoke 10 million Vertex AI requests. Production AI Engineers apply 4 patterns documented in `control-genai-costs` and `optimize-ai-functions`:

1. **Pre-Flight Token Auditing (`AI.COUNT_TOKENS`)**:
   - Before executing a heavy `AI.GENERATE` job, run `AI.COUNT_TOKENS` to measure exact token volume and estimate Vertex AI billing:
     ```sql
     SELECT
       COUNT(*) AS row_count,
       SUM(AI.COUNT_TOKENS(CONCAT('Summarize: ', ticket_text), endpoint => 'gemini-3.8-flash')) AS total_input_tokens
     FROM `bq_ai_workshop.support_tickets`;
     ```
2. **Deduplicate & Materialize Common Inputs Before Calling LLMs**:
   - If 500,000 order rows share only 2,000 distinct `product_description` strings, run `SELECT DISTINCT product_description` in a CTE, apply `AI.GENERATE` to the 2,000 unique strings (`99.6%` cost reduction!), and `JOIN` the result back.
3. **Push Cheap SQL Filters (`WHERE`, `REGEXP_CONTAINS`) Below `AI.IF` / `AI.GENERATE`**:
   - Filter by date partition, customer tier (`WHERE arr_usd >= 50000`), and non-null length before invoking semantic LLM predicates.
4. **Right-Size the Endpoint**:
   - Default to `gemini-3.8-flash` for high-throughput classification, extraction, and scoring; reserve `gemini-4-argon` for complex multi-document reasoning.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Token Estimation (AI.COUNT_TOKENS), Cost Control & Optimization`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [AI.COUNT_TOKENS syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-count-tokens) | `reference/standard-sql/bigqueryml-syntax-ai-count-tokens` |
| [Control Generative AI costs in BigQuery](https://docs.cloud.google.com/bigquery/docs/control-genai-costs) | `control-genai-costs` |
| [Optimize AI functions in BigQuery](https://docs.cloud.google.com/bigquery/docs/optimize-ai-functions) | `optimize-ai-functions` |
| [Gemini in BigQuery security, privacy, and compliance](https://docs.cloud.google.com/bigquery/docs/gemini-security-privacy-compliance) | `gemini-security-privacy-compliance` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
