# Cheatsheet 08 — Unified Semantic Layer, Conversational BI, MLOps, AgentOps & AIOps

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Scope:** Modules `09` & `10` (`09.1`–`10.4`) · **Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Lecture 09](../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md) | [Lecture 10](../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md) | [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md)

Operational blueprint for unifying **LookML**, **dbt MetricFlow**, and **Knowledge Studio Context Sets**; serving **Conversational Analytics** and **Gemini Enterprise**; scaling **Iceberg snapshot-pinned MLOps**; hardening **ADK `2.15` AgentOps** with **Cloud DLP v2 strictly before Regional Model Armor**; and automating **self-healing AIOps**.

## 1. Unified Semantic Layer & Context Sets (`09.1`)

Never let BI dashboards and AI agents invent conflicting definitions of "net revenue" or "active customer". Define joins, metrics, filters, and synonyms once and expose them to every SQL, BI, and agent surface.

| Layer | Authoring Artifact | Key Mechanics & Quotas | Primary Consumers |
| :--- | :--- | :--- | :--- |
| **Looker LookML** | Models, Views, Explores, PDTs (`datagroup_trigger`, incremental PDTs, `materialized_view: yes`), Datagroups | Gemini picks fields/filters/sorts while Looker composes SQL enforcing join paths, `access_grant`, and user attributes; ignores `hidden` fields. | Looker Dashboards, Explore Data Agents (up to `5` Explores), Connected Sheets, Looker Studio Pro |
| **dbt MetricFlow** | Semantic models & YAML metrics | Version-controlled metric graph co-located with dbt/SQL models; integrates with Knowledge Catalog Managed Connectivity. | Analytics engineering, CI/CD metric regression tests, external BI connectors |
| **Knowledge Studio `Context Sets`** | `EntryGroup.type = "context-set"` | Five structured context types: `agents`, `table-context`, `concept`, `knowledge-base`, and `learnings`. | BigQuery Conversational Analytics, Gemini Enterprise, custom ADK `2.15` agents |
| **`lookupContext` MCP Tool** | `https://dataplex.googleapis.com/mcp` | Accepts **`<= 10` resources** per call · formats: **`yaml`**, **`json`**, **`xml`** · enforces soft **`context_budget`** token cap to prevent prompt bloat. | Automated runtime grounding prior to SQL generation |

## 2. Conversational BI, Looker Agentic Workflows & Gemini Enterprise (`09.2`–`09.4`)

| Surface | API / Mode | Grounding & Security Contract | Watchpoint / Break-It `#15a` |
| :--- | :--- | :--- | :--- |
| **BigQuery Conversational Analytics** | `geminidataanalytics.googleapis.com` | Queries BigQuery Native, 4-part `P.C.N.T` Iceberg REST, and cross-cloud tables using user IAM + verified golden queries + Context Sets. | **Break-It `#15a`:** Ungrounded LLMs hallucinate ambiguous joins and wrong revenue filters — attach Context Sets + verified golden queries and run automated SQL-equivalence accuracy evals! |
| **Looker Data Agents & Agentic Workflows** | Explore Agents (`<= 5` Explores), Dashboard Agents (`is_dashboard_agent: yes`), **Triggered** & **Scheduled** Workflows (Preview) | Triggered workflows poll every `15m`/`30m`/hourly/daily/weekly/monthly with optional **Key driver analysis** (off by default) -> email, Slack, or mobile app. | LookML dashboard agents do **not** support verified queries; use Explore Data Agents when golden queries are required. |
| **Gemini Enterprise Federated Query Mode** | MCP + auto Knowledge Catalog (zero-copy) | Supports custom MCP data stores, Workflow Builder, Agent Gallery, and workforce identity (`acl_info`); protect `discoveryengine.googleapis.com` in VPC-SC. | Inspect end-to-end spans in **Trace Explorer**: `/AssistantService.StreamAssist` -> `invoke_agent` -> `execute_tool federated_search` -> `apply_guardrail`. |
| **BigQuery Studio, BigFrames & Sheets** | Data Preparation (AI + auto-lineage), Data Canvas, Colab Enterprise / BigFrames (`ga4_obfuscated_sample_ecommerce`), Connected Sheets, Looker Studio Pro | Preserves dynamic DLP `DataPolicy` v2 masking, Policy Tags, and Row-Level Security across every notebook and spreadsheet refresh. | The Looker connector for Looker Studio Pro cannot connect to Looker instances placed inside a VPC-SC perimeter. |

## 3. Canonical Active Model Pins & Cost Levers

| Role | Canonical Model ID | Endpoint Location | Illustrative List Price (`2026-11-26`, per 1M tokens) |
| :--- | :--- | :---: | :--- |
| **Balanced Default (Agents / RAG / SQL)** | `gemini-3.8-flash` | `global` | `$0.30` in · `$2.50` out |
| **High-Volume Triage / Extraction** | `gemini-3.5-flash-lite` | `global` | `$0.10` in · `$0.40` out |
| **Deep Architecture / Reasoning** | `gemini-4-argon` | `global` | `$1.25` in · `$10.00` out |
| **Real-Time Live Audio / Video** | `gemini-3.8-live` | `us-central1` | `$0.50` in · `$2.00` out |
| **Multimodal / Text Embeddings** | `gemini-embedding-2` | `global` | `$0.02` in · `$0.00` out |

- **Inference Cost Levers:** **Standard PayGo** (default), **Flex PayGo** (Preview, `50%` discount, `global` only, `X-Vertex-AI-LLM-Shared-Request-Type: flex`, `3,000 QPM`, `<= 20 MB`, not `gemini-4-argon`), **Priority PayGo** (`X-Vertex-AI-LLM-Shared-Request-Type: priority`), **Implicit/Explicit Context Caching** (up to `90%` discount on repeated prefixes), **Batch Inference** (`50%` discount, `24h` turnaround; stacks with implicit caching on Gemini 3+ for up to `95%` discount on cached input tokens), and **Provisioned Throughput** (dedicated `GSU` commitment).

## 4. Lakehouse MLOps (`10.1`)

| Stage | Lakehouse Primitive | Reproducibility / Performance Rule |
| :--- | :--- | :--- |
| **Training Dataset Pinning** | Iceberg **snapshot ID** / tag (`FOR SYSTEM_TIME AS OF` or snapshot property on `ml_datasets`) | Record exact Iceberg `snapshot_id` in experiment metadata so any regulatory audit reproduces the identical training set. |
| **High-Throughput Training I/O** | **GCS FUSE** + **`HNS`** bucket + **Rapid Cache** | Mount GCS prefixes with file-cache and metadata-cache enabled; `HNS` boosts concurrent worker directory listings and training epoch throughput. |
| **Online & Batch Features** | Gold `DataProduct` -> **`FeatureOnlineStore`** (`FeatureView`, Bigtable or Optimized serving) | Serve point-in-time consistent embeddings and tabular features with millisecond latency; zero train/serve skew. |
| **Drift & Skew Monitoring** | **`ModelMonitoringService`** (`ModelMonitoringBigQuerySource`) | Scheduled drift comparison against pinned training baseline stored in BigQuery/Iceberg; triggers retraining alerts. |

## 5. Lakehouse AgentOps, Hosted MCP Fleet & Safety Gate (`10.2`)

### Mandatory Safety Execution Order (Break-It `#15b`)

```mermaid
flowchart LR
    In["User Prompt / Tool Output"] --> DLP["1. Cloud DLP v2<br/>deidentify_content"]
    DLP -->|"Redacted Text Only"| MA["2. Regional Model Armor<br/>modelarmor.us-central1.rep.googleapis.com"]
    MA -->|"MATCH_NOT_FOUND"| LLM["3. ADK 2.15 Workflow<br/>gemini-3.8-flash / gemini-4-argon"]
    MA -->|"MATCH_FOUND"| Block["Fail-Closed Block<br/>Audit Log + Zero SQL Exec"]
```

- **Strict Ordering:** Always invoke **Cloud DLP v2 first** so raw PII (emails, SSNs, tokens) never leaves to Model Armor or Gemini, then invoke **Regional Model Armor** (`modelarmor.{region}.rep.googleapis.com`) using template-level calls (`lakehouse-workshop-ma-guard`). **Never mutate project-wide Model Armor floor settings.**
- **Five-Layer Indirect Prompt-Injection Defense:** (1) Least-privilege Medallion scoping (agents query curated Gold only, never raw Bronze), (2) Structured tool outputs & non-`dict` safe serialization (`serialize_for_screening`), (3) Cloud DLP v2 PII de-identification on both prompt **and** tool response, (4) Regional Model Armor `sanitize_user_prompt` + `sanitize_model_response`, (5) Read-only `sql_guard.validate_sql_guardrails(..., readonly=True)` with `maximum_bytes_billed >= 50 MiB` + fail-closed `INFORMATION_SCHEMA` FQN guard.
- **ADK `2.15` & Spy Hygiene:** Use graph **`google.adk.workflow.Workflow`** (not legacy sequential/parallel/loop classes). When wrapping `FunctionTool.func` for telemetry or grading, always apply **`@functools.wraps(fn)`** so `tool._get_declaration().name` and `parameters_json_schema["properties"]` stay intact. Export telemetry via BigQuery Agent Analytics (`agent_events`).

### Hosted MCP Fleet & Agent Registry Governance

- **Google-Managed Remote MCP Servers (`global` unless regionalized):** BigQuery, Knowledge Catalog (`dataplex.googleapis.com/mcp` & `/mcp/data-products`), Data Lineage (`datalineage.googleapis.com/mcp`), Managed Spark, Cloud Composer (`composer.{region}.rep.googleapis.com/mcp`), Policy Analyzer, IAM, Org Policy, and **Agent Registry** (`https://agentregistry.googleapis.com/mcp`, Preview, `20` tools, OAuth only — rejects API keys). Plus **MCP Toolbox for Databases** for AlloyDB/Cloud SQL/Spanner.
- **Agent Registry Four-Layer Identity:** Logical URNs (`urn:agent:...`, `urn:mcp:...`, `urn:skill:...` — discovery only, never in IAM) · Resource names (`projects/PROJECT_NUMBER/locations/LOCATION/...` — IAM & gateway routes) · Agent principals (`principal://...` SPIFFE ID) · Runtime references.
- **Key Controls:** Callers need `roles/mcp.toolUser` + data-plane IAM; manual `Service` `toolspec.json` max **`10 KB`**; standalone `Skill` scanning defaults to **`ENABLED_BLOCKING`** (blocks findings/pending scans, max `10 MB` uncompressed / `1 MB` per file / `1 MB` ZIP); route outbound traffic through **Agent Gateway** + **IAP** + **IAM Agent Identity** + **CAA (`mTLS` + DPoP)** + **Credential Vending**.

## 6. Lakehouse AIOps & Self-Healing Playbooks (`10.3`)

| Signal Source | Detection Mechanism | Automated Remediation Action |
| :--- | :--- | :--- |
| **BigQuery & Catalog Audit Anomalies** | Log Analytics SQL over `_AllLogs` (spikes in bytes scanned, denied `get_entry`, unexpected bucket IAM edits) | Alert via Cloud Monitoring / SecOps; draft RCA with **Gemini Cloud Assist Investigations** & FinOps MCP. |
| **Failed Airflow DAGs** | **Managed Airflow Agent** + Composer Remote MCP (`composer.{region}.rep.googleapis.com/mcp`) | Inspect task logs, identify upstream schema drift, recommend or open PR fix. |
| **Agent Behavior & Safety Drift** | **Agent Anomaly Detection** (3-layer out-of-band OpenTelemetry) + Vertex AI **Online Monitors** | Flag latency/token spikes, tool-call loops, or elevated Model Armor block rates. |
| **Data Quality Failure -> Self-Healing Loop** | Knowledge Catalog Auto-DQ failure -> `search_lineage` downstream blast-radius query -> automated decision | Trigger **Iceberg compaction** for small-file SLA breaches, or execute **Iceberg WAP rollback** (point branch/main back to last verified snapshot tag) and quarantine bad partition before Gold BI refreshes. |

## Official Documentation

- [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics) · [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics) · [Demand Forecasting & Feedback Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial)
- [Knowledge Catalog Context Overview](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) · [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [Looker Introduction](https://docs.cloud.google.com/looker/docs/intro) · [What Is LookML](https://docs.cloud.google.com/looker/docs/what-is-lookml)
- [Gemini Enterprise Agents Overview](https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview) · [Connect BigQuery](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-bigquery) · [Import & Govern MCP Server](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/import-govern-mcp-server-agent-registry)
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview) · [Manage MCP Tools](https://docs.cloud.google.com/agent-registry/manage-mcp-tools)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview) · [Sanitize Prompts & Responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
