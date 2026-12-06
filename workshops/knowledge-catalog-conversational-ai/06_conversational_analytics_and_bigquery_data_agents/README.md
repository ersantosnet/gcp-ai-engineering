# Module 06 — Conversational Analytics & BigQuery Data Agents

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

Module 06 turns governed Knowledge Catalog metadata into deterministic natural-language analytics using the **Conversational Analytics API** (`geminidataanalytics.googleapis.com`). You build persistent **BigQuery Data Agents** as versioned code, enforce the **3-Tier Context Priority** contract, stream answers and **Vega-Lite** charts over `DataChatService.Chat` (`v1`), tag every query with FinOps job labels, and enforce the strict API boundary separating analytical `Chat` (`v1`) from operational-database `QueryData` (`v1beta`).

## Module Architecture

```mermaid
flowchart LR
    U["Business Analyst / App"] --> R{"Target Engine?"}
    R -->|"BigQuery / Looker / Studio"| CHAT["DataChatService.Chat (v1)"]
    R -->|"6 Operational DBs Only"| QD["DataChatService.QueryData (v1beta)"]
    CHAT --> DA["DataAgent (published_context)"]
    DA --> P1["P1: Verified @param ExampleQuery"]
    DA --> P2["P2: GlossaryTerm & Catalog Aspects"]
    DA --> P3["P3: System Instructions"]
    P1 --> BQ["BigQuery (max_bytes_billed >= 50 MiB)"]
    P2 --> BQ
    P3 --> BQ
    BQ --> FIN["Job Labels: ca-bq-job=true & data-agent-id"]
    BQ --> VL["Streamed DataMessage & ChartResult (Vega-Lite)"]
    QD --> OPS["AlloyDB | Cloud SQL PG/MySQL | Spanner | Bigtable | Firestore"]
```

## Lessons

| Lesson | Topic | Core SDK & Guardrails | Artifacts |
| :--- | :--- | :--- | :--- |
| [06.1 — Conversational Analytics Architecture & Context Priority](./06.1_conversational_analytics_architecture_and_context_priority/README.md) | 3-Tier Context Priority (`P1 -> P2 -> P3`), source budgets, billing floor | `validate_agent_source_count`, `MIN_BYTES_BILLED`, `DatasourceOptions` | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |
| [06.2 — DataAgentService SDK & Example Queries](./06.2_data_agent_service_sdk_and_example_queries/README.md) | Context-as-code Data Agents & lifecycle ledger | `DataAgentServiceClient` (`v1`), `ExampleQuery`, `QueryParameter`, `GlossaryTerm`, `Context.SchemaRelationship` | `README.md`, `demo.ipynb`, `demo.py`, `exercise.py`, `solution.py` |
| [06.3 — Chat Streaming vs. QueryData & FinOps Labels](./06.3_chat_streaming_vs_query_data_and_finops_labels/README.md) | Streaming responses, Vega-Lite charts, `QueryData` boundary, FinOps labels | `DataChatServiceClient.chat` (`v1`), `query_data` (`v1beta`), `validate_query_data_engine`, `build_ca_job_labels` | `README.md`, `demo.ipynb`, `demo.py`, `demo.sql`, `exercise.py`, `solution.py` |

## API Selection Matrix

Pick the RPC surface strictly by backend engine; BigQuery and Looker are never accepted by `QueryData`.

| Surface | Package Version | Supported Backends | Output Shape | Key Workshop Helper |
| :--- | :--- | :--- | :--- | :--- |
| `DataAgentService` | `geminidataanalytics` (`v1`) | BigQuery, Looker, Looker Studio | Managed `DataAgent` resource (`staging_context` / `published_context`) | `kc_ai_lab.ca_client.build_bigquery_data_agent` |
| `DataChatService.Chat` | `geminidataanalytics` (`v1`) | BigQuery, Looker, Looker Studio | Server-streaming `Message` (`text`, `schema`, `data`, `chart`, `error`) | `kc_ai_lab.ca_client.get_data_chat_client(cfg)` |
| `DataChatService.QueryData` | `geminidataanalytics_v1beta` | AlloyDB for PostgreSQL, Cloud SQL for PostgreSQL, Cloud SQL for MySQL, Spanner (GoogleSQL), Bigtable, Firestore (MongoDB compat) | Unary `QueryDataResponse` (generated query + natural-language summary) | `kc_ai_lab.ca_client.validate_query_data_engine` |

## Prerequisites

1. Run the workshop environment sync (`uv sync`) inside `workshops/knowledge-catalog-conversational-ai/`.
2. Enable `geminidataanalytics.googleapis.com`, `bigquery.googleapis.com`, and `dataplex.googleapis.com` for live runs, and seed `kc_ai_workshop` using [`../data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql).
3. All offline inspections (`--dry-run` and `--print-plan`) execute locally with zero cloud calls.

## Official Documentation

| Resource | Link |
| :--- | :--- |
| Conversational Analytics API Overview | [docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview) |
| Key Concepts | [docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/key-concepts](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/key-concepts) |
| Build a Data Agent with the Python SDK | [docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk) |
| Author BigQuery Data Agent Context | [docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq) |
| Manage Costs | [docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs) |
| Knowledge Catalog — About Context | [docs.cloud.google.com/knowledge-catalog/docs/about-context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
