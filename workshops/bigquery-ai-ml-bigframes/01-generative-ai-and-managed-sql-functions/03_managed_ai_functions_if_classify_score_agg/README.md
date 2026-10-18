# 01.3 — Managed AI Functions: AI.IF, AI.CLASSIFY, AI.SCORE & AI.AGG

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Managed AI Functions: AI.IF, AI.CLASSIFY, AI.SCORE & AI.AGG** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Managed AI Functions: AI.IF, AI.CLASSIFY, AI.SCORE & AI.AGG**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Managed AI Functions: AI.IF, AI.CLASSIFY, AI.SCORE & AI.AGG**.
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
Writing expressive semantic SQL queries using BigQuery's managed AI operators: WHERE AI.IF((instr, col)) for natural-language predicates, GROUP BY AI.CLASSIFY(...) for taxonomy bucketing, ORDER BY AI.SCORE((rubric, col)) for rubric ranking, and AI.AGG(...) for multi-row synthesis.

---

## 2. Architecture & Execution Flow

```mermaid
flowchart LR
    T["Raw Table Rows<br/>(Reviews / Support Tickets)"] --> IF["WHERE AI.IF(ticket_text, 'mentions index performance or OOM')"]
    IF --> CL["GROUP BY AI.CLASSIFY(ticket_text, ['Indexing', 'Forecasting', 'Memory', 'IAM'])"]
    IF --> SC["ORDER BY AI.SCORE(ticket_text, 'Rate urgency from 1 to 100') DESC"]
    CL --> AGG["SELECT AI.AGG(ticket_text, 'Summarize top engineering blockers')"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Why Managed AI Functions Transform Analytical SQL
Traditional SQL requires exact substring matches (`LIKE '%OOM%'`) or regexes that miss semantic paraphrases. BigQuery's **Managed AI Functions** embed semantic reasoning directly into standard SQL clauses while BigQuery automatically selects and batches the underlying Vertex AI model:

| Managed Function | Target SQL Clause | Return Type | Primary Engineering Use Case |
| :--- | :--- | :--- | :--- |
| **`AI.IF`** | `WHERE` / `CASE WHEN` | `BOOL` | Natural-language semantic filtering (`WHERE AI.IF(body, 'describes a supply chain delay')`) |
| **`AI.CLASSIFY`** | `SELECT` / `GROUP BY` | `STRING` | Zero-shot classification into a fixed array of allowed categories (`['Billing', 'Technical Bug', 'Feature Request']`) |
| **`AI.SCORE`** | `SELECT` / `ORDER BY` | `FLOAT64` | Continuous rubric scoring (`ORDER BY AI.SCORE(review, 'Rate customer frustration 0 to 10') DESC`) |
| **`AI.AGG`** | `SELECT ... GROUP BY` | `STRING` | Multi-row semantic aggregation & executive synthesis across grouped rows (replaces manual `STRING_AGG` + subquery prompts) |

---

## 4. Hands-On Deliverables in This Sub-Module

1. **[`demo.sql`](./demo.sql)** — Complete, runnable BigQuery GoogleSQL script demonstrating `Managed AI Functions: AI.IF, AI.CLASSIFY, AI.SCORE & AI.AGG`.
2. **[`demo.py`](./demo.py)** — Python / BigFrames runner supporting `--dry-run` (offline validation on Cloudtop) and `--live --project <PROJECT_ID>`.
3. **[`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql)** — Hands-on practice exercise with starter `TODO` blocks and the full reference solution.

---

## Official BigQuery Documentation References

| Official Documentation Guide / Syntax Reference | Path Slug in `BigQuery Docs — P1` |
| :--- | :--- |
| [AI.IF syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-if) | `reference/standard-sql/bigqueryml-syntax-ai-if` |
| [AI.CLASSIFY syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify) | `reference/standard-sql/bigqueryml-syntax-ai-classify` |
| [AI.SCORE syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-score) | `reference/standard-sql/bigqueryml-syntax-ai-score` |
| [AI.AGG syntax reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-agg) | `reference/standard-sql/bigqueryml-syntax-ai-agg` |


### Interactive Notebook
- [`demo.ipynb`](./demo.ipynb) — BigQuery Studio / Colab Enterprise Interactive Lab Notebook.
