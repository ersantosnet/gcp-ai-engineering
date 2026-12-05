# Module 01 — Generative AI & Managed SQL Functions in BigQuery

**Industry Vertical:** Retail & Global E-Commerce (`bigquery-public-data.thelook_ecommerce` + `bq_ai_workshop.retail_multilingual_reviews` + `bq_ai_workshop.support_tickets`)
**Runtime Contract:** Google Cloud BigQuery (`US`), Vertex AI `global` endpoints (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Workshop README](../README.md) · [Lecture 01](../lectures/01_generative_ai_and_managed_sql.md) · [ADR 01](../architectures/01_genai_sql_and_model_routing_adr.md) · [Cheatsheet 01](../cheatsheets/01_genai_sql_and_pipe_syntax_matrix.md) · [Slides Deck 01](../slides/01_genai_sql_multimodal_and_rag_deck.md) · [References](../references/README.md)

## Overview

Module `01` teaches you how to execute production generative AI directly inside GoogleSQL without moving retail catalogs or multilingual customer reviews out of BigQuery. Starting from connection governance and canonical model routing, you progress through strongly typed structured generation, turnkey managed analytical operators chained with GoogleSQL pipe syntax (`|>`), and pre-flight token budgeting plus embedding-backed distillation (`optimization_mode => 'MINIMIZE_COST'`).

```mermaid
flowchart LR
    L1["01.1 Connections, Remote Models and Routing"] --> L2["01.2 AI.GENERATE and Structured Outputs"]
    L2 --> L3["01.3 Managed AI Operators and Pipe Syntax"]
    L3 --> L4["01.4 Token Budgeting, Distillation and FinOps"]
```

## Lesson Progression

| Lesson | Focus & Key BigQuery SQL Primitives | Primary Data Sources |
| :--- | :--- | :--- |
| **[01.1 — Connections, Remote Models & Model Routing](./01.1_connections_remote_models_and_model_routing/README.md)** | Implicit default connections (omit `connection_id`), explicit Cloud Resource Connections, `CREATE MODEL ... REMOTE` (Gemini, open, tuned, HTTPS), Models API (`list_models`) & global vs. regional endpoint routing | `v_ecommerce_products`, `support_tickets`, `INFORMATION_SCHEMA.TABLES` |
| **[01.2 — `AI.GENERATE` & Structured Outputs](./01.2_ai_generate_and_structured_outputs/README.md)** | `AI.GENERATE` (`output_schema`, `model_params`, per-row `.status` auditing), typed scalars (`AI.GENERATE_BOOL`, `_INT`, `_DOUBLE`, `_TEXT`), table-valued `AI.GENERATE_TABLE` | `v_ecommerce_products`, `retail_multilingual_reviews` |
| **[01.3 — Managed AI Operators & Pipe Syntax (`\|>`)](./01.3_managed_ai_operators_and_pipe_syntax/README.md)** | Single-STRUCT `AI.IF((...))` and `AI.SCORE((...))`, `AI.CLASSIFY`, `AI.AGG` (`<= 1,000` groups / `10,000`-token cap), `AI.TRANSLATE` (GA, end-user credentials), GoogleSQL pipe syntax `\|>` | `retail_multilingual_reviews`, `support_tickets` |
| **[01.4 — Token Budgeting, Distillation & AI FinOps](./01.4_token_budgeting_distillation_and_ai_finops/README.md)** | `AI.COUNT_TOKENS`, `10 MiB`/table billing floor (`>= 50 MiB` cap), CTE deduplication, `optimization_mode => 'MINIMIZE_COST'` with `embeddings =>`, `bq_ai_lab.pricing` FinOps audit | `retail_multilingual_reviews`, `v_ecommerce_products` |

## Execution Quickstart

Every lesson ships an identical cloud-native, live-first bundle (`README.md`, `demo.ipynb`, `demo.sql`, `demo.py`, `exercise.sql`, `exercise.py`, `solution.sql`, `solution.py`):

```bash
# Offline rendered SQL + guardrail inspection (zero GCP credentials required)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.1_connections_remote_models_and_model_routing/demo.py \
  --print-plan

# Free live BigQuery dry-run byte estimation ($0 billed)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.1_connections_remote_models_and_model_routing/demo.py \
  --sql-dry-run

# Guarded live BigQuery execution (maximum_bytes_billed >= 50 MiB)
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/01_generative_ai_and_managed_sql/01.1_connections_remote_models_and_model_routing/demo.py
```

## Foundational Math & Engineering Bridges

- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md)
- [Tokenization Foundations](../../../learning/07-tokenization/README.md)
- [LLM Internals & Constrained Generation](../../../learning/11-llm-internals-and-generation/README.md)
- [Prompt & Context Engineering](../../../learning/12-prompt-and-context-engineering/README.md)

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
