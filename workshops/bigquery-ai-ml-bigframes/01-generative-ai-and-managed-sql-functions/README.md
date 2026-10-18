# 🤖 Module 01: Generative AI & Managed LLM SQL Functions in BigQuery


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Module 01: Generative AI & Managed LLM SQL Functions in BigQuery** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Module 01: Generative AI & Managed LLM SQL Functions in BigQuery**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 01: Generative AI & Managed LLM SQL Functions in BigQuery**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

Welcome to **Module 01** of the **BigQuery AI, BQML, Vector Search & BigFrames Workshop**!

BigQuery integrates directly with **Vertex AI Foundation Models** (Gemini 2.5 Pro/Flash, Anthropic Claude, Llama, Mistral, and open models on Vertex AI) so data engineers and analysts can run zero-ETL generative inference, structured schema extraction, multimodal document inspection, and semantic SQL filtering/grouping/ranking over petabyte-scale tables.

---

## 🗺️ Module 01 Architecture & Learning Flow

```mermaid
flowchart LR
    subgraph L1["01.1 Remote Models & Connections"]
        A1["Cloud Resource Connection ('DEFAULT')"] --> A2["CREATE MODEL ... REMOTE"]
    end
    subgraph L2["01.2 AI.GENERATE & Structured Schemas"]
        B1["AI.GENERATE(output_schema)"] --> B2["AI.GENERATE_TABLE (TVF)"]
        B2 --> B3["AI.GENERATE_BOOL / INT / DOUBLE"]
    end
    subgraph L3["01.3 Managed Semantic SQL"]
        C1["WHERE AI.IF((instr, col))"] --> C2["GROUP BY AI.CLASSIFY(...)"]
        C2 --> C3["ORDER BY AI.SCORE((rubric, col)) & AI.AGG(...)"]
    end
    subgraph L4["01.4 Object Tables & Remote Functions"]
        D1["GCS BigLake Object Table"] --> D2["Multimodal PDF/Image AI.GENERATE"]
        D2 --> D3["Cloud Run REMOTE FUNCTION"]
    end
    subgraph L5["01.5 Cost & Token Governance"]
        E1["AI.COUNT_TOKENS Pre-Flight"] --> E2["Batching & Slot Governance"]
    end
    L1 --> L2 --> L3 --> L4 --> L5
```

---

## 📚 Sub-Module Catalog

| Sub-Module | Lesson Title | Folder | Key BigQuery SQL & Vertex AI APIs |
| :---: | :--- | :--- | :--- |
| **01.1** | **GenAI Architecture, Connections & Remote Models** | [`01_genai_overview_and_remote_models`](./01_genai_overview_and_remote_models/README.md) | `'DEFAULT'` connection, `CREATE MODEL ... REMOTE WITH CONNECTION`, `ENDPOINT = 'gemini-3.8-flash'`, partner/open models, IAM roles. |
| **01.2** | **`AI.GENERATE`, `AI.GENERATE_TABLE` & Typed Scalars** | [`02_ai_generate_and_structured_outputs`](./02_ai_generate_and_structured_outputs/README.md) | `AI.GENERATE(prompt, output_schema => ...)`, `AI.GENERATE_TABLE`, `AI.GENERATE_TEXT`, `AI.GENERATE_BOOL`, `AI.GENERATE_INT`, `AI.GENERATE_DOUBLE`. |
| **01.3** | **Managed AI Functions: `AI.IF`, `AI.CLASSIFY`, `AI.SCORE`, `AI.AGG`** | [`03_managed_ai_functions_if_classify_score_agg`](./03_managed_ai_functions_if_classify_score_agg/README.md) | Zero-DDL managed functions: `WHERE AI.IF`, `GROUP BY AI.CLASSIFY`, `ORDER BY AI.SCORE`, multi-row `AI.AGG`. |
| **01.4** | **Multimodal Object Tables & Cloud Run Remote Functions** | [`04_multimodal_object_tables_and_remote_functions`](./04_multimodal_object_tables_and_remote_functions/README.md) | `CREATE EXTERNAL TABLE ... WITH CONNECTION ... OPTIONS(object_metadata='SIMPLE')`, multimodal `AI.GENERATE`, `CREATE FUNCTION ... REMOTE`. |
| **01.5** | **Token Estimation (`AI.COUNT_TOKENS`) & Cost Optimization** | [`05_token_estimation_cost_control_and_optimization`](./05_token_estimation_cost_control_and_optimization/README.md) | `AI.COUNT_TOKENS`, pre-filtering before LLM pushdown, reservation governance, security/privacy compliance. |
