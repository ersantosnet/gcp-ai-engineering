# 01.2 — AI.GENERATE, AI.GENERATE_TABLE & Typed Scalar Outputs

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **— AI.GENERATE, AI.GENERATE_TABLE & Typed Scalar Outputs** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **— AI.GENERATE, AI.GENERATE_TABLE & Typed Scalar Outputs**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **— AI.GENERATE, AI.GENERATE_TABLE & Typed Scalar Outputs**.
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
Extracting strongly-typed BigQuery STRUCTs, tables, booleans, integers, and floats from unstructured text using AI.GENERATE(output_schema), AI.GENERATE_TABLE, AI.GENERATE_TEXT, AI.GENERATE_BOOL, AI.GENERATE_INT, and AI.GENERATE_DOUBLE.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart TD
    IN["Unstructured Input Column<br/>(support_tickets.ticket_text)"] --> G1["Scalar AI.GENERATE<br/>output_schema => 'urgency STRING, sla_hours INT64'"]
    IN --> G2["Table-Valued AI.GENERATE_TABLE<br/>FROM AI.GENERATE_TABLE(MODEL, (SELECT prompt...))"]
    IN --> G3["Typed Scalars<br/>AI.GENERATE_BOOL / AI.GENERATE_INT / AI.GENERATE_DOUBLE"]
    G1 --> OUT["Strongly Typed BigQuery Columns<br/>(Zero JSON Regex Parsing Needed!)"]
    G2 --> OUT
    G3 --> OUT
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Scalar vs. Table-Valued Generative AI Functions
BigQuery provides two complementary patterns for structured extraction:
1. **Scalar `AI.GENERATE` with `output_schema`**:
   - Invoked directly inside a `SELECT` projection list:
     ```sql
     SELECT
       ticket_id,
       AI.GENERATE(
         CONCAT('Extract urgency and root cause from: ', ticket_text),
         connection_id => 'DEFAULT',
         endpoint => 'gemini-2.5-flash',
         output_schema => 'urgency STRING, root_cause STRING, requires_engineering BOOL'
       ) AS extracted
     FROM `bq_ai_workshop.support_tickets`;
     ```
   - Returns a strongly typed BigQuery `STRUCT` with `.urgency`, `.root_cause`, `.requires_engineering`, and `.full_response`.
2. **Table-Valued `AI.GENERATE_TABLE` (Must Be Placed in `FROM` Clause)**:
   - Requires a registered remote `MODEL` and an input subquery containing a column explicitly aliased as **`prompt`**, plus an `output_schema` string enclosed in quotes:
     ```sql
     SELECT ticket_id, urgency, estimated_hours
     FROM AI.GENERATE_TABLE(
       MODEL `bq_ai_workshop.gemini_flash_remote`,
       (SELECT ticket_id, CONCAT('Analyze ticket: ', ticket_text) AS prompt FROM `bq_ai_workshop.support_tickets`),
       STRUCT('urgency STRING, estimated_hours INT64, summary STRING' AS output_schema)
     );
     ```
3. **Typed Scalar Shortcuts (`AI.GENERATE_BOOL`, `AI.GENERATE_INT`, `AI.GENERATE_DOUBLE`)**:
   - Purpose-built when a query only needs a single primitive return value (`BOOL`, `INT64`, or `FLOAT64`) for filtering or arithmetic calculations.

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `AI.GENERATE, AI.GENERATE_TABLE & Typed Scalar Outputs`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise_and_solution.sql`](./exercise_and_solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [AI.GENERATE syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate) | `reference/standard-sql/bigqueryml-syntax-ai-generate` |
| [AI.GENERATE_TEXT syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-text) | `reference/standard-sql/bigqueryml-syntax-ai-generate-text` |
| [AI.GENERATE_BOOL syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-bool) | `reference/standard-sql/bigqueryml-syntax-ai-generate-bool` |
| [AI.GENERATE_INT syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-int) | `reference/standard-sql/bigqueryml-syntax-ai-generate-int` |
| [AI.GENERATE_DOUBLE syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate-double) | `reference/standard-sql/bigqueryml-syntax-ai-generate-double` |
| [Generate text tutorial with Gemini](https://docs.cloud.google.com/bigquery/docs/generate-text-tutorial-gemini) | `generate-text-tutorial-gemini` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
