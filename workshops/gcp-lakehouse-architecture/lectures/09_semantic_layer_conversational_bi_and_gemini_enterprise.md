# Lecture 09 — Semantic Layer, Conversational BI & Gemini Enterprise

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Companion Module:** [Module 09 — Semantic Layer, Conversational BI & Gemini Enterprise](../09_semantic_layer_conversational_bi_and_gemini_enterprise/README.md) (`09.1`, `09.2`, `09.4` `LIVE-CORE`; `09.3` `LIVE-OPT-IN`)
**Companion ADR:** [ADR 09 — Unified Semantic Layer, Conversational BI & Gemini Enterprise](../architectures/09_unified_semantic_layer_conversational_bi_and_ge_adr.md)
**Navigation:** [Lectures Hub](./README.md) · [Compass Notebook](../00_setup_and_gcp_lakehouse_compass.ipynb) · [References Hub](../references/README.md)

## Intuition First

Picture an international railway where the timetable board lists departure times in UTC, the station announcer reads local summer time, and the mobile app guesses based on yesterday's departures. Every passenger sees a crisp, confident number, and half of them miss their train.

Enterprise analytics exhibits the exact same failure whenever teams store clean Silver and Gold tables without a single **semantic contract**. A physical column named `total_usd` says nothing about whether canceled orders are excluded, whether returns have been subtracted, which join key links orders to customer tiers, or whether fiscal Q1 starts on January 1 or February 1. Humans work around those gaps with tribal memory and Slack threads; conversational AI models fill those gaps with statistically plausible hallucinations.

Module `09` closes the last mile between governed lakehouse storage and human or agent decision-making across four layered planes:

1. **Unified Semantic Layer (`09.1`):** Author business logic once and synchronize it across **Looker LookML**, **dbt MetricFlow**, and **Knowledge Studio `Context Sets`**, exposing bounded metadata payloads via `projects.locations.lookupContext` and the `lookup_context` Remote MCP tool.
2. **Programmatic Conversational BI & Agentic Monitoring (`09.2`):** Ground **BigQuery Conversational Analytics** (`geminidataanalytics.googleapis.com`) and **Looker Conversational Analytics** (Explore Data Agents, Dashboard Data Agents, Triggered and Scheduled Agentic Workflows) on certified definitions, then gate releases with accuracy and faithfulness evaluations.
3. **Enterprise Workforce AI (`09.3`):** Connect **Gemini Enterprise** to structured Data Cloud sources in place via **Federated Query Mode** (Remote MCP plus automatic read-only Knowledge Catalog), custom MCP servers governed through Agent Registry, **Workflow Builder**, `acl_info` workforce ACL propagation, VPC Service Controls, and W3C OpenTelemetry **Trace Explorer** spans.
4. **Native Studio & Governed Last-Mile BI (`09.4`):** Empower analysts and data scientists in **BigQuery Studio Data Preparation**, **Data Canvas**, **Colab Enterprise / BigFrames**, **Connected Sheets**, and **Looker Studio Pro** without breaking dynamic data masking, row-level security (RLS), or lineage via local CSV downloads.

> **Math Intuition Bridge:** Connect embedding retrieval, token-budget knapsack sizing, evaluation confidence intervals, and columnar DataFrame execution to [Math Concept Index](../../../learning/00-math-for-ai/concept_index.md), [Linear Algebra for Embeddings](../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb), [Statistics for Evaluation](../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb), [Vectorized vs. Row-Based Processing](../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb), [LLM-as-Judge from Scratch](../../../learning/14-evaluation-and-llm-as-judge/03_llm_as_judge_from_scratch.ipynb), and [MCP & A2A Protocols](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

## End-to-End Semantic and Consumption Dataflow

Every query surface—BI dashboard, natural-language chat, Gemini Enterprise assistant, notebook DataFrame, or spreadsheet pivot—should resolve semantics from the same cataloged definitions and execute in-database under identical IAM, RLS, and masking controls.

```mermaid
flowchart LR
    subgraph Storage["Lakehouse Tables (us-central1 + Borderless)"]
        NAT["BigQuery Native<br/>& Managed Iceberg"]
        PCNT["Lakehouse Iceberg REST<br/>(4-Part P.C.N.T)"]
        XCL["Cross-Cloud Connections<br/>& Federated Catalogs"]
    end

    subgraph Semantics["Unified Semantic Control Plane"]
        LOOKML["Looker LookML<br/>(Models, Explores, PDTs,<br/>Datagroups, Access Grants)"]
        METRIC["dbt MetricFlow<br/>(manifest.json -> metadataJobs<br/>IMPORT to Knowledge Catalog)"]
        CTX["Knowledge Studio Context Sets<br/>(EntryGroup type=context-set:<br/>agents, table-context, concept,<br/>knowledge-base, learnings)"]
    end

    subgraph Runtime["Conversational & Enterprise Execution"]
        GDA["geminidataanalytics.googleapis.com<br/>(AuthorizedSession REST +<br/>x-goog-user-project)"]
        LAGT["Looker Data Agents &<br/>Agentic Workflows<br/>(Triggered / Scheduled + KDA)"]
        GEME["Gemini Enterprise<br/>(Federated Query Mode MCP +<br/>Workflow Builder + acl_info)"]
        GUARD["Safety & SQL Guard<br/>(sql_guard + DLP v2 -><br/>Regional Model Armor)"]
    end

    subgraph Surfaces["Analyst & Executive Surfaces"]
        ST["BQ Studio Prep,<br/>Data Canvas & BigFrames"]
        SHEET["Connected Sheets &<br/>Looker Studio Pro"]
        OBS["Trace Explorer &<br/>Eval Regression Suite"]
    end

    NAT --> LOOKML
    PCNT --> LOOKML
    NAT --> METRIC
    METRIC --> CTX
    NAT --> CTX
    PCNT --> CTX
    XCL --> GDA
    LOOKML --> LAGT
    LOOKML --> GDA
    CTX --> GDA
    CTX --> GEME
    NAT --> GEME
    GDA --> GUARD
    GEME --> GUARD
    GUARD --> OBS
    LAGT --> OBS
    LOOKML --> SHEET
    NAT --> SHEET
    NAT --> ST
    PCNT --> ST
```

## Unified Semantic Layer Architecture

### Looker LookML Internals

**LookML** (*Looker Modeling Language*) is a declarative dependency language that separates query structure (table relationships and join cardinality) from query content (dimensions, aggregates, calculations, and filters). Because LookML is dialect-independent, Looker's SQL generator compiles business-level field selections into optimized GoogleSQL against BigQuery native tables, views, and four-part Iceberg catalog tables (`project.catalog.namespace.table` or scoped `project_id.dataset_name.table_name`).

Four primitives carry production LookML workloads on BigQuery:

1. **Models:** A model file binds to a single BigQuery connection (service account, OAuth, or Application Default Credentials, including BigQuery QuickStart Connection in Looker Google Cloud core), enforces access grants, lists included view files, and specifies join topologies (`many_to_one`, `one_to_one`, `one_to_many`) so symmetric aggregates prevent double-counting on fan-out joins.
2. **Explores:** An Explore is the governed query entry point exposing a curated field set from joined views so business users build pivots, filters, and visualizations without writing SQL or LookML. (For ad-hoc exploration without Git or LookML, **Self-service Explores** connect directly to BigQuery tables or uploaded files, though certified KPIs belong in version-controlled LookML.)
3. **Persistent Derived Tables (PDTs):** Derived tables defined either in SQL or as LookML **native derived tables** (`explore_source`) can materialize into a BigQuery scratch dataset (`Temp Project` and `Temp Database`) and regenerate automatically. Persistence options include trigger-based (`datagroup_trigger`, `sql_trigger_value`, `interval_trigger`), time-based (`persist_for`), and database-managed `materialized_view: yes`. BigQuery also supports **incremental PDTs** (appending fresh partitions instead of full rebuilds) and **aggregate tables** for aggregate awareness. When a BigQuery connection uses user OAuth, configure a dedicated service account under **PDT Overrides** because the background Looker regenerator has no interactive user token.
4. **Datagroups:** Declared with `datagroup`, these rules pair `sql_trigger` (for example, checking the latest completed medallion batch watermark), `interval_trigger`, and `max_cache_age` to synchronize BigQuery ETL completion with query-cache invalidation, PDT rebuilds, and scheduled deliveries.

### dbt MetricFlow and Knowledge Catalog Managed Connectivity

Engineering-led analytics teams often define transformation DAGs and metric graphs in **dbt Core** or **dbt Cloud** using **MetricFlow** semantic models, entities, dimensions, and measures. Rather than maintaining a parallel manual dictionary inside Google Cloud, Knowledge Catalog ingests dbt artifacts through Managed Connectivity (`gcloud alpha dataplex dbt metadata-jobs create` or `projects.locations.metadataJobs.create` with `type: "IMPORT"`).

Reading `manifest.json`, `catalog.json`, `run_results.json`, and `sources.json`, the import populates dbt models, MetricFlow semantic models and metrics, test outcomes, source freshness, exposures, and `reference` plus `schema-join` `EntryLinks`. Any downstream agent querying Knowledge Catalog immediately sees the same certified metric formulas and test statuses that govern CI/CD.

### Knowledge Studio Context Sets and `lookupContext` Token Budgeting

**Knowledge Studio** (Preview) turns passive catalog metadata into an active grounding plane across three views: **New chat** (conversational exploration over an interactive **Context graph**), **Context sets**, and **Enrichments** (automated tasks that mine schemas, SQL logs, SOPs, and wikis into human-reviewed `changeRequests`).

A **Context Set** is a specialized Knowledge Catalog entry group (`EntryGroup.type = "context-set"`) that hermetically packages domain knowledge using `document` and `query-template` system entry types:

| Context Set Slot | Resource Path Pattern | Purpose in Grounding |
| :--- | :--- | :--- |
| **Root Index** | `agents` | Directs models to the domain scope, preferred assets, and routing hints. |
| **Table Context** | `assets/*` (linked via `entryLinkTypes/reference`) | Attaches curated column semantics, key join paths, and quality signals for specific BigQuery or Iceberg tables. |
| **Business Concepts** | `documents/concepts/*` | Defines authoritative formulas (for example, `net_revenue_usd = SUM(total_usd - refund_usd) WHERE status = 'COMPLETED'`), fiscal calendars, and exclusions. |
| **Knowledge Base** | `documents/policies/*` | Stores standard operating procedures, compliance restrictions, and reporting caveats. |
| **Learnings** | `documents/learnings/*` | Records validated self-learning corrections from reviewed query failures without mutating physical schemas. |

Agents consume Context Sets either through built-in first-party integrations (Gemini in BigQuery Conversational Agent, Data Engineering Agent, and Gemini Enterprise's **Enable Knowledge Catalog** connector setting) or programmatically through `projects.locations.lookupContext` and the hosted `lookup_context` Remote MCP tool (`https://dataplex.googleapis.com/mcp`). Each call accepts up to **`10` resources**, renders an LLM-ready **`yaml`**, **`json`**, or **`xml`** payload (schemas, discovered joins, golden queries, profiles, and Auto-DQ status), and respects a soft **`context_budget`** token target.

### Operational Sizing: Context Budget Allocation

Packing too many wide tables into `lookupContext` truncates golden queries and business concepts, while omitting join definitions triggers wrong-key hallucinations. Size the soft `context_budget` deterministically by prioritizing invariant contracts over raw column histograms:

$$T_{\text{used}} = T_{\text{index}} + \sum_{i \in S} \left(T_{\text{schema}, i} + T_{\text{joins}, i} + T_{\text{concepts}, i} + T_{\text{golden}, i}\right) \le B_{\text{soft}}$$

Here $T_{\text{index}}$ is the fixed `agents` index overhead, $S$ is the selected asset set ($\lvert S \rvert \le 10$), and $B_{\text{soft}}$ is the soft token budget (for example, `4,000` tokens for fast interactive turns on `gemini-3.8-flash`). In Python, verify the allocation before calling the API:

```python
selected_tokens = index_tokens + sum(
    a["schema"] + a["joins"] + a["concepts"] + a["golden"] for a in assets[:10]
)
utilization = selected_tokens / soft_budget
```

### Comparing the Three Semantic Layers

| Criterion | Looker LookML | dbt MetricFlow | Knowledge Studio Context Sets |
| :--- | :--- | :--- | :--- |
| **Primary Consumer** | BI dashboards, Explores, Connected Sheets, Looker Data Agents | Analytics engineering pipelines, dbt CI/CD, downstream SQL/BI | BigQuery Conversational Analytics, Gemini Enterprise, ADK/MCP agents |
| **SQL Generation** | Deterministic Looker SQL generator with symmetric aggregates | Compiled semantic SQL via MetricFlow engine | LLM-grounded SQL guided by schemas, concepts, joins, and golden queries |
| **Authorization Model** | Model access grants, user attributes, BigQuery OAuth / SA | Warehouse IAM & dataset/view grants | Knowledge Catalog IAM + BigQuery IAM, RLS, and `DataPolicy` v2 |
| **Persistence & Caching** | PDTs, incremental PDTs, aggregate tables, `datagroup` triggers | Materialized tables, incremental models, views | Metadata-only `EntryGroup` (`type = "context-set"`); zero data copy |
| **Best Enterprise Role** | Authoritative governed BI + deterministic Explore query compilation | Versioned ELT transformation + metric-as-code source | Cross-engine AI grounding layer unifying LookML, dbt, SOPs, and `P.C.N.T` tables |

## Conversational Analytics API, Looker Agentic Workflows & Evals

### Programmatic BigQuery Conversational Analytics (`geminidataanalytics.googleapis.com`)

Google Cloud exposes **Conversational Analytics** across BigQuery native tables, four-part **Lakehouse Iceberg REST catalog (`P.C.N.T`)** tables, and borderless cross-cloud tables through `geminidataanalytics.googleapis.com` (see [Lakehouse Conversational Analytics](https://docs.cloud.google.com/lakehouse/docs/conversational-analytics) and [BigQuery Conversational Analytics](https://docs.cloud.google.com/bigquery/docs/conversational-analytics)). In a lean, JVM-free Python environment without extra preview GAPIC wheels, invoke the API cleanly through `google.auth.transport.requests.AuthorizedSession` with `x-goog-user-project: <PROJECT_ID>` (`lakehouse_lab.catalog_ops.build_conversational_analytics_headers()`).

Key architectural guardrails for every programmatic turn:

1. **Safety Before Model & After Output:** Screen user prompts and returned summaries with Cloud DLP v2 strictly before Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`). Never mutate project-wide Model Armor floor settings.
2. **Explicit Read-Only SQL & Cost Cap:** Validate any generated SQL locally with `lakehouse_lab.sql_guard.validate_sql_guardrails(..., readonly=True, max_bytes_billed=cfg.max_bytes_billed)` (`>= 52_428_800` bytes / `50 MiB` floor) and check `detect_cross_location_join()` so an agent never mixes `US` public datasets with `us-central1` writable tables.
3. **Canonical Model Selection:** Use `gemini-3.8-flash` (`global`) for interactive low-latency conversational turns and `gemini-4-argon` (`global`) for complex multi-CTE synthesis or LLM-as-judge faithfulness grading.

### Looker Conversational Analytics and Agentic Workflows

Looker's Conversational Analytics separates **semantic intent selection** from **SQL composition**. Gemini reads LookML metadata (`name`, `label`, `description`, `type`, `dimension_group`, and `synonyms`) while ignoring `hidden` fields, and resolves filter values via `allowed_value`, sample data (up to `100` values), or fuzzy calls to Looker's suggestion API. Gemini emits structured query parameters—fields, filters, sorts, and limits—and **Looker itself generates and executes the SQL**, guaranteeing that LookML join paths, symmetric aggregates, access grants, and user attributes cannot be bypassed by prompt drift.

Looker ships three complementary agentic patterns:

- **Explore Data Agents:** Shareable agents wired to **up to five Explores** for cross-domain questions, configured with custom instructions (persona, glossary, default filters) and **verified ("golden") queries**. Teams can publish Explore agents to **Gemini Enterprise** (Preview), embed them via iframes, or invoke them through the Conversational Analytics API. Optional **Advanced Analytics** turns natural-language prompts into Python executed inside a Google-managed sandbox.
- **Dashboard Data Agents:** Every user-defined and LookML dashboard carries one shared default agent spanning the dashboard and its query-linked tiles. In LookML dashboards, teams version-control agents via the `agent` parameter (`is_dashboard_agent: yes`), `default_dashboard_agent`, and `enabled_dashboard_agent`, reusing shared guidance via LookML constants (`@{CONSTANT_NAME}`). One important constraint: **LookML dashboard agents do not support verified queries**.
- **Agentic Workflows (Preview):** Users turn natural-language prompts in Explore chats, Explore agents, or dashboard agents into automated monitoring and delivery:
  - **Triggered Agentic Workflows** check measures against threshold conditions every `15` or `30` minutes, hourly, daily, weekly, or monthly, alerting via **email, Slack, or the Looker mobile app** (via Firebase). Optional Gemini-powered **Key driver analysis** (disabled by default) explains which dimensions drove the breach.
  - **Scheduled Agentic Workflows** send recurring reports and natural-language summaries to **Slack or email** on a fixed cadence without a threshold condition, also with optional Key driver analysis.

### Data Agent Kit (DAK) Boundary Comparison

Teams frequently confuse **Conversational Analytics** with **Data Agent Kit (DAK)**. Keep the boundary crisp:

| Surface | Target Persona & Runtime | Core Role |
| :--- | :--- | :--- |
| **Conversational Analytics API & Looker Data Agents** | Business users, SaaS apps, embedded BI (managed cloud runtime) | End-user governed NL-to-SQL, LookML exploration, and scheduled/triggered insights. |
| **Gemini Enterprise Federated Query** | Enterprise workforce (web app, Workflow Builder, Agent Gallery) | Cross-source zero-copy Q&A blending Data Cloud MCP tools with corporate workflows. |
| **Data Agent Kit (DAK)** | Data engineers & developers inside local IDE / CLI coding agents | Developer-time skill pack and MCP configuration bundle accelerating SQL, pipeline, and database authoring—not an end-user BI runtime. |

### Break-It `#15a` Forensics: Ungrounded vs. Context-Set-Grounded SQL

When a business user asks *"What is Q2 net revenue by customer tier in `us-central1`?"*, an **ungrounded** model inspecting only raw column names on `orders_raw` and `customers` commonly makes two silent errors that still execute with `HTTP 200` in BigQuery:

1. **Metric-Definition Drift:** Computes `SUM(o.total_usd)` across all statuses (`CANCELLED`, `REFUNDED`, `SHIPPED`, `COMPLETED`) instead of applying the certified `net_revenue_usd` formula (`SUM(o.total_usd - COALESCE(o.refund_usd, 0))` filtered to `o.status = 'COMPLETED'`).
2. **Join-Key Fan-Out:** Joins `orders_raw` to `customers` on `o.region = c.region` (many-to-many Cartesian explosion per region) instead of the certified `schema-join` key `o.customer_id = c.customer_id`.

Syntax validation alone cannot catch either error because the SQL is completely valid GoogleSQL. **Context Sets** plus **semantic contract assertions** and **golden-query execution accuracy evals** catch both defects before a wrong number reaches a leadership deck.

### Operational Sizing: Execution Accuracy and Wilson Bounds

Evaluate Conversational BI on a curated benchmark of golden `(question, expected_sql, expected_result, required_filters)` items using **execution accuracy** (exact result-set match within floating-point tolerance) alongside **semantic faithfulness** (whether generated SQL honors required filters, join keys, and exclusions):

$$\hat{p} = \frac{k}{n}, \qquad \text{CI}_{0.95} \approx \frac{\hat{p} + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}$$

On a tiny `10`-question test set, `9/10` (`90%`) has a wide `95%` Wilson lower bound near `60%`; grow CI regression suites to at least `50`–`100` golden questions before claiming production readiness.

```python
import math
def wilson_lower(k: int, n: int, z: float = 1.96) -> float:
    p = k / n
    denom = 1.0 + (z * z) / n
    center = p + (z * z) / (2.0 * n)
    margin = z * math.sqrt((p * (1.0 - p)) / n + (z * z) / (4.0 * n * n))
    return (center - margin) / denom
```

## Gemini Enterprise Federated Query Mode, Workflows & Trace Explorer

### Ingestion vs. Federated Query Mode

**Gemini Enterprise** supports two integration paths with Google Cloud Data Cloud:

- **Ingested Data Stores:** Copies structured or unstructured BigQuery rows into a managed search index. Cross-project imports require granting the **Discovery Engine Service Account** `roles/bigquery.dataViewer`. Blended search can combine up to **`50` data stores**, though **blended search does not support data stores containing unstructured data imported from BigQuery**.
- **Federated Query Mode (Preview):** Queries **BigQuery, Spanner, Cloud SQL, and AlloyDB** in place over the **Model Context Protocol (MCP)** using each end user's own credentials—**zero data copy** and zero index staleness. Attaching a Data Cloud connector in federated query mode **automatically enables Knowledge Catalog (Preview)** on the Assistant tab, supplying read-only tools to discover accessible tables and retrieve technical and business context (including published Context Sets).

### Custom MCP Server Data Stores, Workflow Builder & Agent Gallery

To connect private lakehouse APIs or third-party systems, administrators attach **Custom MCP server data stores**. Gemini Enterprise calls the server's `tools/list` endpoint dynamically to discover tool schemas and annotations (`readOnlyHint`, `destructiveHint`). Because unvetted external tools pose exfiltration risk, **custom MCP data stores are disabled by default** and require an **Organization Policy Administrator** to lift the organization constraint; govern approved endpoints centrally through **Agent Registry** (`https://agentregistry.googleapis.com/mcp`, `roles/mcp.toolUser` plus data-plane roles).

In **Workflow Builder**, teams place MCP servers either as deterministic standalone steps or as dynamic tools available to Gemini Agent steps, combined with connector event triggers, read/write-back actions, conditional branching, loops, human-in-the-loop (HITL) approval gates, and sub-agent handoffs. Published workflows surface in **Agent Gallery** (*Made by Google*, *From your organization*, *Your agents*, and *Marketplace*, including A2A access requests).

### Workforce ACL Propagation, VPC-SC & Trace Explorer

Three security and observability controls are non-negotiable for enterprise rollout:

1. **Layered Access Control:** Enable data-store IAM (`data_store_access_control_enabled: true`, granting explicit roles such as `roles/discoveryengine.agentspaceUser`). For ingested BigQuery search indexes, pair a **Workforce Identity Pool** with an `acl_info` column (`user_id` and `group_id` principals) and `"aclEnabled": "true"` so search returns only rows the caller can read in BigQuery.
2. **VPC Service Controls (VPC-SC):** Place `discoveryengine.googleapis.com` inside the same perimeter (or bridged via directional least-privilege ingress/egress rules) as `bigquery.googleapis.com`, `biglake.googleapis.com`, `dataplex.googleapis.com`, and `storage.googleapis.com`. Remember the Knowledge Catalog VPC-SC rule: list both `bigquery.googleapis.com` and `storage.googleapis.com` in **restricted services** and **VPC accessible services**.
3. **W3C OpenTelemetry Traces (`Trace Explorer`):** OpenTelemetry instrumentation exports W3C traces for Core Assistant (retained **`30` days**), Workflow Builder agents, and Deep Research agents. Every request emits a nested span tree:

```text
/AssistantService.StreamAssist
  └── invoke_agent
        ├── apply_guardrail "Google Cloud Model Armor"   (correlates SanitizeOperation trace + spanId)
        └── execute_tool federated_search
              └── invoke_connector bigquery_federated_mcp
```

Prompt and response payloads inside spans stay **redacted by default** unless sensitive-content logging is explicitly turned on—keep default redaction enabled in production environments processing regulated data.

## BigQuery Studio Native Surfaces & Governed Last-Mile BI

### Data Preparation, Data Canvas & Lazy-Imported BigFrames

Not every lakehouse user needs a standalone BI deployment or a custom FastAPI app. **BigQuery Studio** embeds three native workflows directly above BigQuery and Lakehouse Iceberg tables:

- **Data Preparation:** Provides AI-assisted visual cleaning, schema mapping, filtering, null handling, and validation rules that compile into repeatable BigQuery SQL pipelines and automatically emit column- and table-level lineage into Knowledge Catalog.
- **Data Canvas:** Organizes ad-hoc exploration as a visual directed acyclic graph (DAG)—combining natural-language SQL generation, Knowledge Catalog join suggestions, inline charts, and one-click export to versioned SQL or notebooks.
- **Colab Enterprise & BigFrames over Iceberg:** Lets Python practitioners manipulate petabyte-scale BigQuery native tables, `us-central1` Iceberg tables, and read-only `US` public datasets (such as `ga4_obfuscated_sample_ecommerce` under `gs://lakehouse-public-data`) using familiar pandas-like syntax pushed down lazily to BigQuery SQL. In production Python libraries and lesson helpers, **import `bigframes` lazily inside runtime functions** (to keep CLI startup fast and isolate upstream NumPy timedelta deprecation warnings during pure-offline plan runs). For extended `bigframes.ml` and generative SQL tutorials, follow the sibling [BigQuery AI, ML & BigFrames Workshop](../../bigquery-ai-ml-bigframes/README.md).

### Connected Sheets & Looker Studio Pro Without CSV Sprawl

The fastest way to break a carefully engineered Zero-Trust Lakehouse is allowing analysts to click *Export to CSV* and email unmasked files around the organization. **Connected Sheets** and **Looker Studio Pro** eliminate local extracts by executing live queries in-database under the viewer's own credentials:

- **Connected Sheets (BigQuery & Looker):** Spreadsheets query BigQuery tables/views or governed **LookML models** (views, dimensions, measures, and saved Looks) using native pivot tables, charts, and formulas, with scheduled refreshes and Apps Script / Sheets API automation. On **Looker 25.20+**, the **Connected Sheets** quick link (Public Preview) inside the Explore actions gear menu opens a live sheet from Looker-hosted (original) or public/hybrid Looker (Google Cloud core) instances, and every query logs to Looker's System Activity **`History`** Explore.
- **Looker Studio Pro (Data Studio Pro):** Enabling **BI Connectors** exposes the **Looker connector** so self-service reports sit on top of certified LookML Explores. Looker (Google Cloud core) instances can accept complimentary Pro licenses via `gcloud` (`--linked-lsp-project-number`). Private-connection instances can link using the Looker instance ID, with one critical security boundary: **the Looker connector cannot connect to Looker instances placed inside a VPC Service Controls perimeter**.

Both surfaces preserve BigQuery **Row-Level Security (`FILTER USING`)** and **`DataPolicy` v2 / Cloud DLP Dynamic Data Masking** (`EMAIL_MASK`, `SHA256`, `ALWAYS_NULL`) at query time, ensuring two viewers opening the same report see only their authorized region and appropriately masked PII.

## Seven-Dimension Architectural Trade-Offs

| Pattern | Semantic Layer & BI Implementation | Strengths | Trade-Offs |
| :--- | :--- | :--- | :--- |
| **Pure Physical** | Materialized BI extract tables & ingested Gemini Enterprise search indexes | Predictable low-latency reads; supports offline snapshot audits | Data duplication, ETL lag, manual ACL sync (`acl_info`) required |
| **Copy-on-Write / Zero-Copy Bridge** | BigQuery Materialized Views, Looker `materialized_view: yes` PDTs, aggregate tables, incremental PDTs | Accelerates repeated BI & conversational scans without full rebuilds | Scratch-dataset & refresh-slot overhead; requires `datagroup` triggers |
| **Pure Logical (Metadata / Policy)** | Live LookML Explores, Knowledge Studio `Context Sets`, Gemini Enterprise Federated Query Mode (MCP), Connected Sheets over authorized views | Zero data copy; live RLS, `DataPolicy` v2 masking, and instant freshness | Query latency & slot bursts hit BigQuery directly; VPC-SC limits Looker Studio connector |
| **Hybrid Enterprise Default** | **Logical** Context Sets + LookML + Federated Query MCP for discovery and ad-hoc AI; **incremental PDTs / MVs** only for high-QPS executive dashboards | Single source of metric truth, zero CSV sprawl, bounded compute cost | Requires CI/CD parity checks aligning LookML, dbt MetricFlow, and Context Sets |

## Review Questions & Worked Answers

1. **Why must a BigQuery connection in Looker using OAuth define a separate service account in *PDT Overrides*?**
   *Answer:* User OAuth tokens exist only during interactive user sessions. Looker's background regenerator rebuilds Persistent Derived Tables asynchronously on `datagroup_trigger` or schedule ticks without a logged-in user, so it requires a dedicated service account scoped to read source tables and write the BigQuery scratch dataset (`Temp Project` / `Temp Database`).

2. **A team deploys a LookML dashboard agent (`is_dashboard_agent: yes`) and tries to attach 15 verified ("golden") queries to fix metric phrasing. Why does that fail, and what is the fix?**
   *Answer:* LookML dashboard agents do **not** support verified queries (they support custom instructions and shared LookML constants `@{CONSTANT_NAME}`). Move complex cross-domain Q&A requiring verified queries onto an **Explore Data Agent** (up to `5` Explores), or encode the exact formula as a first-class LookML measure and Knowledge Studio Context Set `concept` entry.

3. **Why did an ungrounded Conversational Analytics query return a `200 OK` result with `4x` inflated regional revenue in Break-It `#15a`?**
   *Answer:* SQL syntax validation and BigQuery execution succeed even when a query violates business semantics. Without Context Set `concept` formulas and `schema-join` links, the model omitted `status = 'COMPLETED'`, skipped refund subtraction, and joined `orders_raw` to `customers` on `region` (a many-to-many join causing row fan-out) rather than `customer_id`. Grounding via `lookupContext` plus contract validation and execution-accuracy evals eliminates both failures.

4. **When designing a Gemini Enterprise search app over BigQuery, what two limits constrain blended search and custom MCP servers?**
   *Answer:* First, blended search combines up to `50` data stores, and it **does not** support data stores containing unstructured data imported from BigQuery. Second, custom MCP server data stores are **disabled by default** and require an Organization Policy Administrator to lift the organization constraint before onboarding (ideally governed via Agent Registry).

5. **An enterprise moves its Looker (Google Cloud core) instance inside a VPC Service Controls perimeter and its Looker Studio Pro reports stop refreshing through the Looker connector. Why?**
   *Answer:* The Looker connector in Looker Studio / Data Studio Pro cannot connect to Looker instances inside a VPC Service Controls perimeter. Either serve VPC-SC-restricted users through native Looker dashboards/Explores, or evaluate perimeter-compliant direct BigQuery authorized views paired with LookML-aligned metrics.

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
- [Manage MCP Tools in Agent Registry](https://docs.cloud.google.com/agent-registry/manage-mcp-tools)
- [BigQuery Row-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/row-level-security-intro)
- [BigQuery Column-Level Security Introduction](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [VPC Service Controls Overview](https://docs.cloud.google.com/vpc-service-controls/docs/overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
