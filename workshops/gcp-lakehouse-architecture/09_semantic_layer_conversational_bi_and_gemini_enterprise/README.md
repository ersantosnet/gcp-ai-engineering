# Module 09 — Semantic Layer, Conversational BI & Gemini Enterprise

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Profile:** `09.1`, `09.2`, and `09.4` are `LIVE-CORE`; `09.3` is `LIVE-OPT-IN` (co-located writable resources in `us-central1`, read-only public Iceberg probes in `US`)
**Navigation:** [Workshop Home](../README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [Lecture 09](../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md) · [ADR 09](../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md) · [References Hub](../references/README.md)

## Overview

Raw tables and clean schemas do not prevent conflicting executive numbers or hallucinated agent SQL. When Finance computes *Net Revenue* by subtracting refunds and excluding canceled orders, Marketing runs `SUM(total_usd)` over all rows, and an ungrounded LLM joins tables on `region` instead of `customer_id`, every downstream surface tells a different story.

Module `09` builds the governed consumption plane across **BigQuery native tables**, **four-part Lakehouse Iceberg REST catalog tables (`P.C.N.T`)**, and **borderless cross-cloud tables**. You move from metric authoring to programmatic Conversational BI, enterprise workforce search, and governed last-mile spreadsheets across four hands-on lessons and **Break-It `#15a`**:

1. **Unified Semantic Layer (`09.1`, `LIVE-CORE`):** Align **Looker LookML** (models, Explores, Persistent Derived Tables, and datagroups), **dbt MetricFlow** (ingested through Knowledge Catalog managed connectivity), and **Knowledge Studio `Context Sets`** (`EntryGroup.type = "context-set"` and `lookupContext` Remote MCP within soft token budgets) so one metric contract governs SQL, BI, and AI agents.
2. **Conversational Analytics API & Looker Agentic Workflows (`09.2`, `LIVE-CORE`, Break-It `#15a`):** Drive **BigQuery Conversational Analytics** (`geminidataanalytics.googleapis.com`) through `AuthorizedSession` REST with `x-goog-user-project` attribution, design **Looker Explore/Dashboard Data Agents** and **Triggered/Scheduled Agentic Workflows** with optional Key driver analysis, position **Data Agent Kit (DAK)** at its IDE boundary, score SQL accuracy and faithfulness with `gemini-3.8-flash` and `gemini-4-argon`, and catch ungrounded SQL hallucinations in **Break-It `#15a`**.
3. **Gemini Enterprise Federated Query Mode (`09.3`, `LIVE-OPT-IN`):** Connect **Gemini Enterprise** to BigQuery, Spanner, Cloud SQL, and AlloyDB in place over Remote MCP with automatic **Knowledge Catalog** context, govern custom MCP server data stores via Organization Policy and Agent Registry, orchestrate multi-step tasks in **Workflow Builder** and **Agent Gallery**, propagate workforce `acl_info` permissions inside VPC Service Controls, and inspect W3C OpenTelemetry spans in **Trace Explorer**.
4. **BigQuery Studio Native Surfaces & Governed Last-Mile BI (`09.4`, `LIVE-CORE`):** Combine **Data Preparation** (AI-assisted visual transforms with automatic lineage), **Data Canvas** (DAG-based exploration), **Colab Enterprise / BigFrames** over Iceberg (`ga4_obfuscated_sample_ecommerce` in read-only `US` and writable tables in `us-central1`), **Connected Sheets**, and **Looker Studio Pro** while keeping Cloud DLP dynamic masking and row-level security intact without ungoverned CSV exports.

## Consumption-Plane Architecture

```mermaid
flowchart TB
    subgraph Data["Governed Lakehouse Data Plane"]
        BQ["BigQuery Native & Managed Iceberg<br/>(us-central1 Datasets + RLS + DataPolicy v2)"]
        IRC["Lakehouse Iceberg REST Catalog<br/>(4-Part P.C.N.T, Credential Vending)"]
        FED["Borderless Cross-Cloud Tables<br/>(Cross-Cloud Connections & Federated Catalogs)"]
        PUB["Read-Only US Public Datasets<br/>(gs://lakehouse-public-data GA4 Iceberg)"]
    end

    subgraph Semantic["Unified Semantic Layer (09.1)"]
        LML["Looker LookML<br/>(Models, Explores, PDTs, Datagroups)"]
        MF["dbt MetricFlow<br/>(metadataJobs IMPORT -> Knowledge Catalog)"]
        CS["Knowledge Studio Context Sets<br/>(context-set EntryGroup + lookupContext MCP)"]
    end

    subgraph Conv["Conversational & Enterprise AI (09.2 - 09.3)"]
        CA["Conversational Analytics API<br/>(geminidataanalytics.googleapis.com REST)"]
        LAW["Looker Data Agents &<br/>Triggered / Scheduled Agentic Workflows"]
        GE["Gemini Enterprise Federated Query<br/>(Remote MCP + acl_info + Workflow Builder)"]
        TR["Trace Explorer & Safety Gate<br/>(Cloud DLP v2 -> Regional Model Armor)"]
    end

    subgraph StudioBI["Studio & Last-Mile BI (09.4)"]
        PREP["BigQuery Studio Data Preparation<br/>& Data Canvas (Auto-Lineage)"]
        BF["Colab Enterprise & BigFrames<br/>(Lazy Import, Dual-Location Guard)"]
        BI["Connected Sheets & Looker Studio Pro<br/>(In-Database Masking & RLS)"]
    end

    BQ --> LML
    IRC --> LML
    BQ --> MF
    FED --> CA
    BQ --> CS
    IRC --> CS
    MF --> CS
    LML --> LAW
    CS --> CA
    LML --> CA
    CS --> GE
    BQ --> GE
    CA --> TR
    GE --> TR
    BQ --> PREP
    IRC --> BF
    PUB -. "US Read-Only (No Cross-Loc Join)" .-> BF
    LML --> BI
    BQ --> BI
```

## Lesson Roadmap

| Lesson | Exec Tag | Break-It | Core Capabilities & Deliverables |
| :--- | :---: | :---: | :--- |
| [**09.1 — Unified Semantic Layer: LookML, dbt MetricFlow & Context Sets**](./09.1_unified_semantic_layer_lookml_metricflow_and_context_sets/README.md) ([`demo.ipynb`](./09.1_unified_semantic_layer_lookml_metricflow_and_context_sets/demo.ipynb)) | `LIVE-CORE` | — | Looker LookML (`model`, `explore`, SQL and `explore_source` native PDTs, incremental PDTs, aggregate tables, `materialized_view: yes`, `datagroup` caching, BigQuery OAuth PDT Overrides), dbt MetricFlow managed connectivity (`metadataJobs` `IMPORT`), Knowledge Studio `Context Sets` (`EntryGroup.type = "context-set"`, `agents`/`table-context`/`concept`/`knowledge-base`/`learnings`), `lookupContext` Remote MCP (`<= 10` resources, soft `context_budget`, `yaml`/`json`/`xml`), and cross-layer metric-drift checks. |
| [**09.2 — Conversational Analytics API, Looker Agentic Workflows & Evals**](./09.2_conversational_analytics_api_looker_agentic_and_evals/README.md) ([`demo.ipynb`](./09.2_conversational_analytics_api_looker_agentic_and_evals/demo.ipynb)) | `LIVE-CORE` | **#15a** | `geminidataanalytics.googleapis.com` REST via `AuthorizedSession` (`x-goog-user-project`) over BigQuery Native + `P.C.N.T` + cross-cloud tables, Looker LookML-grounded Explore and Dashboard Data Agents, Triggered and Scheduled Agentic Workflows with optional Key driver analysis, concise Data Agent Kit (DAK) boundary comparison, canonical `gemini-3.8-flash` / `gemini-4-argon` accuracy and faithfulness evals. **Break-It `#15a`:** ungrounded vs. Context-Set-grounded SQL hallucination (gross vs. net revenue and wrong join key fan-out caught by semantic contract and `sql_guard`). |
| [**09.3 — Gemini Enterprise Federated Query, Workflow Builder & Traces**](./09.3_gemini_enterprise_federated_query_workflows_and_traces/README.md) ([`demo.ipynb`](./09.3_gemini_enterprise_federated_query_workflows_and_traces/demo.ipynb)) | `LIVE-OPT-IN` | — | Gemini Enterprise Federated Query Mode (zero-copy Remote MCP with automatic read-only Knowledge Catalog across BigQuery, Spanner, Cloud SQL, and AlloyDB), Custom MCP server data stores (org policy gate + `tools/list`), Workflow Builder & Agent Gallery, `acl_info` workforce identity ACL propagation, VPC-SC boundaries (`discoveryengine.googleapis.com`), and W3C OpenTelemetry Trace Explorer spans (`/AssistantService.StreamAssist` -> `invoke_agent` -> `execute_tool federated_search` -> `apply_guardrail`). |
| [**09.4 — BigQuery Studio Prep, Data Canvas, BigFrames & Connected Sheets**](./09.4_bigquery_studio_prep_canvas_bigframes_and_connected_sheets/README.md) ([`demo.ipynb`](./09.4_bigquery_studio_prep_canvas_bigframes_and_connected_sheets/demo.ipynb)) | `LIVE-CORE` | — | BigQuery Studio Data Preparation (AI-assisted visual transforms + lineage), Data Canvas DAG exploration, Colab Enterprise and lazy-imported `bigframes` over Iceberg (`us-central1` writable and `US` read-only `ga4_obfuscated_sample_ecommerce`), Connected Sheets (BigQuery and Looker 25.20+ Explore actions quick link + `History` Explore audit), and Looker Studio Pro (BI Connectors, `--linked-lsp-project-number`, VPC-SC caveat) preserving Cloud DLP masking and RLS without CSV exports. |

## Prerequisites & Guardrails

1. **Completed Setup:** Verify your `us-central1` environment with [`00_setup_and_gcp_lakehouse_compass.ipynb`](../00_setup_and_gcp_lakehouse_compass.ipynb) and seed workshop tables from [`data/seed_lakehouse_tables.sql`](../data/seed_lakehouse_tables.sql).
2. **Enabled APIs:** `bigquery.googleapis.com`, `biglake.googleapis.com`, `dataplex.googleapis.com`, `datalineage.googleapis.com`, `geminidataanalytics.googleapis.com`, `dlp.googleapis.com`, `modelarmor.googleapis.com`, and `aiplatform.googleapis.com` for `LIVE-CORE` lessons; `discoveryengine.googleapis.com` and Gemini Enterprise workforce licensing for opt-in `09.3` cloud actions.
3. **REST Attribution & Safety Order:** Call `geminidataanalytics.googleapis.com` and Knowledge Catalog `lookupContext` via `google.auth.transport.requests.AuthorizedSession` with `x-goog-user-project: <PROJECT_ID>` (reusing `lakehouse_lab.catalog_ops.build_conversational_analytics_headers()`). Run Cloud DLP v2 strictly before Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) and never alter project-wide Model Armor floor settings.
4. **Dual-Location & Model Routing:** Enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor; `100 MiB` default), never join `US` public datasets (`gs://lakehouse-public-data`) against `us-central1` writable tables, and route canonical models (`gemini-3.8-flash`, `gemini-4-argon`, `gemini-embedding-2`) to the `global` endpoint.
5. **Offline Plan Mode:** Every lesson `demo.py` and `solution.py` exits `0` under `--print-plan` (`\$0`, no GCP credentials required) and supports `--sql-dry-run` (`\$0` live query estimate). Every `exercise.py` accepts `--print-plan` and raises `NotImplementedError` on default execution until completed.

## Companion Reference Material

- **Textbook Lecture:** [Lecture 09 — Semantic Layer, Conversational BI & Gemini Enterprise](../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md)
- **Architecture Decision Record:** [ADR 09 — Unified Semantic Layer, Conversational BI & Gemini Enterprise](../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md)
- **Sibling Deep-Dive Track:** [BigQuery AI, ML & BigFrames Workshop](../../bigquery-ai-ml-bigframes/README.md) (extended `bigframes` DataFrame ML, `AI.GENERATE`, and vector search labs)
- **Math Intuition Bridges:** [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md) · [Linear Algebra for Embeddings](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) · [Vectorized vs. Row-Based Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [LLM-as-Judge from Scratch](../../../learning/14-evaluation-and-llm-as-judge/03_llm_as_judge_from_scratch.ipynb) · [MCP & A2A Protocols](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- **Planned Hub Companions:** `cheatsheets/08_semantic_layer_mlops_agentops_and_aiops_reference.md` and `slides/04_migration_semantics_bi_and_ai_ops_deck.md` (indexed in [`cheatsheets/`](../cheatsheets/README.md) and [`slides/`](../slides/README.md)).

## Official Documentation Links

- [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics)
- [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [Knowledge Catalog About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context)
- [Knowledge Studio Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [Looker Introduction](https://docs.cloud.google.com/looker/docs/intro)
- [What Is LookML?](https://docs.cloud.google.com/looker/docs/what-is-lookml)
- [Gemini Enterprise Agents Overview](https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview)
- [Connect BigQuery to Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-bigquery)
- [Import & Govern Custom MCP Servers via Agent Registry](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/import-govern-mcp-server-agent-registry)
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [BigQuery Row-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
