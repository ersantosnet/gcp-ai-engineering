# ADR 09 — Unified Semantic Layer, Conversational BI & Gemini Enterprise Consumption Plane

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Status:** Accepted (Production Reference Architecture — Module `09`)
**Date:** `2026-11-26`
**Scope:** [`09_semantic_layer_conversational_bi_and_gemini_enterprise/`](../09_semantic_layer_conversational_bi_and_gemini_enterprise/README.md) · [Lecture 09](../lectures/09_semantic_layer_conversational_bi_and_gemini_enterprise.md)
**Navigation:** [Architectures Hub](./README.md) · [Blueprint 00](./00_gold_standard_workshop_blueprint.md) · [References Hub](../references/README.md)

## Context and Problem Statement

Once a Google Cloud Lakehouse consolidates BigQuery native tables, four-part **Lakehouse Iceberg REST catalog (`P.C.N.T`)** tables, and borderless cross-cloud tables, the primary source of analytical incidents shifts from storage corruption to **semantic drift, conversational SQL hallucination, and last-mile governance bypass**.

Four recurring production defects drive this decision record:

1. **Fragmented Metric Definitions:** BI teams maintain KPIs in LookML, analytics engineers define parallel metrics in dbt MetricFlow, and ad-hoc SQL notebooks copy slightly different filters—yielding conflicting figures for *Net Revenue*, *Active Customer*, and *Gross Margin*.
2. **Ungrounded LLM SQL Hallucination (Break-It `#15a`):** Conversational agents pointed at raw schemas invent join predicates (such as joining on `region` instead of `customer_id`), ignore status exclusions (`CANCELLED`, `REFUNDED`), and mix `US` public datasets with `us-central1` writable tables—producing syntactically valid yet wrong or cross-location-failing SQL.
3. **Index Duplication & ACL Drift in Enterprise Search:** Copying structured BigQuery tables into standalone search indexes creates stale snapshots, risks cross-user leakage if ACL metadata lags IAM changes, and lacks end-to-end tool/guardrail tracing.
4. **CSV Export Sprawl & Unmasked Spreadsheets:** Analysts exporting raw Gold tables to desktop CSV files strip BigQuery Row-Level Security (`FILTER USING`), `DataPolicy` v2 dynamic data masking, and Knowledge Catalog lineage.

## Architectural Decision

We adopt a **Hybrid, In-Database Unified Semantic & Consumption Plane** anchored on **Looker LookML**, **dbt MetricFlow** (imported into **Knowledge Catalog**), **Knowledge Studio `Context Sets`**, **BigQuery Conversational Analytics (`geminidataanalytics.googleapis.com`)**, **Gemini Enterprise Federated Query Mode**, and **governed BigQuery Studio / Connected Sheets / Looker Studio Pro** surfaces:

1. **Unified Semantic Contract (`09.1`):**
   - Standardize governed BI queries and symmetric-aggregate join logic in version-controlled **Looker LookML** (`model`, `explore`, `datagroup`, and targeted incremental/`materialized_view: yes` PDTs with dedicated BigQuery service accounts in **PDT Overrides** whenever connections use OAuth).
   - Sync **dbt Core / Cloud & MetricFlow** semantic models, metrics, tests, exposures, and `schema-join` links into Knowledge Catalog via Managed Connectivity (`gcloud alpha dataplex dbt metadata-jobs create` / `metadataJobs` `IMPORT`).
   - Package cross-engine AI grounding hermetically inside **Knowledge Studio `Context Sets`** (`EntryGroup.type = "context-set"`: `agents`, `table-context` `assets/*`, `documents/concepts/*`, `documents/policies/*`, `documents/learnings/*`), enforcing automated CI drift validation against LookML and MetricFlow definitions.
   - Fetch agent context via `projects.locations.lookupContext` / `lookup_context` Remote MCP (`<= 10` resources/call, explicit soft `context_budget`, `yaml` default format for compact token density).
2. **Governed Conversational Analytics & Looker Agentic Workflows (`09.2`):**
   - Invoke **BigQuery Conversational Analytics** (`geminidataanalytics.googleapis.com`) via `AuthorizedSession` REST with mandatory `x-goog-user-project` caller billing (`lakehouse_lab.catalog_ops.build_conversational_analytics_headers()`), keeping our Python runtime lean without preview GAPIC lock-in.
   - Gate every generated SQL statement with `lakehouse_lab.sql_guard.validate_sql_guardrails(..., readonly=True, max_bytes_billed=cfg.max_bytes_billed)` (`>= 50 MiB` floor; `100 MiB` default), `detect_cross_location_join()`, and semantic contract assertions (certified join keys and required exclusions).
   - Route canonical model calls to `gemini-3.8-flash` (`global`) for interactive turns and `gemini-4-argon` (`global`) for complex multi-CTE synthesis and LLM-as-judge faithfulness evaluation.
   - Deploy **Looker Explore Data Agents** (`<= 5` Explores, verified golden queries, optional Python sandbox) for governed cross-domain BI Q&A, reserve **LookML Dashboard Data Agents** (`is_dashboard_agent: yes`, shared `@{CONSTANT_NAME}` rules, no verified queries) for single-dashboard Q&A, and use **Triggered / Scheduled Agentic Workflows** (opt-in Key driver analysis) for proactive anomaly alerts.
   - Scope **Data Agent Kit (DAK)** strictly to developer IDE/CLI coding assistance rather than end-user BI serving.
3. **Zero-Copy Gemini Enterprise Federated Query & Observability (`09.3`):**
   - Prefer **Federated Query Mode** (Remote MCP using caller credentials + automatic read-only **Knowledge Catalog**) over bulk BigQuery ingestion for structured Data Cloud sources (BigQuery, Spanner, Cloud SQL, AlloyDB).
   - Restrict bulk BigQuery ingestion to unstructured/hybrid document corpora requiring `acl_info` (`user_id`/`group_id`, `"aclEnabled": "true"`) with a Workforce Identity Pool, respecting the `50`-data-store blended search limit (which excludes unstructured BigQuery-imported stores).
   - Keep **Custom MCP server data stores** disabled by default via Organization Policy, lifting the constraint only for services registered and governed in **Agent Registry** (`roles/mcp.toolUser` + data-plane IAM).
   - Require W3C OpenTelemetry tracing in **Trace Explorer** (`30`-day Core Assistant retention, sensitive payload logging **off** by default) correlating `/AssistantService.StreamAssist` -> `invoke_agent` -> `execute_tool federated_search` -> `invoke_connector` and `apply_guardrail "Google Cloud Model Armor"` (`SanitizeOperation` `trace`/`spanId`).
   - Run **Cloud DLP v2 strictly before Regional Model Armor** (`modelarmor.us-central1.rep.googleapis.com`) on custom application wrappers without modifying project-wide Model Armor floor settings.
4. **Governed Studio & Last-Mile BI (`09.4`):**
   - Use **BigQuery Studio Data Preparation** for AI-assisted visual transforms (automatic Data Lineage), **Data Canvas** for DAG exploration, and **Colab Enterprise / BigFrames** (lazy-imported `bigframes` inside runtime helpers) for scalable Python over `us-central1` Iceberg tables and isolated read-only `US` public datasets (`ga4_obfuscated_sample_ecommerce`).
   - Replace ad-hoc CSV downloads with **Connected Sheets** (BigQuery & Looker 25.20+ Explore actions, audited via Looker System Activity `History` Explore) and **Looker Studio Pro** (BI Connectors Looker connector; complimentary licenses via `--linked-lsp-project-number`), keeping in-database RLS and `DataPolicy` v2 masking active on every viewer refresh.

## System Topology

```mermaid
flowchart TB
    subgraph Control["Semantic & Governance Plane"]
        LML["Looker LookML<br/>(Git Versioned, PDT Overrides)"]
        DBT["dbt + MetricFlow<br/>(metadataJobs IMPORT)"]
        KC["Knowledge Catalog & Studio<br/>(Context Sets + lookupContext MCP)"]
        AR["Agent Registry & Org Policy<br/>(Custom MCP Allowlist)"]
    end

    subgraph Security["Perimeter & Safety Gate (us-central1)"]
        VPCSC["VPC-SC Perimeter<br/>(discoveryengine + bigquery +<br/>biglake + dataplex + storage)"]
        GATE["DLP v2 De-Identify -><br/>Regional Model Armor<br/>(Project Floor Untouched)"]
        SQLG["sql_guard (readonly=True,<br/>>= 50 MiB, No Cross-Loc Join)"]
    end

    subgraph Serving["Conversational, Enterprise & BI Plane"]
        CA["geminidataanalytics.googleapis.com<br/>(AuthorizedSession REST)"]
        LAW["Looker Explore/Dashboard Agents<br/>& Triggered/Scheduled Workflows"]
        GE["Gemini Enterprise<br/>(Federated Query MCP +<br/>Workflow Builder + Agent Gallery)"]
        STU["BQ Studio Prep, Data Canvas<br/>& Colab Enterprise (BigFrames)"]
        LAST["Connected Sheets &<br/>Looker Studio Pro*"]
    end

    subgraph Data["In-Database Execution"]
        BQ["BigQuery + Iceberg REST (P.C.N.T)<br/>(us-central1, RLS & DataPolicy v2)"]
        XCL["Borderless Cross-Cloud<br/>& Spanner / Cloud SQL / AlloyDB"]
    end

    subgraph Observability["Eval & Trace Plane"]
        TE["Trace Explorer (W3C OTel,<br/>30d Retention, Redacted)"]
        EV["CI Eval Gate<br/>(gemini-3.8-flash / gemini-4-argon)"]
    end

    DBT --> KC
    LML --> LAW
    LML --> LAST
    KC --> CA
    KC --> GE
    AR --> GE
    CA --> GATE --> SQLG --> BQ
    CA --> XCL
    GE --> GATE
    GE --> XCL
    GE --> BQ
    STU --> BQ
    LAST --> BQ
    VPCSC -. "Encloses Core APIs" .-> GE
    VPCSC -. "Looker Connector Excluded*" .-> LAST
    GE --> TE
    CA --> EV
```

*\*Looker connector in Looker Studio / Data Studio Pro cannot connect to Looker instances enclosed inside a VPC Service Controls perimeter.*

## Rejected Alternatives

| Alternative | Why Rejected |
| :--- | :--- |
| **Raw-Schema NL-to-SQL Without a Semantic Layer** | Repeatedly fails on implicit filters (`status = 'COMPLETED'`), refund deductions, and many-to-many join keys (demonstrated in Break-It `#15a`), eroding business trust even when SQL compiles cleanly. |
| **Mandatory Bulk Ingestion of All BigQuery Tables into Search Indexes** | Duplicates structured warehouse storage, introduces refresh lag, adds `acl_info` sync complexity, and cannot be used for unstructured BigQuery imports inside blended search. |
| **Installing Unpinned Preview GAPIC Wheels for Conversational Analytics** | Bloats the JVM-free `uv` dependency graph and introduces tight coupling to preview protobuf signatures; `AuthorizedSession` REST with explicit `x-goog-user-project` stays portable and auditable. |
| **Permitting Self-Service CSV Exports for Spreadsheet Analysis** | Permanently detaches data from BigQuery RLS, `DataPolicy` v2 dynamic masking, audit logging, and Knowledge Catalog lineage. |
| **Using LookML Dashboard Agents as General Cross-Domain Bots** | Dashboard agents cannot store verified golden queries and bind strictly to a single dashboard's query-linked tiles; Explore Data Agents (up to `5` Explores) are the correct primitive. |

## Seven-Dimension Pattern Placement

| Dimension | Adopted Pattern | Concrete Artifact in Module `09` |
| :--- | :--- | :--- |
| **1. Medallion Tiering** | Hybrid | Semantic definitions point exclusively to curated **Gold** views/tables (`lakehouse_gold.*`, `P.C.N.T` `gold_orders`), never raw Bronze. |
| **2. Multi-Tenancy & Mesh** | Logical (Pool) | Single-org RLS (`FILTER USING`), Looker access grants/user attributes, and `acl_info` workforce pools isolate domain readers without copying tables. |
| **3. Compute & Storage Billing** | Hybrid | `x-goog-user-project` bills caller projects on REST/MCP calls; `maximum_bytes_billed >= 50 MiB` caps ad-hoc conversational queries; incremental PDTs amortize high-QPS BI. |
| **4. Dev / QA / Prod Promotion** | CoW + Logical | Git-versioned LookML, dbt MetricFlow PR imports, Knowledge Studio `changeRequests` approvals, and CI golden-query execution-accuracy evals gate releases. |
| **5. Sharing & Borderless Access** | Logical (Zero-Copy) | Federated Query Mode queries BigQuery/Spanner/Cloud SQL/AlloyDB in place; Conversational Analytics spans native, `P.C.N.T`, and cross-cloud tables without ETL copies. |
| **6. Security & Compliance** | Hybrid | VPC-SC encloses core APIs (`discoveryengine`, `bigquery`, `biglake`, `dataplex`, `storage`); Cloud DLP v2 precedes Regional Model Armor; Trace Explorer payloads remain redacted. |
| **7. Ingestion, Orch & Serving** | Hybrid | Looker `datagroup` triggers sync ETL watermarks to PDT/cache refreshes; Data Preparation emits automated OpenLineage; Connected Sheets refreshes in-database. |

## Capacity Limits, IAM & VPC-SC Invariants

| Control / Resource | Enforced Limit or Invariant | Operational Action |
| :--- | :--- | :--- |
| **`lookupContext` / `lookup_context` MCP** | Max `10` resources per call; soft `context_budget`; `yaml`/`json`/`xml` | Pack `agents` + `concepts` + `schema-join` + golden queries before column histograms. |
| **Looker Explore Data Agents** | Max `5` Explores per agent; up to `100` sample filter values | Split broad enterprises into domain-scoped agents; curate `synonyms` and hide technical columns (`hidden: yes`). |
| **Looker Dashboard Data Agents** | `1` shared default agent/dashboard; **no verified queries** in LookML | Promote high-stakes Q&A to Explore Data Agents with verified queries. |
| **Looker Agentic Workflows** | Triggered intervals: `15m`, `30m`, `1h`, `daily`, `weekly`, `monthly`; KDA off by default | Enable Key driver analysis selectively where explanation value outweighs Gemini token cost. |
| **Gemini Enterprise Blended Search** | Max `50` data stores; excludes unstructured BigQuery imports | Keep structured sources on Federated Query Mode and isolate unstructured BigQuery corpora. |
| **Custom MCP Data Stores** | Disabled by default via Org Policy; requires `roles/mcp.toolUser` | Register approved servers in Agent Registry (`global` for Google-managed MCPs) before lifting constraints. |
| **Gemini Enterprise IAM & ACLs** | `data_store_access_control_enabled: true`; `roles/discoveryengine.agentspaceUser`; `acl_info` + `"aclEnabled": "true"` | Grant Discovery Engine SA `roles/bigquery.dataViewer` on cross-project imported datasets. |
| **Looker Studio Pro & VPC-SC** | Looker connector **cannot** connect to Looker instances inside VPC-SC | Serve VPC-SC-bound users via native Looker UI or document explicit direct-BigQuery authorized view path. |
| **Trace Explorer Retention** | `30` days (Core Assistant); payloads redacted by default | Export long-term audit telemetry to Cloud Logging / BigQuery Log Analytics without unredacted PII. |
| **Dual-Location & Query Floor** | Writable `us-central1`; read-only public `US`; `>= 52_428_800` B cap | Reject cross-location joins pre-flight; run `ga4_obfuscated_sample_ecommerce` BigFrames demos in `US` only. |

## Consequences and Verification

- **Positive:** One versioned semantic definition serves BI, conversational APIs, Gemini Enterprise, and spreadsheets; zero ungoverned CSV copies; deterministic detection of SQL drift (`Break-It #15a`); full W3C trace correlation across tools and Model Armor.
- **Costs & Operational Overhead:** Teams must run automated cross-layer drift checks whenever a KPI changes in LookML, dbt MetricFlow, or Context Sets, maintain a `50+` question golden eval set in CI, and honor the Looker Studio Pro VPC-SC boundary during network design.
- **Verification Mapping:** Lesson `09.1` proves metric-drift detection and `lookupContext` budget packing; Lesson `09.2` proves `geminidataanalytics.googleapis.com` REST attribution, Looker workflow schemas, eval scoring, and Break-It `#15a` blocking; Lesson `09.3` validates Federated Query contracts, `acl_info` policies, VPC-SC perimeters, and W3C span trees; Lesson `09.4` verifies Data Preparation/Canvas SQL lineage, lazy `bigframes` dual-location safety, and Connected Sheets / Looker Studio Pro masking preservation.

## Official Documentation Links

- [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics)
- [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)
- [Knowledge Studio Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets)
- [Knowledge Catalog About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)
- [Looker Introduction](https://docs.cloud.google.com/looker/docs/intro)
- [What Is LookML?](https://docs.cloud.google.com/looker/docs/what-is-lookml)
- [Gemini Enterprise Agents Overview](https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview)
- [Connect BigQuery to Gemini Enterprise](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/connect-bigquery)
- [Import & Govern Custom MCP Servers via Agent Registry](https://docs.cloud.google.com/gemini/enterprise/docs/connectors/custom-mcp-server/import-govern-mcp-server-agent-registry)
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Manage MCP Tools in Agent Registry](https://docs.cloud.google.com/agent-registry/manage-mcp-tools)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
