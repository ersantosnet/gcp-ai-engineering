# Conversational Analytics and BigQuery Data Agents

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

**Module:** `06_conversational_analytics_and_bigquery_data_agents` · **SDK Baseline:** `google-cloud-geminidataanalytics==0.13.7` · **Companion Docs:** [Module 06 README](../06_conversational_analytics_and_bigquery_data_agents/README.md) · [ADR-06](../architectures/06_adr_conversational_analytics_routing.md) · [Cheatsheet 06](../cheatsheets/06_ca_api_and_gemini_enterprise.md) · [Lectures Index](README.md)

## Learning Objectives

After completing this chapter, you will be able to:

1. Explain why stateless natural-language-to-SQL (NL2SQL) prompts fail on enterprise schemas and how the **Conversational Analytics API** (`geminidataanalytics.googleapis.com`) turns Knowledge Catalog metadata into governed, repeatable SQL execution.
2. Design Data Agent context according to the **3-Tier Context Priority** hierarchy (`P1` verified parameterized `ExampleQuery`, `P2` `GlossaryTerm` and Knowledge Catalog aspects, `P3` system instructions) and resolve conflicts deterministically.
3. Author versioned BigQuery Data Agents with `google-cloud-geminidataanalytics==0.13.7` **`v1`** primitives (`DataAgentServiceClient`, `ExampleQuery`, `QueryParameter`, `GlossaryTerm`, nested `Context.SchemaRelationship`, and `DatasourceReferences`).
4. Route analytical workloads (BigQuery, Looker Core, and Looker Studio) to `DataChatServiceClient.chat` (`v1`) while isolating `DataChatServiceClient.query_data` (`v1beta` / `v1alpha`) strictly to the **6 supported operational database engines**.
5. Stream and parse multi-turn `Message` frames, extract and safely render **Vega-Lite** chart specifications, enforce the `<= 20` recommended source budget (`100` hard cap) and `maximum_bytes_billed >= 50 MiB` floor, and attribute query spend with `ca-bq-job` and `data-agent-id` labels.

## First-Principles Mental Model

Raw SQL generation over database DDL solves syntax, not semantics. When a language model reads `CREATE TABLE` definitions in [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql), it sees column names and scalar types (`STRING`, `INT64`, `FLOAT64`), yet four sources of silent analytical error remain invisible in raw DDL:

1. **Duplicate and Staging Traps:** `kc_ai_workshop.tmp_retail_revenue_dump_v2` contains the phrase `revenue`, making it a strong lexical match for revenue questions, yet it doubles every third order (`WHERE MOD(order_id, 3) = 0`) and retains `Cancelled` rows.
2. **Cryptic Domain Encodings:** `kc_ai_workshop.fintech_loan_ledger` stores delinquency in `dpd_bkt_cd` (`B0` through `B4`), coupon rates in basis points (`int_accr_bp`, requiring division by `10000.0`), and write-offs in binary `woff_flg`.
3. **Hidden Exclusion Predicates:** Both `Net Realized Margin` (excluding `status IN ('Cancelled', 'Returned')`) and `30-Day Unplanned Readmission Rate` (excluding `is_planned_transfer = TRUE` and `discharge_code IN ('AMA', 'EXPIRED', 'HOSPICE')`) depend on business rules absent from relational constraints.
4. **Join Ambiguity and Fan-Out:** Joining `fintech_loan_ledger` (`300` rows) to `fintech_acct_balances` (`150` rows) on `acct_id` changes row grain; joining through `stg_pii_leak_demo` accidentally exposes `contact_email` originating from `kc_banking_customers_pii`.

The Conversational Analytics API treats a **Data Agent** as a server-managed semantic compiler sitting between natural language and a read-only SQL engine. Instead of rebuilding a custom prompt string in every application, data platform engineers publish a typed `Context` object (`staging_context` during review, `published_context` in production) bound to an explicit allowlist of tables, verified SQL templates, glossary entries, and join paths.

```mermaid
flowchart TB
    USR["Analyst or Downstream App"] --> DISP{"Target Engine Router (ca_client.py)"}
    DISP -->|"BigQuery, Looker, Looker Studio"| CHAT["DataChatService.Chat (v1 streaming)"]
    DISP -->|"6 Operational DB Engines Only"| QD["DataChatService.QueryData (v1beta unary)"]

    CHAT --> DA["DataAgent Resource (DataAgentService v1)"]
    DA --> CTX["published_context (<= 20 sources rec., 100 hard cap)"]
    CTX --> P1["P1: Verified @param ExampleQuery"]
    CTX --> P2["P2: GlossaryTerm and KC Aspects"]
    CTX --> P3["P3: System Instructions"]
    CTX --> REL["Context.SchemaRelationship (nested)"]

    P1 & P2 & P3 & REL --> PLAN["SQL and Visualization Planner"]
    PLAN --> BQ["BigQuery Execution (max_bytes_billed >= 50 MiB)"]
    BQ --> LBL["Job Labels: ca-bq-job=true, data-agent-id"]
    BQ --> OUT["Streamed v1 Message: text, schema, data, chart (Vega-Lite)"]

    QD --> OPS["AlloyDB PG | Cloud SQL PG | Cloud SQL MySQL | Spanner GoogleSQL | Bigtable | Firestore MongoDB"]
```

Separating `DataAgent` definition (control plane) from `Chat` execution (data plane) establishes three production properties. First, every business application calling the same `data_agent_id` inherits identical KPI formulas without copying prompt files across repositories. Second, Data Agent mutations pass through Git pull requests, automated SQL guardrails, and evaluation gates before promotion from `staging_context` to `published_context`. Third, IAM permissions remain enforced per caller on both the Data Agent resource and the underlying BigQuery tables, so a Data Agent never grants broader row access than the calling principal holds.

## Three-Tier Context Priority

Not all authored context carries equal weight when the planner synthesizes SQL. The Conversational Analytics API resolves ambiguity through a **3-Tier Context Priority** hierarchy (`P1` overrides `P2`, and `P2` overrides `P3`).

Authoring higher-priority artifacts removes degrees of freedom from code generation, as summarized in the priority matrix below.

| Tier | Artifact | Proto Field (`v1`) | Precision | Maintenance Cost | Best Used For |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **`P1`** | Verified parameterized SQL | `Context.example_queries` (`ExampleQuery` + `QueryParameter`) | Highest (locks joins, filters, rounding, aliases) | Medium (re-test on schema changes) | Board-level KPIs, regulatory ratios, multi-table aggregations |
| **`P2`** | Business glossaries & catalog aspects | `Context.glossary_terms` (`GlossaryTerm`) + Knowledge Catalog aspects & `Context.SchemaRelationship` | High (standardizes vocabulary, codes, join keys) | Low–Medium (shared across many agents) | Coded columns (`dpd_bkt_cd`), synonyms (`NPL`, `ILR`), unit scaling (`10000.0`), join paths |
| **`P3`** | System instructions | `Context.system_instruction` | Lowest (advisory natural language) | Low (single Markdown/YAML block) | Formatting preferences, rounding conventions, chart defaults, refusal tone |

### How Conflict Resolution Works in Practice

Consider an analyst asking: *"What is our Net Realized Margin in EMEA by category?"*

1. **Without `P1`, `P2`, or `P3`:** The planner scans table names, risks selecting `tmp_retail_revenue_dump_v2`, or runs `SUM(sale_price * quantity)` on `thelook_orders_copy` without subtracting `unit_cost` or filtering out `Cancelled` and `Returned` orders.
2. **With `P3` only:** A prose instruction saying *"Exclude bad orders and report net margin"* leaves room for interpretation; the planner may exclude `Processing` rows alongside `Cancelled` rows, or omit `Returned` rows entirely.
3. **With `P2` added:** `GlossaryTerm` entries imported from [`data/glossary_seed.json`](../data/glossary_seed.json) map `"realized margin"` and `"net profit dollars"` to `retail_fct_orders_certified.gross_margin_usd` and define the exact exclusion list `status NOT IN ('Cancelled', 'Returned')`.
4. **With `P1` added:** A verified `ExampleQuery` specifies the exact `SELECT`, `FROM`, `WHERE region = @region AND status NOT IN ('Cancelled', 'Returned')`, `GROUP BY category`, and `ORDER BY` structure, binding `@region = 'EMEA'` through a typed `QueryParameter`.

> [!IMPORTANT]
> Never encode a conflicting rule in `P3` expecting it to patch an outdated `P1` query. Because `P1` takes precedence over `P3`, stale `ExampleQuery` templates silently keep producing the old KPI formula until updated or removed.

### Authoring Effective System Instructions (`P3`)

Although `P3` sits lowest in override priority, structured `P3` instructions strongly improve response consistency for questions that do not match a `P1` template verbatim. Write `P3` instructions as concise, structured YAML or bulleted directives covering four elements:

- **Role and scope:** Name the certified business domain (`kc_ai_workshop` certified `GOLD` tables) and state what is out of scope (`tmp_retail_revenue_dump_v2`, `stg_pii_leak_demo`, `thelook_users_copy`, `kc_banking_customers_pii`).
- **Presentation defaults:** Specify currency rounding (`ROUND(..., 2)`), ratio precision (`4` decimals), date granularity, and whether excluded statuses must appear in the prose summary.
- **Disambiguation policy:** Tell the agent when to ask a clarifying question versus apply a default (for example, defaulting delinquency inquiries to `30+ DPD` buckets `B2`, `B3`, `B4` while noting `Regulatory Default` is `B4` or `woff_flg = 1`).
- **Data quality caveats:** Instruct the agent to surface freshness or completeness disclaimers whenever an asset such as `ins_claims_txn` fails Auto Data Quality checks.

For deeper foundational techniques on prompt layout and structured outputs, see [Context Engineering](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) and [Structured Outputs and Function Calling](../../../learning/12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb).

## SDK Version Split and API Surface

`google-cloud-geminidataanalytics==0.13.7` ships two distinct protobuf namespaces that developers routinely confuse: the stable default **`v1`** namespace (`from google.cloud import geminidataanalytics`) and the preview **`v1beta`** / **`v1alpha`** namespaces (`from google.cloud import geminidataanalytics_v1beta`).

The table below isolates every verified class, field, and engine restriction in `google-cloud-geminidataanalytics==0.13.7`.

| Capability / Proto | Module Version | Verified Fields / Methods | Common Migration Mistake |
| :--- | :---: | :--- | :--- |
| `DataAgentServiceClient` | **`v1`** (default) | `create_data_agent`, `get_data_agent`, `list_data_agents`, `update_data_agent`, `delete_data_agent` | Importing from `v1alpha` unnecessarily |
| `DataChatServiceClient.chat` | **`v1`** (default) | Server-streaming `ChatRequest` -> `Iterable[Message]`; supports `conversation_reference`, `data_agent_context`, or `inline_context` | Expecting a unary JSON object instead of iterating streamed frames |
| `DatasourceReferences` (`v1`) | **`v1`** (default) | `bq` (`BigQueryTableReferences`), `studio` (`StudioDatasourceReferences`), `looker` (`LookerExploreReferences`) | Passing operational database references into `v1` `DatasourceReferences` |
| `ExampleQuery` | **`v1`** (default) | `natural_language_question`, `sql_query`, `parameters` (`Sequence[QueryParameter]`) | Importing non-existent `VerifiedQuery` or `ParameterizedQuery` |
| `QueryParameter` | **`v1`** (default) | `name`, `description`, `data_type` (for example `"STRING"`, `"INT64"`, `"DATE"`) | Using positional tuples or omitting `@param` binding names |
| `GlossaryTerm` | **`v1`** (default) | `display_name`, `description`, `labels` (list of synonym strings) | Passing `synonyms=` instead of `labels=` |
| `Context.SchemaRelationship` | **`v1`** (default) | Nested on `Context`; `left_schema_paths`, `right_schema_paths` (`Context.SchemaRelationship.SchemaPaths(table_fqn=..., paths=[...])`) | Importing `geminidataanalytics.SchemaRelationship` at top level (`AttributeError`) |
| `DataChatServiceClient.query_data` | **`v1beta` / `v1alpha`** | Unary `QueryDataRequest(parent, prompt, context=QueryDataContext(datasource_references=...))` -> `QueryDataResponse` | Calling `query_data` on BigQuery, Looker, or Looker Studio |

### Strict Engine Boundary: `Chat` (`v1`) vs. `QueryData` (`v1beta`)

`DataChatService.QueryData` exists specifically to generate and optionally execute queries against **operational databases** in a single request-response cycle. In `google-cloud-geminidataanalytics==0.13.7`, `QueryData` supports **exactly 6 operational database engines**:

1. **AlloyDB for PostgreSQL** (`alloydb_postgresql` -> `AlloyDbReference`)
2. **Cloud SQL for PostgreSQL** (`cloud_sql_postgresql` -> `CloudSqlReference`)
3. **Cloud SQL for MySQL** (`cloud_sql_mysql` -> `CloudSqlReference`)
4. **Spanner (GoogleSQL dialect)** (`spanner_googlesql` -> `SpannerReference`)
5. **Bigtable** (`bigtable`)
6. **Firestore (MongoDB-compatible edition)** (`firestore_mongodb`)

**BigQuery, Looker Core, and Looker Studio are explicitly excluded from `QueryData`.** Analytical warehouse and BI queries must always flow through `DataChatServiceClient.chat` (`v1`). Conversely, when an enterprise application needs both historical revenue from BigQuery and live order holds from AlloyDB or Spanner, an orchestrating Google ADK agent (covered in [Lecture 08](08_adk_agents_hosted_mcp_and_safety.md)) maintains two separate typed call paths and merges the structured results after execution.

[`kc_ai_lab/ca_client.py`](../kc_ai_lab/ca_client.py) encodes this routing invariant as a fail-fast validator before any network RPC executes:

```python
from kc_ai_lab.ca_client import (
    ALLOWED_CHAT_DATASOURCES,
    ALLOWED_QUERY_DATA_ENGINES,
    validate_chat_datasources,
    validate_query_data_engine,
)

# Valid v1 analytical Chat datasources: {"bigquery", "looker", "studio"}
assert validate_chat_datasources(["bigquery", "looker"]) == ["bigquery", "looker"]

# Valid v1beta QueryData operational engines (exactly 6)
assert validate_query_data_engine("alloydb-postgresql") == "alloydb_postgresql"
assert len(ALLOWED_QUERY_DATA_ENGINES) == 6

# Explicit fail-fast rejection for BigQuery and Looker on QueryData
for invalid_engine in ("bigquery", "bq", "looker", "studio"):
    try:
        validate_query_data_engine(invalid_engine)
    except ValueError as exc:
        print(f"Blocked before RPC: {exc}")
```

Validating at the client boundary prevents confusing protobuf or `INVALID_ARGUMENT` RPC failures in production and enables deterministic offline unit tests with zero cloud calls.

## Context-as-Code Data Agent Lifecycle

Treating a Data Agent as an immutable, version-controlled deployment artifact avoids "console drift" where an analyst edits a system instruction directly in Google Cloud Console without updating Git or re-running evaluation tests.

```mermaid
stateDiagram-v2
    [*] --> AuthoredInGit: "PR edits ExampleQuery, GlossaryTerm, instructions"
    AuthoredInGit --> StaticGates: "sql_guard + source count <= 20 + >= 50 MiB"
    StaticGates --> AuthoredInGit: "Violation detected"
    StaticGates --> StagingContext: "create_data_agent / update_data_agent (staging_context)"
    StagingContext --> EvalGate: "Run eval_golden_20.jsonl paired bootstrap"
    EvalGate --> AuthoredInGit: "Regression or KPI drift"
    EvalGate --> PublishedContext: "Promote to published_context + ledger record"
    PublishedContext --> StagingContext: "Next version PR"
    PublishedContext --> Deleted: "delete_data_agent (teardown_owner)"
    Deleted --> [*]
```

### Validating `ExampleQuery` Templates Before Publishing

Every `P1` `ExampleQuery` shipped to `DataAgentServiceClient` should first pass [`kc_ai_lab/sql_guard.py`](../kc_ai_lab/sql_guard.py) to guarantee four invariants: read-only `SELECT` / `WITH` semantics, zero DDL/DML keywords, zero `INFORMATION_SCHEMA` introspection, and zero references to `TRAP_TABLES` (`tmp_retail_revenue_dump_v2`) or `RESTRICTED_TABLES` (`thelook_users_copy`, `kc_banking_customers_pii`, `stg_pii_leak_demo`).

Below is the verified `v1` builder pattern from [`kc_ai_lab/ca_client.py`](../kc_ai_lab/ca_client.py) and Lesson `06.2` targeting our 4-vertical `kc_ai_workshop` schema:

```python
from google.cloud import geminidataanalytics
from google.protobuf import wrappers_pb2
from kc_ai_lab.ca_client import (
    build_bigquery_data_agent,
    build_example_query,
    build_schema_relationship,
    get_data_agent_client,
)
from kc_ai_lab.config import MIN_BYTES_BILLED, load_config
from kc_ai_lab.datasets import RESTRICTED_TABLES, TRAP_TABLES, load_glossary_seed
from kc_ai_lab.ledger import record_resource
from kc_ai_lab.sql_guard import validate_sql_guardrails

P1_NET_MARGIN_SQL = (
    "SELECT category, "
    "ROUND(SUM((sale_price - unit_cost) * quantity), 2) AS net_realized_margin_usd "
    "FROM `kc_ai_workshop.retail_fct_orders_certified` "
    "WHERE region = @region AND status NOT IN ('Cancelled', 'Returned') "
    "GROUP BY category ORDER BY net_realized_margin_usd DESC"
)

P1_DEFAULT_SQL = (
    "SELECT prod_seg_cd, "
    "COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1) AS regulatory_defaults, "
    "COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')) AS delinquent_30plus, "
    "ROUND(AVG(int_accr_bp / 10000.0), 4) AS avg_interest_rate_decimal "
    "FROM `kc_ai_workshop.fintech_loan_ledger` "
    "WHERE prod_seg_cd = @prod_seg_cd GROUP BY prod_seg_cd"
)

P1_READMISSION_SQL = (
    "SELECT p.department, "
    "COUNT(*) AS eligible_encounters, "
    "ROUND(SAFE_DIVIDE(COUNTIF(f.readmitted_within_30d), COUNT(*)), 4) "
    "AS unplanned_30d_readmission_rate "
    "FROM `kc_ai_workshop.hc_encounters` AS e "
    "INNER JOIN `kc_ai_workshop.hc_readmission_flags` AS f "
    "  ON e.encounter_id = f.encounter_id "
    "INNER JOIN `kc_ai_workshop.hc_provider_dim` AS p "
    "  ON e.provider_id = p.provider_id "
    "WHERE e.is_planned_transfer = FALSE "
    "  AND e.discharge_code NOT IN ('AMA', 'EXPIRED', 'HOSPICE') "
    "  AND p.network_region = @network_region "
    "GROUP BY p.department ORDER BY unplanned_30d_readmission_rate DESC"
)

def build_governed_agent_request(
    project_id: str,
    location: str,
    dataset: str,
    data_agent_id: str,
    *,
    max_bytes_billed: int = MIN_BYTES_BILLED,
) -> geminidataanalytics.CreateDataAgentRequest:
    # 1. Fail-closed static SQL validation before constructing any protobuf
    for sql in (P1_NET_MARGIN_SQL, P1_DEFAULT_SQL, P1_READMISSION_SQL):
        guard = validate_sql_guardrails(
            sql,
            readonly_only=True,
            max_bytes_billed=max_bytes_billed,
            blocked_tables=TRAP_TABLES | RESTRICTED_TABLES,
        )
        if not guard.ok:
            raise ValueError(f"Unsafe ExampleQuery rejected: {guard.errors}")

    # 2. P1: Parameterized ExampleQuery templates (no VerifiedQuery class exists in v1)
    examples = [
        build_example_query(
            "What is the Net Realized Margin by category for a region?",
            P1_NET_MARGIN_SQL,
            parameters=[{
                "name": "region",
                "description": "Sales region (North America, EMEA, APAC, LATAM)",
                "data_type": "STRING",
            }],
        ),
        build_example_query(
            "Show regulatory defaults, 30+ DPD counts, and decimal coupon rate by loan segment.",
            P1_DEFAULT_SQL,
            parameters=[{
                "name": "prod_seg_cd",
                "description": "Loan segment (SME, AUTO, MORTGAGE, PERSONAL)",
                "data_type": "STRING",
            }],
        ),
        build_example_query(
            "What is the 30-day unplanned readmission rate by department in a network region?",
            P1_READMISSION_SQL,
            parameters=[{
                "name": "network_region",
                "description": "Facility network (Metro-North, Valley-Central, Coastal-East)",
                "data_type": "STRING",
            }],
        ),
    ]

    # 3. P2: GlossaryTerm entries synchronized from Knowledge Catalog seed
    glossary_terms = [
        {
            "display_name": str(term["display_name"]),
            "description": str(term["description"]),
            "labels": [str(s) for s in term.get("synonyms", []) if str(s).strip()],
        }
        for term in load_glossary_seed()["terms"]
    ]

    # 4. Explicit allowlist of certified GOLD tables (7 <= 20 recommended budget)
    certified_tables = (
        "retail_fct_orders_certified",
        "thelook_products_copy",
        "fintech_loan_ledger",
        "fintech_acct_balances",
        "hc_encounters",
        "hc_readmission_flags",
        "hc_provider_dim",
    )
    agent = build_bigquery_data_agent(
        display_name="KC AI Mesh Certified Analyst",
        description="Versioned Data Agent grounded in kc_ai_workshop certified tables.",
        system_instruction=(
            "Prefer verified ExampleQuery templates for Net Realized Margin, Regulatory Default, "
            "and 30-Day Unplanned Readmission Rate. Never query tmp_retail_revenue_dump_v2, "
            "stg_pii_leak_demo, thelook_users_copy, or kc_banking_customers_pii. "
            "Round USD amounts to 2 decimals and state excluded statuses explicitly."
        ),
        table_refs=[(project_id, dataset, tbl) for tbl in certified_tables],
        example_queries=examples,
        glossary_terms=glossary_terms,
        data_agent_id=data_agent_id,
    )

    # 5. Nested Context.SchemaRelationship join hints (never top-level SchemaRelationship)
    ctx = agent.data_analytics_agent.published_context
    ctx.schema_relationships.extend([
        build_schema_relationship(
            f"{project_id}.{dataset}.fintech_loan_ledger",
            "acct_id",
            f"{project_id}.{dataset}.fintech_acct_balances",
            "acct_id",
        ),
        build_schema_relationship(
            f"{project_id}.{dataset}.hc_encounters",
            "encounter_id",
            f"{project_id}.{dataset}.hc_readmission_flags",
            "encounter_id",
        ),
        build_schema_relationship(
            f"{project_id}.{dataset}.hc_encounters",
            "provider_id",
            f"{project_id}.{dataset}.hc_provider_dim",
            "provider_id",
        ),
    ])

    # 6. Hard query scan ceiling (>= 50 MiB floor)
    ctx.options = geminidataanalytics.ConversationOptions(
        datasource=geminidataanalytics.DatasourceOptions(
            big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=max_bytes_billed)
        )
    )
    return geminidataanalytics.CreateDataAgentRequest(
        parent=f"projects/{project_id}/locations/{location}",
        data_agent_id=data_agent_id,
        data_agent=agent,
    )
```

Notice two subtle protobuf details in step 5 and step 6. First, `Context.SchemaRelationship` lives inside `Context`, and each endpoint uses a `Context.SchemaRelationship.SchemaPaths` message carrying `table_fqn` and a list `paths=[column_name]` so composite join keys (`["tenant_id", "acct_id"]`) fit without changing the schema. Second, `big_query_max_billed_bytes` wraps an integer in `google.protobuf.wrappers_pb2.Int64Value` rather than a bare `int`, distinguishing "unset" (`None`) from an explicit byte ceiling.

### State Management: Stateless vs. Stateful Conversations

`DataChatServiceClient.chat` (`v1`) supports three mutually exclusive context-binding modes:

1. **Stateless Inline Context (`inline_context`):** The client passes a full `Context` object and full prior message history on every `ChatRequest`. Use this mode for ephemeral notebooks, CI evaluation sweeps (`T0`–`T2` ablations), or applications that already store thread history in their own encrypted database.
2. **Stateless Persistent Agent (`data_agent_context`):** The client references an existing `projects/{project}/locations/{location}/dataAgents/{id}` resource (`CONTEXT_VERSION_PUBLISHED` or `CONTEXT_VERSION_STAGING`) while managing conversation turns client-side. This mode combines centralized KPI governance with zero server-side chat retention.
3. **Stateful Managed Conversation (`conversation_reference`):** The client creates a `Conversation` resource pinned to a `DataAgent` and sends only the latest `UserMessage` on subsequent turns. Server-side state lowers per-turn client complexity and simplifies follow-up questions (*"Now break out APAC by brand"*), but requires explicit retention policies and cleanup (`delete_conversation` runs first in `kc_ai_lab/teardown.py` before `delete_data_agent`).

### Looker Core and Looker Studio Datasource Binding

When an organization already curates metrics in LookML, binding `DatasourceReferences(looker=...)` reuses governed Looker Explores instead of duplicating formulas in raw BigQuery `ExampleQuery` SQL. Knowledge Catalog synchronizes Looker Core metadata (covered in Module 05) on an approximately 4-hour cadence, giving discovery agents unified visibility across both BigQuery tables and Looker Explores. Looker Studio reports bind via `DatasourceReferences(studio=...)`. All three analytical sources (`bq`, `looker`, `studio`) execute through the same `DataChatService.Chat` (`v1`) streaming contract.

## Streaming `Chat` Responses and Vega-Lite Rendering

Because analytical planning involves multiple sequential server stages — schema resolution, SQL synthesis, BigQuery execution, chart specification generation, and prose synthesis — `DataChatServiceClient.chat` returns a server-streaming iterator of `geminidataanalytics.Message` frames rather than blocking until the final paragraph finishes.

```mermaid
sequenceDiagram
    participant App as "Client App"
    participant Chat as "DataChatService.Chat (v1)"
    participant KC as "DataAgent Context (P1-P3)"
    participant BQ as "BigQuery (US)"

    App->>Chat: "ChatRequest (UserMessage + data_agent_context)"
    Chat->>KC: "Load published_context (tables, P1 SQL, GlossaryTerm)"
    Chat-->>App: "Message: system_message.schema (resolved tables/columns)"
    Chat->>Chat: "Bind @region='EMEA' in P1 ExampleQuery"
    Chat-->>App: "Message: system_message.data.generated_sql"
    Chat->>BQ: "Execute read-only query (max_bytes_billed >= 50 MiB, ca-bq-job=true)"
    BQ-->>Chat: "Result rows + bytes_billed"
    Chat-->>App: "Message: system_message.data.result"
    Chat-->>App: "Message: system_message.chart.result.vega_config"
    Chat-->>App: "Message: system_message.text.parts (summary)"
```

### Parsing Streamed `v1` `Message` Frames

Always inspect `msg.system_message` defensively because a single stream interleaves progress frames, SQL frames, tabular rows, chart specs, and recoverable or terminal error frames. The parser below matches Lesson `06.3`:

```python
from collections.abc import Iterable
from typing import Any
import proto
from google.cloud import geminidataanalytics

def parse_chat_stream(messages: Iterable[geminidataanalytics.Message]) -> dict[str, Any]:
    """Extract prose, generated SQL, Vega-Lite JSON dicts, and errors from a v1 Chat stream."""
    texts: list[str] = []
    sql_queries: list[str] = []
    vega_specs: list[dict[str, Any]] = []
    errors: list[str] = []

    for msg in messages:
        sys_msg = msg.system_message
        if not sys_msg:
            continue
        if sys_msg.text and sys_msg.text.parts:
            texts.extend(str(part) for part in sys_msg.text.parts)
        if sys_msg.data and sys_msg.data.generated_sql:
            sql_queries.append(str(sys_msg.data.generated_sql))
        if sys_msg.chart and sys_msg.chart.result and sys_msg.chart.result.vega_config:
            chart_dict = proto.Message.to_dict(
                sys_msg.chart.result,
                preserving_proto_field_name=True,
            )
            if isinstance(chart_dict.get("vega_config"), dict):
                vega_specs.append(chart_dict["vega_config"])
        if sys_msg.error and sys_msg.error.text:
            errors.append(str(sys_msg.error.text))

    return {
        "texts": texts,
        "generated_sql": sql_queries,
        "vega_specs": vega_specs,
        "errors": errors,
    }
```

### Constructing `v1beta` `QueryDataRequest` for Operational Databases

For operational lookup questions (*"List the 10 most recent pending orders in AlloyDB"*), switch explicitly to `geminidataanalytics_v1beta` via `get_data_chat_client(cfg, use_v1beta_for_query_data=True)` after calling `validate_query_data_engine()`:

```python
from google.cloud import geminidataanalytics_v1beta
from kc_ai_lab.ca_client import get_data_chat_client, validate_query_data_engine
from kc_ai_lab.config import load_config

def build_alloydb_query_data_request(
    project_id: str,
    location: str,
    prompt: str,
) -> geminidataanalytics_v1beta.QueryDataRequest:
    validate_query_data_engine("alloydb_postgresql")
    ds_refs = geminidataanalytics_v1beta.DatasourceReferences(
        alloydb=geminidataanalytics_v1beta.AlloyDbReference(
            database_reference=geminidataanalytics_v1beta.AlloyDbDatabaseReference(
                project_id=project_id,
                region="us-central1",
                cluster_id="kc-ai-ops-cluster",
                instance_id="kc-ai-ops-primary",
                database_id="orders_oltp",
                table_ids=["public.order_status_live"],
            )
        )
    )
    return geminidataanalytics_v1beta.QueryDataRequest(
        parent=f"projects/{project_id}/locations/{location}",
        prompt=prompt,
        context=geminidataanalytics_v1beta.QueryDataContext(datasource_references=ds_refs),
    )

# Note: Calling client.query_data(request=req) returns a unary QueryDataResponse.
```

### Hardening Vega-Lite Visualization Rendering

`sys_msg.chart.result.vega_config` delivers a declarative **Vega-Lite** JSON grammar object (converting cleanly from protobuf `Struct` via `proto.Message.to_dict(..., preserving_proto_field_name=True)`). Treat every model-generated Vega-Lite specification as untrusted UI input before passing it to `vega-embed` in a browser or `altair` in a notebook:

1. **Block external data URLs:** Require inline `data.values` and reject `data.url` references so a prompt-injected spec cannot trigger browser SSRF or exfiltrate tokens via image/CSV fetches.
2. **Restrict expression evaluation & CSP:** Disable arbitrary href navigation on marks or enforce an explicit scheme allowlist, and pair the host page with a strict `Content-Security-Policy` (`script-src 'self'`, `connect-src 'self'`).
3. **Cap inline row counts:** Truncate or summarize `data.values` above a UI ceiling (for example, `5,000` rows) so a high-cardinality scatter plot does not freeze the browser main thread.
4. **Render accessible fallbacks:** Always render the underlying numeric table alongside the chart canvas and include descriptive axis titles and units (such as `Net Realized Margin (USD)`).

```python
from collections.abc import Mapping
from typing import Any

def sanitize_vega_lite_spec(spec: Mapping[str, Any], *, max_rows: int = 2000) -> dict[str, Any]:
    """Strip external data URLs and bound inline rows before frontend Vega-Lite rendering."""
    clean = dict(spec)
    data_block = clean.get("data")
    if isinstance(data_block, Mapping):
        if "url" in data_block:
            raise ValueError("External data.url in Vega-Lite spec is blocked; require inline values.")
        values = data_block.get("values")
        if isinstance(values, list) and len(values) > max_rows:
            clean["data"] = {**data_block, "values": values[:max_rows]}
    if "$schema" not in clean:
        clean["$schema"] = "https://vega.github.io/schema/vega-lite/v5.json"
    return clean
```

## Quotas, Sizing, and Cost Controls

Conversational Analytics costs split into two meters: API/model reasoning charges and downstream BigQuery data-processing charges. Unbounded Data Agents inflate both meters simultaneously because every additional table adds schema tokens to the prompt *and* widens the set of columns a generated `SELECT` can scan.

The sizing table below anchors production agent design to verified API limits and [`kc_ai_lab/config.py`](../kc_ai_lab/config.py) constants.

| Parameter | Recommended / Default | Hard Limit / Floor | Helper / Enforcement | Failure Mode When Ignored |
| :--- | :---: | :---: | :--- | :--- |
| Sources per Data Agent | **`<= 20` tables** | **`100` datasets / `100` projects** | `validate_agent_source_count()` | High prompt latency, schema confusion, wrong-table selection |
| `big_query_max_billed_bytes` | `104_857_600` (`100 MiB`) | **`>= 52_428_800` (`50 MiB`)** | `MIN_BYTES_BILLED` in `KcAiConfig` | `< 50 MiB` rejects valid 4-table joins; unset permits multi-TiB scans |
| BigQuery minimum billed bytes | `10 MiB` per referenced table | `10 MiB` (`10_485_760 B`) | BigQuery on-demand meter | Tiny `500`-row tables still bill `10 MiB` each per non-cached query |
| FinOps job labels | `ca-bq-job: "true"`, `data-agent-id` | Regex `^[a-z0-9][a-z0-9_-]{0,62}$` | `build_ca_job_labels()` | Unattributed spend mixed into general project analytics bills |
| `data_agent_id` syntax | Lowercase hyphenated AIP-122 | `^[a-z][a-z0-9-]{0,62}$` | `AIP122_ID_RE` | `INVALID_ARGUMENT` on `create_data_agent` |

### Why `maximum_bytes_billed >= 50 MiB`?

On-demand BigQuery pricing (\$6.25 per TiB in the illustrative `2026-12-05` snapshot inside [`kc_ai_lab/pricing.json`](../kc_ai_lab/pricing.json)) charges a minimum of `10 MiB` (`10,485,760` bytes) for every referenced table (unless served from query cache). A single analytical question joining three healthcare tables (`hc_encounters`, `hc_readmission_flags`, `hc_provider_dim`) bills at least `30 MiB` even when every table contains `<= 300` rows. Setting `maximum_bytes_billed` to `10 MiB` causes valid multi-table joins to fail mid-conversation. A `50 MiB` (`52,428,800` bytes) floor comfortably clears 4-to-5-table star-schema joins while capping worst-case on-demand scan cost per query below three-tenths of a mill:

$$\text{Cost}_{\text{BQ}} = \frac{\max\left(B_{\text{actual}}, N_{\text{tables}} \times 10\text{ MiB}\right)}{1024^4} \times P_{\text{TiB}}$$

At `P_TiB` = \$6.25, a `50 MiB` scan cap limits any single uncached query to:

```python
bytes_cap = 50 * 1024 * 1024  # 52_428_800 B (50 MiB)
cost_per_tib = 6.25           # illustrative snapshot USD / TiB
max_query_usd = (bytes_cap / (1024**4)) * cost_per_tib
print(f"Max USD at 50 MiB cap: ${max_query_usd:.6f}")  # $0.000298
```

For `10,000` uncached monthly queries averaging `40 MiB` billed each, on-demand BigQuery compute totals `400,000 MiB` (`0.3815 TiB`), or roughly \$2.38 per month. By contrast, a single unpartitioned `5 TiB` event table accidentally scanned `200` times by a broad Data Agent costs 1,000 TiB × \$6.25 = \$6,250. Setting `big_query_max_billed_bytes` on `DatasourceOptions` — paired with partition filters enforced in BigQuery (`require_partition_filter = true`) — turns runaway cost into an immediate, zero-byte dry-run failure.

### FinOps Attribution via `ca-bq-job` and `data-agent-id`

BigQuery jobs initiated by Conversational Analytics carry the standard `ca-bq-job: true` and `data-agent-id` labels (also stamped via `build_ca_job_labels()` in `kc_ai_lab/ca_client.py`). Never let conversational agents query `INFORMATION_SCHEMA` directly to inspect their own spend; instead, record zero-content execution telemetry in `kc_ai_workshop.agent_events` and aggregate FinOps metrics there (while platform administrators query exported Cloud Billing tables in a dedicated FinOps project):

```sql
SELECT
  COALESCE(
    JSON_VALUE(metadata_json, '$.labels["data-agent-id"]'),
    agent_name
  ) AS data_agent_id,
  COALESCE(JSON_VALUE(metadata_json, '$.labels["ca-bq-job"]'), 'false') AS ca_bq_job,
  COUNT(*) AS total_events,
  COUNTIF(status = 'OK') AS succeeded_events,
  COUNTIF(status != 'OK') AS error_events,
  SUM(COALESCE(bytes_billed, 0)) AS total_bytes_billed,
  ROUND(SAFE_DIVIDE(SUM(COALESCE(bytes_billed, 0)), POW(1024, 4)) * 6.25, 6)
    AS est_on_demand_cost_usd,
  APPROX_QUANTILES(latency_ms, 100)[OFFSET(95)] AS p95_latency_ms,
  ROUND(AVG(grounding_score), 3) AS avg_grounding_score
FROM `kc_ai_workshop.agent_events`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND JSON_VALUE(metadata_json, '$.labels["ca-bq-job"]') = 'true'
GROUP BY data_agent_id, ca_bq_job
ORDER BY total_bytes_billed DESC, total_events DESC;
```

### Security, Compliance, and Network Boundaries

Production Conversational Analytics deployments intersect four security controls documented under `/gemini/data-agents/conversational-analytics-api/`:

- **IAM and Data Access:** Grant callers Data Agent usage roles separately from editing roles (`projects.locations.dataAgents/setIamPolicy`), and enforce BigQuery row-level security (RLS) and dynamic column masking on the underlying tables so SQL generated by `Chat` automatically inherits per-user restrictions.
- **Conversation Logging & Retention:** Enable structured conversation logging deliberately; keep prompt retention aligned with privacy policy, and delete managed `Conversation` resources when retention windows expire.
- **VPC Service Controls & CMEK:** Place `geminidataanalytics.googleapis.com` and `bigquery.googleapis.com` inside the same VPC-SC perimeter when protecting regulated datasets, and check regional data-residency endpoints (`locations`) before enabling multi-region BigQuery reads.
- **Domain-Scoped Multi-Agent Topology:** When an enterprise exceeds `20` certified tables (for example, `60` tables across Retail, FinTech, Insurance, and Healthcare Ops), split into **4 domain-specific Data Agents** (`10`–`15` tables each) rather than cramming all `60` tables into one monolithic Data Agent. Domain splitting improves retrieval precision, isolates IAM audiences, and enables separate `data-agent-id` FinOps chargeback.

## Worked Break-It and Incident Postmortems

### Incident 1: Calling `QueryData` (`v1beta`) Against BigQuery

- **Symptom:** A backend team built a synchronous REST endpoint wrapping `geminidataanalytics_v1beta.DataChatServiceClient.query_data()` to avoid handling a streaming response on a Retail margin widget. Every call targeting `kc_ai_workshop.retail_fct_orders_certified` failed on startup.
- **Root Cause:** `DataChatService.QueryData` supports only the 6 operational database engines (AlloyDB for PostgreSQL, Cloud SQL for PostgreSQL, Cloud SQL for MySQL, Spanner GoogleSQL, Bigtable, and Firestore MongoDB-compatible). BigQuery, Looker, and Looker Studio are rejected by contract.
- **Detection:** Running `validate_query_data_engine("bigquery")` in unit tests or inspecting `DatasourceReferences` fields on `QueryDataContext`.
- **Fix & Permanent Guardrail:** Migrated the Retail widget to `geminidataanalytics.DataChatServiceClient.chat()` (`v1`), collecting frames server-side with `parse_chat_stream()` when the caller needs a buffered JSON response. Added `validate_query_data_engine()` and `validate_chat_datasources()` to CI so engine-to-RPC mismatches fail before deployment.

### Incident 2: Silent Revenue Inflation from Stale `P1` vs. Updated `P3`

- **Symptom:** Finance updated a Data Agent's `system_instruction` (`P3`) to require excluding `Returned` orders alongside `Cancelled` orders from `Net Realized Margin`. Two weeks later, regional directors noticed EMEA margin remained inflated by roughly `10%` (`MOD(id, 10) = 1` in `thelook_orders_copy` marks `10%` of orders as `Returned`).
- **Root Cause:** An older `P1` `ExampleQuery` still contained `WHERE region = @region AND status != 'Cancelled'`. Under 3-Tier Context Priority (`P1 -> P2 -> P3`), the planner copied the `P1` template's predicate and ignored the newer `P3` sentence.
- **Detection:** Diffing `system_message.data.generated_sql` against `required_sql_tokens: ["Cancelled", "Returned", "gross_margin_usd"]` from `ret-01` in [`data/eval_golden_20.jsonl`](../data/eval_golden_20.jsonl).
- **Fix & Permanent Guardrail:** Updated `P1_NET_MARGIN_SQL` to `status NOT IN ('Cancelled', 'Returned')`, synchronized `GlossaryTerm` descriptions (`P2`) from `data/glossary_seed.json`, and blocked `staging_context -> published_context` promotion unless the regression suite executes cleanly.

### Incident 3: `AttributeError` and Spurious `10 MiB` Cap Failures After SDK Upgrade

- **Symptom:** After upgrading to `google-cloud-geminidataanalytics==0.13.7`, a deployment script raised `AttributeError: module 'google.cloud.geminidataanalytics' has no attribute 'SchemaRelationship'`. Once patched, live Healthcare Ops readmission queries failed with *"Query exceeded limit for bytes billed: 10485760."*
- **Root Cause:** Two distinct bugs collided: (1) `SchemaRelationship` is nested on `Context` (`geminidataanalytics.Context.SchemaRelationship`), not exported at package root, and `VerifiedQuery` was an imagined class name instead of `ExampleQuery`; (2) `big_query_max_billed_bytes` was set to `10 MiB`, whereas joining `hc_encounters`, `hc_readmission_flags`, and `hc_provider_dim` bills a `3 × 10 MiB = 30 MiB` minimum in BigQuery.
- **Fix & Permanent Guardrail:** Switched to `build_schema_relationship()` and `build_example_query()` in `kc_ai_lab/ca_client.py`, enforced `MIN_BYTES_BILLED = 52_428_800` (`50 MiB`) in `KcAiConfig.__post_init__()`, and added an offline protobuf construction test verifying every `CreateDataAgentRequest` builds without mocks.

## Design Trade-Offs and Architecture Selection

Choosing how to ground an analytical workload requires balancing semantic rigor, development speed, and backend engine coverage. The matrix below compares four common patterns.

| Pattern | Backend Support | Governance Reuse | Latency Profile | Best Fit | Key Limitation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Managed BigQuery Data Agent (`Chat` `v1`)** | BigQuery, Looker, Looker Studio | High (`published_context` + KC glossary) | Streaming (first frame ~1–3s) | Self-service BI & domain analytics (`<= 20` tables/agent) | Cannot directly query operational OLTP databases |
| **Looker Core Explore Data Agent (`Chat` `v1`)** | Looker Core (over BQ / multi-DB) | Highest (existing LookML metrics) | Streaming via Looker API | Organizations with mature LookML semantic layers | Requires Looker license and ~4h KC catalog sync |
| **`QueryData` (`v1beta`)** | 6 operational DB engines only | Medium (DB-authored context) | Single unary RPC | Live transactional lookups (holds, tickets, order state) | Explicitly excludes BigQuery and Looker; Preview API |
| **Custom ADK + `BigQueryToolset`** | BigQuery + arbitrary Python/MCP tools | High when paired with `lookup_context` | Variable (multi-step tool loop) | Complex workflows mixing SQL, DLP/Model Armor, and actions | Higher engineering surface to test and maintain |

A **hybrid hub-and-spoke pattern** frequently outperforms any single choice: keep `<= 20` certified tables inside each domain-specific BigQuery Data Agent (`Chat` `v1`), bind LookML-owned finance KPIs through a Looker Data Agent, isolate OLTP lookups behind a `QueryData` (`v1beta`) tool, and expose all three to users through Gemini Enterprise ([Lecture 07](07_gemini_enterprise_federation_and_a2a.md)) or a compiled ADK `2.15.0` `Workflow` ([Lecture 08](08_adk_agents_hosted_mcp_and_safety.md)).

### Stateless Inline Context vs. Persistent Data Agents

Prefer **persistent Data Agents** (`data_agent_context` or `conversation_reference`) for every user-facing application because IAM access control, `data-agent-id` FinOps labeling, and `staging_context` / `published_context` versioning live centrally on Google Cloud. Reserve **`inline_context`** for two narrow cases: ephemeral CI evaluation experiments (comparing `T0`, `T1`, and `T2` prompt contexts without creating temporary cloud resources) and dynamically composed single-turn queries built from fresh `lookup_context` YAML responses.

## Self-Check Review Questions

1. A Data Agent's `P3` `system_instruction` says *"Include `Processing` orders only,"* while a `P1` `ExampleQuery` filters `status NOT IN ('Cancelled', 'Returned')`. Which predicate governs when an analyst asks the matching KPI question, and why?
2. Which two analytical platforms are explicitly rejected by `DataChatService.QueryData` (`v1beta`), and what are the exact 6 operational database engines it supports?
3. Why does `geminidataanalytics.SchemaRelationship` raise `AttributeError` in `google-cloud-geminidataanalytics==0.13.7`, and what is the correct class path and parameter type for verified SQL templates?
4. An engineering team wants to attach `85` BigQuery tables from four business units into one Data Agent. Does `validate_agent_source_count(85)` pass or fail, and what architecture should you recommend instead?
5. Why does `kc_ai_lab` enforce `maximum_bytes_billed >= 52_428_800` (`50 MiB`) even though every table in `kc_ai_workshop` has at most `500` rows?
6. Name the two security hardening steps you must perform before handing `sys_msg.chart.result.vega_config` to a frontend charting library.
7. Which two labels enable BigQuery FinOps chargeback for Conversational Analytics, and why should a conversational agent query `kc_ai_workshop.agent_events` rather than `INFORMATION_SCHEMA`?

<details>
<summary>Answer Key</summary>

1. The **`P1` `ExampleQuery`** predicate (`status NOT IN ('Cancelled', 'Returned')`) governs because 3-Tier Context Priority orders `P1` (`ExampleQuery`) above `P2` (`GlossaryTerm` / aspects) above `P3` (`system_instruction`). Always update or delete stale `P1` templates instead of overriding them in prose.
2. **BigQuery** and **Looker** (plus Looker Studio) are explicitly excluded from `QueryData` and must use `DataChatService.Chat` (`v1`). The 6 supported operational engines are **AlloyDB for PostgreSQL**, **Cloud SQL for PostgreSQL**, **Cloud SQL for MySQL**, **Spanner (GoogleSQL)**, **Bigtable**, and **Firestore (MongoDB-compatible)**.
3. `SchemaRelationship` is nested inside `Context`: use `geminidataanalytics.Context.SchemaRelationship` with `SchemaPaths(table_fqn=..., paths=[...])`. Verified parameterized SQL uses `ExampleQuery(natural_language_question=..., sql_query=..., parameters=[QueryParameter(...)])` — `VerifiedQuery` and `ParameterizedQuery` do not exist.
4. `validate_agent_source_count(85)` returns a **warning list** (does not raise `ValueError`) because `85` sits between the **`<= 20` recommended** budget and the **`100` datasets / `100` projects hard cap**. Split into four domain-scoped Data Agents (`<= 20` tables each) to cut prompt tokens, reduce schema ambiguity, and isolate IAM and FinOps chargeback.
5. BigQuery on-demand billing enforces a **`10 MiB` minimum per referenced table**. Joining 3–4 small tables bills `30–40 MiB`, so caps below `50 MiB` falsely abort valid queries while `50 MiB` still limits worst-case cost to about \$0.000298 per query at \$6.25/TiB.
6. Reject external `data.url` references (require inline `data.values` to block SSRF/exfiltration) and cap inline row counts (plus enforce strict CSP and disallow unsafe mark hrefs) so model-generated specs cannot exploit or freeze the browser.
7. `ca-bq-job: "true"` and `data-agent-id: "<id>"`. Blocking `INFORMATION_SCHEMA` prevents conversational agents from enumerating unauthorized schemas or bypassing Layer 1 catalog governance; curated zero-content `agent_events` exposes operational telemetry safely.

</details>

## Official Documentation

All Conversational Analytics API guides use the canonical `/gemini/data-agents/conversational-analytics-api/` path prefix:

| Topic | Official Documentation |
| :--- | :--- |
| API Overview | [Conversational Analytics API Overview](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview) |
| Key Concepts | [Key Concepts](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/key-concepts) |
| Build a Data Agent (Python SDK) | [Build a Data Agent with the Python SDK](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk) |
| Build a Data Agent (HTTP / REST) | [Build a Data Agent with HTTP](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-http) |
| Connect to BigQuery | [Connect to BigQuery](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-bigquery) |
| Connect to Looker | [Connect to Looker](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/connect-looker) |
| BigQuery Authored Context | [Author Context for BigQuery Data Agents](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq) |
| Operational Database Context | [Author Context for Database Data Agents](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-databases) |
| Looker Authored Context | [Author Context for Looker Data Agents](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-looker) |
| System Instructions | [Write Data Agent System Instructions](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-system-instructions) |
| State Management | [Manage Conversation State](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management) |
| Vega-Lite Visualization Rendering | [Render Visualizations](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-visualization) |
| Cost Management & Job Labels | [Manage Costs](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/manage-costs) |
| Quotas & Known Limitations | [Quotas](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/quotas) · [Known Limitations](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations) |
| Security, IAM, CMEK & VPC-SC | [Access Control](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/access-control) · [CMEK](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/cmek) · [VPC Service Controls](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/vpc-sc) |
| REST `v1` Reference | [`Message`](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/reference/rest/v1/Message) · [`projects.locations.dataAgents`](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/reference/rest/v1/projects.locations.dataAgents) · [`setIamPolicy`](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/reference/rest/v1/projects.locations.dataAgents/setIamPolicy) |
| Troubleshooting & Migration | [Troubleshoot CA Errors](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/troubleshoot-ca-errors) · [Migration Guide](https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/migration-guide) |
| Knowledge Catalog Context | [About Context](https://docs.cloud.google.com/knowledge-catalog/docs/about-context) · [Retrieve Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |

## Related Primers and Next Steps

- [Context Engineering Primer](../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) — progressive disclosure, context budgets, and token efficiency.
- [Structured Outputs and Function Calling](../../../learning/12-prompt-and-context-engineering/02_structured_outputs_and_function_calling.ipynb) — typed parameter schemas analogous to `QueryParameter`.
- [Math for AI Concept Index](../../../learning/00-math-for-ai/concept_index.md) — cross-cutting numerical and statistical foundations.
- [Next Lecture: Gemini Enterprise Federation, A2A, and Grounding](07_gemini_enterprise_federation_and_a2a.md) — distribute these Data Agents across an organization with per-user auth, Agent Gateway, and claim-level `CheckGrounding`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
