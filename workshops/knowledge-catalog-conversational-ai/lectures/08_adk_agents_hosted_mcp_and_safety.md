# ADK Agents, Hosted MCP, and Safety Gates

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

**Module:** `08_adk_agents_hosted_mcp_and_safety_gates` · **SDK Baseline:** `google-adk==2.15.0`, `toolbox-adk==1.4.0`, MCP `2026-07-28` · **Companion Docs:** [Module 08 README](../08_adk_agents_hosted_mcp_and_safety_gates/README.md) · [ADR-08](../architectures/08_adr_adk_mcp_and_safety_split.md) · [Cheatsheet 07](../cheatsheets/07_adk_mcp_safety_and_finops.md) · [Lectures Index](README.md)

## Learning Objectives

After completing this chapter, you will be able to:

1. Connect Google ADK `2.15.0` agents to Google Cloud's **3 Hosted Remote MCP endpoints (15 unique tools)** over stateless `StreamableHTTP` (`2026-07-28`) and decide when to add the local **MCP Toolbox** (`toolbox-adk==1.4.0`) for prebuilt **`search_aspect_types`** and custom lineage YAML configs.
2. Organize multi-agent packages under **identifier-safe `adk_agents/*` directories** (`5` packages) so ADK's `NestedAgentLoader` discovers and runs every agent cleanly under `adk web`.
3. Write idiomatic **Google ADK `2.15.0`** code using canonical `google.adk.integrations.*` imports, strictly read-only `DataAgentToolset` (`enable_data_agent_modification=False`) and `BigQueryToolset` (`WriteMode.BLOCKED`), and compiled **`Workflow`** DAGs wiring `LlmAgent` instances directly (zero deprecated `SequentialAgent`, `ParallelAgent`, or `LoopAgent`; no `AgentNode`).
4. Implement and justify the **3-layer defense-in-depth safety pipeline** (**Layer 1 Metadata Gate `0 B` -> Layer 2 Cloud DLP v2 [Terraform] -> Layer 3 Regional Model Armor REP [Python SDK, never altering global floor settings]**).
5. Emit **zero-content OpenTelemetry spans** and BigQuery analytics events (`kc_ai_workshop.agent_events`) via `BigQueryAgentAnalyticsPlugin` without leaking raw prompts or PII into trace backends.

## First-Principles Mental Model

Managed Data Agents ([Lecture 06](06_conversational_analytics_and_data_agents.md)) handle well-scoped BI analytics over `<= 20` tables, and Gemini Enterprise ([Lecture 07](07_gemini_enterprise_federation_and_a2a.md)) handles organization-wide discovery and federation. Custom **Google ADK `2.15.0` agents** fill the engineering layer whenever an analytical task requires multi-step orchestration: discovering unknown assets via Knowledge Catalog, opening human-in-the-loop (HITL) metadata enrichment `changeRequests`, combining BigQuery analytics with Data Lineage impact analysis, and enforcing deterministic pre-execution and post-execution safety gates.

Two core architectural invariants govern every line of agent code in this workshop:

1. **Deterministic Graph Control Over Open-Ended Loops:** Unconstrained agent loops allow a confused or prompt-injected model to skip discovery, query a staging dump (`tmp_retail_revenue_dump_v2`), or call a mutating tool. Compiling explicit stage transitions inside an ADK `2.15.0` **`Workflow`** (`START -> discover_stage -> analyze_stage -> synthesize_stage`) paired with callback gates locks execution order regardless of model phrasing.
2. **Strict Safety Ordering (`Metadata -> DLP v2 -> Model Armor REP`):** Putting a security classifier *after* BigQuery burns query spend on blocked tables, and calling Model Armor *before* Cloud DLP v2 writes raw customer emails and synthetic tax IDs (`kc_banking_customers_pii`) straight into regional security inspection logs. Ordering the three layers monotonically eliminates both leaks.

```mermaid
flowchart TB
    USR["User Prompt"] --> L2IN["Layer 2 Input: Cloud DLP v2 (Terraform: kc-ai-workshop-dlp-deid)"]
    L2IN -->|"Redacted [INFO_TYPE] text"| L3IN["Layer 3 Input: Regional Model Armor REP (Python SDK: kc-ai-workshop-ma-guard)"]
    L3IN -->|"NO_MATCH_FOUND"| WF["ADK 2.15 Compiled Workflow (adk_agents/capstone_workflow)"]

    subgraph Stages["Compiled Workflow DAG (Direct LlmAgent Edges)"]
        S1["discover_stage (LlmAgent): OKF v0.2 + MCP Allowlist"]
        S2["analyze_stage (LlmAgent): DataAgentToolset + BigQueryToolset"]
        S3["synthesize_stage (LlmAgent): Citation-Backed Summary"]
        S1 --> S2 --> S3
    end

    WF --> S1
    S1 -->|"StreamableHTTP 2026-07-28"| RMCP["3 Hosted Remote MCP Endpoints (15 Unique Tools)"]
    S1 -->|"stdio / local HTTP"| TBX["MCP Toolbox (toolbox-adk 1.4.0: search_aspect_types)"]

    S2 --> L1["Layer 1 before_tool_callback: sql_guard + check_metadata_gate"]
    L1 -->|"PII / BRONZE / Stale DQ / INFO_SCHEMA"| BLK["Fail-Closed Block (0 B Billed)"]
    L1 -->|"Certified GOLD + DQ Pass"| BQ["BigQuery / DataAgent (WriteMode.BLOCKED, modification=False)"]
    BQ --> L2OUT["after_tool_callback Layer 2: Cloud DLP v2"]
    L2OUT -->|"Redacted tool output"| L3OUT["after_tool_callback Layer 3: Regional Model Armor REP"]
    L3OUT -->|"NO_MATCH_FOUND"| S3

    WF -.->|"Zero-Content OTel + BigQueryAgentAnalyticsPlugin"| LOG["kc_ai_workshop.agent_events"]
```

## Hosted Remote MCP and Local MCP Toolbox

The **Model Context Protocol (MCP)** replaces brittle hand-written OpenAPI wrappers with a single typed tool-discovery and invocation wire format. Google Cloud provides two complementary MCP planes for Knowledge Catalog and Data Lineage: **Google-hosted Remote MCP endpoints** (stateless protocol revision **`2026-07-28`**) and the open-source **MCP Toolbox for Databases** (`google-adk[toolbox]` / `toolbox-adk==1.4.0`).

### Three Hosted Remote MCP Endpoints (`15` Unique Tools)

[`kc_ai_lab/catalog_ops.py`](../kc_ai_lab/catalog_ops.py) pins the exact workshop allowlist (`HOSTED_MCP_ENDPOINTS`) covering **3 official endpoints and 15 unique tools** (`3` catalog tools + `10` data-product/data-asset lifecycle tools + `1` shared `get_operation` LRO poller + `1` lineage tool = `15` unique tools).

Review the endpoint inventory and least-privilege exposure below before binding any MCP server to an analyst agent.

| Hosted Endpoint (`StreamableHTTP`, `2026-07-28`) | Count | Allowlisted Tools (`HOSTED_MCP_ENDPOINTS`) | Access Profile | Expose to Read-Only Analysts? |
| :--- | :---: | :--- | :--- | :---: |
| `https://dataplex.googleapis.com/mcp` | **`3`** | `search_entries`, `lookup_context`, `lookup_entry` | Read-only catalog discovery & YAML context | Yes |
| `https://dataplex.googleapis.com/mcp/data-products` | **`10` + `1`** | `create_data_product`, `get_data_product`, `list_data_products`, `update_data_product`, `delete_data_product`, `create_data_asset`, `get_data_asset`, `list_data_assets`, `update_data_asset`, `delete_data_asset`, shared `get_operation` | Data Product / Asset CRUD + async LRO status polling | Read subset only (`get_*`, `list_*`, `get_operation`); reserve `create_*`/`update_*`/`delete_*` for HITL stewards |
| `https://datalineage.googleapis.com/mcp` | **`1`** | `search_lineage` | Read-only upstream/downstream lineage graph traversal | Yes (especially for PII leak audits on `stg_pii_leak_demo`) |

> [!NOTE]
> The hosted Data Products endpoint returns long-running operation names for asynchronous mutations; **`get_operation`** is the shared polling tool that checks completion state without holding stateful server sessions open under stateless MCP **`2026-07-28`**. Always filter `McpToolset(..., tool_filter=[...])` down to the exact tools an agent role needs rather than exposing `delete_data_product` or `delete_data_asset` to conversational consumers. Reference pages for aspect-level Data Product helpers (`list_data_product_aspect_types` and `update_data_product_aspects`) are also indexed in [Official Documentation](#official-documentation) for steward workflows.

Connecting to a hosted remote MCP server in ADK `2.15.0` uses `McpToolset` paired with `StreamableHTTPConnectionParams`:

```python
import google.auth
import google.auth.transport.requests
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS

def build_readonly_catalog_mcp_toolset(project_id: str) -> McpToolset:
    """Connect to the hosted Knowledge Catalog Remote MCP endpoint (stateless 2026-07-28)."""
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    endpoint = "https://dataplex.googleapis.com/mcp"
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=endpoint,
            headers={
                "Authorization": f"Bearer {creds.token}",
                "x-goog-user-project": project_id,
            },
            timeout=5.0,
            sse_read_timeout=300.0,
            terminate_on_close=True,
        ),
        tool_filter=list(HOSTED_MCP_ENDPOINTS[endpoint]),
    )
```

Notice `"x-goog-user-project": project_id`: just like `ClientOptions(quota_project_id=...)` in Python SDK clients, this header routes user ADC quota billing cleanly to the caller's project and avoids `403 USER_PROJECT_DENIED` errors. For long-running production servers, refresh bearer tokens per request through an `httpx_client_factory` or Agent Gateway token exchange rather than capturing a single 60-minute access token at startup.

### When to Add Local MCP Toolbox (`toolbox-adk==1.4.0`)

Hosted Remote MCP covers core catalog search, context compression, data products, and `search_lineage`, with zero local binary to patch. However, **`search_aspect_types`** is *not* exposed on `https://dataplex.googleapis.com/mcp`. When an enrichment or governance agent must inspect custom `AspectType` schemas dynamically, launch **MCP Toolbox** (`v0.31.0+`) with the prebuilt `dataplex` bundle (`DATAPLEX_PROJECT` set) and attach it via `ToolboxToolset` from `google-adk[toolbox]` (`toolbox-adk==1.4.0`):

```bash
# Run prebuilt Knowledge Catalog tools (exposes search_aspect_types) over stdio or loopback HTTP
export DATAPLEX_PROJECT="${GOOGLE_CLOUD_PROJECT}"
toolbox --prebuilt dataplex --stdio

# For Data Lineage via MCP Toolbox, pass an explicit --config YAML mapping datalineage-search-lineage
toolbox --config lineage_tools.yaml --address 127.0.0.1 --port 5000
```

```python
from google.adk.tools.toolbox_toolset import ToolboxToolset

# Bind strictly to search_aspect_types served by a local loopback Toolbox instance
aspect_toolbox = ToolboxToolset(
    server_url="http://127.0.0.1:5000",
    tool_names=["search_aspect_types"],
)
```

Compare the three tool-integration mechanisms across operational overhead and capability boundaries:

| Mechanism | Infrastructure to Operate | Unique Capability | Auth & Quota Header | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **Hosted Remote MCP (`2026-07-28`)** | Zero (Google-managed) | `15` unique tools across `3` endpoints; stateless horizontal scale | Bearer token + `x-goog-user-project` (or Agent Gateway) | Standard catalog discovery, lineage traversal, Data Product ops |
| **MCP Toolbox (`toolbox-adk==1.4.0`)** | Local binary or sidecar (`v0.31.0+`) | Prebuilt **`search_aspect_types`**, custom parameterized SQL & `--config` lineage YAML | `auth_token_getters` / `DATAPLEX_PROJECT` | Aspect schema inspection, custom DB connection pooling, multi-cloud sources |
| **Direct Python SDK (`dataplex_v1`)** | In-process library | Full `v1` protobuf surface + custom retry (`wait_for_bigquery_entry`) + REST `v1` fallbacks | `ClientOptions(quota_project_id=...)` | Deterministic `before_tool_callback` gates, Preview REST `changeRequests` |

## Identifier-Safe Agent Packaging and ADK `2.15.0` Imports

Hybrid notebook workshops commonly store lessons in numbered dotted directories such as `08.2_discovery_and_metadata_enrichment_adk_agents/`. Passing a directory tree with dots or leading digits to **`adk web`** breaks ADK's **`NestedAgentLoader`**, which imports each agent folder as a standard Python module package (`importlib`). Dotted names are invalid Python identifiers (`SyntaxError` / skipped discovery).

To preserve clean curriculum numbering *and* first-class `adk web` discovery, all **5 runnable agents** live in identifier-safe packages under [`adk_agents/`](../adk_agents/), each exporting `agent` in `__init__.py` and `root_agent` in `agent.py`:

| Package Path | `root_agent` Type | Primary Tools & Callbacks | Role in Curriculum |
| :--- | :---: | :--- | :--- |
| [`adk_agents/discovery_agent`](../adk_agents/discovery_agent/agent.py) | `LlmAgent` | `search_catalog_entries` (`semantic_search=True`), `fetch_compressed_context` (YAML, `<= 10` entries) | Multi-query semantic asset discovery & reranking |
| [`adk_agents/enrichment_agent`](../adk_agents/enrichment_agent/agent.py) | `LlmAgent` | `download_entry_overview`, `compute_metadata_diff`, `submit_overview_change_request` (`approved=False` default) | 4-step HITL metadata enrichment submitting `changeRequests` (`90`-day TTL) |
| [`adk_agents/conversational_analyst`](../adk_agents/conversational_analyst/agent.py) | `LlmAgent` | `DataAgentToolset(enable_data_agent_modification=False)`, `BigQueryToolset(WriteMode.BLOCKED)`, `list_hosted_mcp_endpoints` | Read-only analytical querying over certified Data Agents & BigQuery |
| [`adk_agents/guarded_analyst`](../adk_agents/guarded_analyst/agent.py) | `LlmAgent` | `BigQueryToolset(WriteMode.BLOCKED)` + `metadata_first_before_tool` + `screen_output_after_tool` | Standalone 3-layer defense-in-depth BigQuery analyst |
| [`adk_agents/capstone_workflow`](../adk_agents/capstone_workflow/agent.py) | `Workflow` | 3 direct `LlmAgent` nodes: `discover_stage -> analyze_stage -> synthesize_stage` | End-to-end governed conversational platform DAG |

Launch all five agents interactively on loopback (automatically forwarded by VS Code Remote SSH):

```bash
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
```

### Canonical ADK `2.15.0` Imports vs. Banned Legacy Paths

Google ADK `2.15.0` consolidated integration packages and replaced legacy multi-agent wrappers with the compiled `Workflow` engine. Memorize this mapping to prevent deprecation drift and `ImportError` failures:

| Component | Canonical ADK `2.15.0` Import | Banned / Non-Existent Legacy Path |
| :--- | :--- | :--- |
| BigQuery toolset & skills | `from google.adk.integrations.bigquery import BigQueryToolset, get_bigquery_skill, search_tool, data_insights_tool` | `google.adk.tools.bigquery` *(deprecated)* |
| BigQuery config & write mode | `from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode` | `google.adk.tools.bigquery.config` *(deprecated)* |
| Conversational Analytics Data Agent | `from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset` | `google.adk.integrations.data_agent` *(does NOT exist)* |
| Model Armor plugin | `from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin` | Custom unverified wrapper classes |
| BigQuery telemetry plugin | `from google.adk.plugins.bigquery_agent_analytics_plugin import BigQueryAgentAnalyticsPlugin` | Manual unbatched row inserts in callbacks |
| CheckGrounding verifier | `from google.adk.integrations.discovery_engine import CheckGroundingClient, FactChunk, GroundingLimits` | Raw untyped REST dicts |
| Compiled DAG orchestration | `from google.adk.workflow import START, FunctionNode, Workflow` *(wire `LlmAgent` directly)* | `AgentNode` *(does NOT exist)*; `SequentialAgent`, `ParallelAgent`, `LoopAgent` *(deprecated)* |

### Four-Step HITL Metadata Enrichment Pattern

Never grant an autonomous LLM permission to overwrite Knowledge Catalog descriptions directly in production; a single hallucinated denominator (`paid_loss_usd / earned_premium_usd` omitting `ibnr_reserve_usd` and `subrogation_usd`) corrupts every downstream Data Agent simultaneously. [`adk_agents/enrichment_agent/agent.py`](../adk_agents/enrichment_agent/agent.py) enforces a strict four-step human-in-the-loop state machine:

```mermaid
stateDiagram-v2
    [*] --> Downloaded: "1. download_entry_overview (wait_for_bigquery_entry)"
    Downloaded --> Drafted: "2. LLM drafts grain, filters, trap warnings (gemini-3.8-flash)"
    Drafted --> Diffed: "3. compute_metadata_diff (difflib.unified_diff)"
    Diffed --> PendingHITL: "4a. submit_overview_change_request (approved=False)"
    PendingHITL --> Drafted: "Steward requests revision"
    PendingHITL --> Submitted: "4b. Explicit steward approval (approved=True -> REST v1 changeRequest)"
    Submitted --> Applied: "Governance Workflow approved (within 90-day TTL)"
    Submitted --> Expired: "Unreviewed after 90 days"
    Applied --> [*]
    Expired --> [*]
```

Because `ApprovalWorkflowServiceClient` is absent from `google-cloud-dataplex==2.22.0`, step 4 uses `build_change_request_rest_request()` and `invoke_dataplex_rest_v1()` from `kc_ai_lab/catalog_ops.py` while keeping `approved: bool = False` by default so the tool returns `PENDING_HITL_APPROVAL` with a full request preview until a steward explicitly approves submission.

### Compiled `Workflow` DAG Walkthrough

In ADK `2.15.0`, `Workflow` compiles directed edges over `LlmAgent` and `FunctionNode` instances directly — **`AgentNode` does not exist**. Here is the exact pattern from [`adk_agents/capstone_workflow/agent.py`](../adk_agents/capstone_workflow/agent.py):

```python
from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset
from google.adk.workflow import START, Workflow
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL  # "gemini-3.8-flash"

# Read-only toolsets: block SQL mutations AND block Data Agent context modifications
readonly_data_agents = DataAgentToolset(
    data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False)
)
readonly_bigquery = BigQueryToolset(
    bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED)
)

discover_stage = LlmAgent(
    name="discover_and_ground",
    model=DEFAULT_GEMINI_MODEL,
    description="Resolves certified assets, glossary terms, and OKF v0.2 context before querying.",
    instruction="Load OKF v0.2 context within budget and list allowlisted MCP tools before SQL.",
    tools=[inspect_okf_context, list_mcp_allowlist],
)

analyze_stage = LlmAgent(
    name="governed_sql_analyst",
    model=DEFAULT_GEMINI_MODEL,
    description="Runs read-only Data Agent and BigQuery queries under 3-layer safety callbacks.",
    instruction="Query only certified GOLD tables; respect every 0 B metadata block.",
    tools=[readonly_data_agents, readonly_bigquery],
    before_tool_callback=capstone_before_tool,
    after_tool_callback=capstone_after_tool,
)

synthesize_stage = LlmAgent(
    name="citation_synthesizer",
    model=DEFAULT_GEMINI_MODEL,
    description="Produces concise, citation-backed executive answers for CheckGrounding.",
    instruction="Cite exact glossary terms, table FQNs, and Auto DQ disclaimers.",
)

# Wire LlmAgent instances directly in edges (no AgentNode, no SequentialAgent)
root_agent = Workflow(
    name="kc_ca_capstone_workflow",
    description="Governed Knowledge Catalog & Conversational Analytics ADK 2.15 Workflow.",
    edges=[
        (START, discover_stage),
        (discover_stage, analyze_stage),
        (analyze_stage, synthesize_stage),
    ],
)
```

Pinning `enable_data_agent_modification=False` is mandatory for consumer agents: otherwise `DataAgentToolset` exposes administrative create/update/delete tools that a prompt injection could abuse to poison `published_context` for every other user in the company.

## Three-Layer Defense-in-Depth Safety Pipeline

No single guardrail defends against every enterprise threat. SQL parsing cannot stop prompt injection inside free-text product comments; prompt classifiers cannot recognize that `tmp_retail_revenue_dump_v2` contains duplicate rows or that `ins_claims_txn` has a stale `loss_date` partition; and regex PII scrubbers miss varied international phone formats and contextual identifiers. Combining three ordered, fail-closed layers covers each blind spot cleanly.

| Layer | Hook / Location | Implementation | Provisioning Mechanism | Cost on Block | Threat Stopped |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **Layer 1** | `before_tool_callback` | `validate_sql_guardrails()` + `check_metadata_gate()` | Python (`kc_ai_lab/sql_guard.py`, `safety.py`) | **`0 B`** BQ scan | PII tables, `BRONZE_ADHOC` traps, stale DQ, DML/DDL, `INFORMATION_SCHEMA`, cross-project FQNs, ReDoS |
| **Layer 2** | Prompt ingress & `after_tool_callback` *(first!)* | `deidentify_with_dlp()` (`kc-ai-workshop-dlp-deid`) | **Terraform** (`google_data_loss_prevention_deidentify_template`) | DLP inspect (~\$1.00/GB) | Raw PII (`EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER`) leaking into Model Armor logs or responses |
| **Layer 3** | Prompt ingress & `after_tool_callback` *(second!)* | Regional `ModelArmorClient` (`kc-ai-workshop-ma-guard`) / `ModelArmorPlugin` | **Python SDK** targeting `modelarmor.{region}.rep.googleapis.com` *(never Terraform; never global floor settings)* | Model Armor (~\$0.10/1M tokens) | Prompt injection, jailbreaks (`MEDIUM_AND_ABOVE`), malicious URIs |

### Layer 1: Linear-Time SQL Guard and `0 B` Metadata Gate

[`kc_ai_lab/sql_guard.py`](../kc_ai_lab/sql_guard.py) avoids catastrophic regular-expression backtracking (ReDoS) by scanning SQL in a single disjoint pass (`_SQL_TOKEN_RE`) that strips `--`, `#`, and `/* ... */` comments, masks string literals (so `'DELETE'` inside a `WHERE` filter does not trigger a false positive), preserves backtick-quoted BigQuery identifiers, rejects inputs above `250,000` bytes or integers exceeding `100` digits, blocks every DML/DDL/scripting keyword (`DELETE`, `DROP`, `UPDATE`, `INSERT`, `MERGE`, `TRUNCATE`, `CREATE`, `ALTER`, `EXPORT`, `CALL`, `EXECUTE`, `GRANT`, `REVOKE`, `BEGIN`, `DECLARE`, `SET`), rejects `INFORMATION_SCHEMA`, and enforces `allowed_projects` on 3-part FQNs.

Next, `extract_referenced_tables(sql)` walks `FROM`, `JOIN`, and comma-joins (ignoring table-valued functions like `UNNEST`) and passes every table to `check_metadata_gate()` in [`kc_ai_lab/safety.py`](../kc_ai_lab/safety.py):

```python
from typing import Any
from kc_ai_lab.config import load_config
from kc_ai_lab.datasets import CERTIFIED_TABLES, RESTRICTED_TABLES, STALE_DQ_TABLES, TRAP_TABLES
from kc_ai_lab.safety import check_metadata_gate
from kc_ai_lab.sql_guard import extract_referenced_tables, validate_sql_guardrails

def metadata_first_before_tool(
    tool: Any, args: dict[str, Any], tool_context: Any
) -> dict[str, Any] | None:
    """Fail-closed Layer 1 callback returning a structured 0 B block dict when unsafe."""
    del tool, tool_context
    sql = str(args.get("query") or args.get("sql") or "")
    if not sql:
        return None
    cfg = load_config()
    allowed = (cfg.project_id,) if cfg.is_valid_project else None
    guard = validate_sql_guardrails(sql, readonly_only=True, allowed_projects=allowed)
    if not guard.ok:
        return {"blocked": True, "bytes_billed": 0, "errors": guard.errors}

    for parts in extract_referenced_tables(sql):
        tbl = parts[-1].lower()
        verdict = check_metadata_gate(
            table=".".join(parts),
            sensitivity="RESTRICTED_PII" if tbl in RESTRICTED_TABLES else "INTERNAL",
            tier="BRONZE_ADHOC" if tbl in TRAP_TABLES else "GOLD",
            is_certified=tbl in CERTIFIED_TABLES,
            dq_passed=tbl not in STALE_DQ_TABLES,
        )
        if not verdict.allowed:
            return {"blocked": True, "bytes_billed": 0, "reason": verdict.reason}
    return None  # Returning None permits BigQueryToolset to execute the query
```

Returning a non-`None` dictionary from ADK's `before_tool_callback` short-circuits tool execution completely: BigQuery never receives the job, incurring **`0 B`** billed and zero storage read audit events on `thelook_users_copy`, `kc_banking_customers_pii`, `stg_pii_leak_demo`, `tmp_retail_revenue_dump_v2`, stale `ins_claims_txn`, or `INFORMATION_SCHEMA`.

### Layer 2 -> Layer 3: Cloud DLP v2 Strictly Before Regional Model Armor REP

Why do we split provisioning between **Terraform** (Cloud DLP v2) and the **Python SDK** (Regional Model Armor)?

- **Cloud DLP v2 in Terraform ([`infra/main.tf`](../infra/main.tf)):** `google_data_loss_prevention_deidentify_template` is mature, deterministic, and lives cleanly under `projects/{project}/locations/{region}/deidentifyTemplates/kc-ai-workshop-dlp-deid` using `replace_with_info_type_config = true` across `EMAIL_ADDRESS`, `PHONE_NUMBER`, `US_SOCIAL_SECURITY_NUMBER`, and `CREDIT_CARD_NUMBER`.
- **Regional Model Armor via Python SDK ([`infra/bootstrap_knowledge_catalog.py`](../infra/bootstrap_knowledge_catalog.py)):** Regional Model Armor requires calling the Regional Endpoint (**REP**) `modelarmor.{region}.rep.googleapis.com` via `modelarmor_v1.ModelArmorClient`. Provisioning `kc-ai-workshop-ma-guard` idempotently in Python avoids Terraform regional endpoint drift, tracks the template directly in `.kc_ai_lab_state.json` for owner-scoped teardown, and guarantees we **never alter project-wide or organization-wide global Model Armor floor settings** (which could unexpectedly disrupt unrelated production workloads sharing the project).

Two subtle implementation details in [`kc_ai_lab/safety.py`](../kc_ai_lab/safety.py) harden `screen_text_dlp_then_model_armor()` against common bugs:

1. **Deterministic non-`dict` serialization (`serialize_for_screening`):** Tool responses in ADK can be Pydantic v2 models (`model_dump(mode="json")`), dataclasses (`asdict`), protobuf wrappers (`to_dict`), nested sets, lists, or even cyclic objects. Serializing them deterministically with `json.dumps(..., sort_keys=True)` and cycle detection guarantees PII buried inside a nested Pydantic attribute never bypasses screening.
2. **Accurate DLP finding counts (`_count_dlp_findings`):** Cloud DLP v2 reports transformations strictly under `resp.overview.transformation_summaries[*].results[*].count`. Summing those exact fields — instead of counting regex brackets in text — prevents forged strings like `"[EMAIL_ADDRESS]"` from inflating finding telemetry.
3. **Strict fail-closed Model Armor parsing (`_parse_model_armor_match_state`):** Any `invocation_result` containing `FAILURE` or `PARTIAL`, any `filter_match_state == MATCH_FOUND` (enum value `2`), any unknown state, or any RPC exception returns `SafetyVerdict(allowed=False, sanitized_payload=None, ...)`.

When attaching Model Armor natively across an ADK `App` runner, use canonical `ModelArmorConfig` and `ModelArmorPlugin` **after** a Cloud DLP v2 pre-pass (keeping `deidentify_sensitive_data=False` when Layer 2 handles DLP directly, and always setting `block_on_screening_failure=True`):

```python
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.api_core.client_options import ClientOptions
from google.cloud import modelarmor_v1
from kc_ai_lab.config import KcAiConfig

def build_regional_model_armor_plugin(cfg: KcAiConfig) -> ModelArmorPlugin:
    """Attach regional Model Armor REP template to an ADK runner (global floor untouched)."""
    endpoint = f"modelarmor.{cfg.resource_region}.rep.googleapis.com"
    async_client = modelarmor_v1.ModelArmorAsyncClient(
        client_options=ClientOptions(
            api_endpoint=endpoint,
            quota_project_id=cfg.project_id,
        )
    )
    ma_config = ModelArmorConfig(
        prompt_template_name=cfg.model_armor_template_name,
        response_template_name=cfg.model_armor_template_name,
        tool_output_template_name=cfg.model_armor_template_name,
        block_on_screening_failure=True,
        deidentify_sensitive_data=False,  # Layer 2 Cloud DLP v2 de-identifies strictly first
    )
    return ModelArmorPlugin(config=ma_config, client=async_client)
```

### Execution Sequence Across All Three Layers

```mermaid
sequenceDiagram
    participant U as "User"
    participant DLP as "Layer 2: Cloud DLP v2"
    participant MA as "Layer 3: Model Armor REP"
    participant AGT as "analyze_stage (LlmAgent)"
    participant L1 as "Layer 1: before_tool_callback"
    participant BQ as "BigQuery (kc_ai_workshop)"

    U->>DLP: "Prompt containing synthetic.user4@example.com"
    DLP-->>MA: "Prompt containing [EMAIL_ADDRESS] (raw PII stripped)"
    MA-->>AGT: "NO_MATCH_FOUND (safe to plan)"
    AGT->>L1: "SELECT ... FROM kc_ai_workshop.retail_fct_orders_certified"
    L1->>L1: "sql_guard (O(n)) + check_metadata_gate (GOLD, dq_passed=True)"
    L1-->>BQ: "Allow execution (WriteMode.BLOCKED, max_bytes_billed >= 50 MiB)"
    BQ-->>DLP: "Tool response rows (after_tool_callback)"
    DLP-->>MA: "De-identified JSON text (dlp_seq < ma_seq)"
    MA-->>AGT: "NO_MATCH_FOUND -> pass sanitized_output to synthesize_stage"
```

## Zero-Content Observability and BigQuery Telemetry

Default LLM instrumentation often captures full prompt bodies, tool arguments, and retrieved rows inside OpenTelemetry (OTel) spans. In regulated environments, unredacted span exports turn Cloud Trace or third-party APM backends into an ungoverned shadow copy of sensitive warehouse data.

Disable message-content capture unconditionally via two environment flags (set in `.env.example` and every Cloud Run / GKE deployment manifest):

```bash
export ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
export OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT
```

Pair zero-content OTel spans with **`BigQueryAgentAnalyticsPlugin`** targeting `kc_ai_workshop.agent_events` (`event_id`, `timestamp`, `agent_name`, `session_id`, `event_type`, `tool_name`, `status`, `latency_ms`, `bytes_billed`, `grounding_score`, `metadata_json`) defined in [`data/seed_kc_mesh.sql`](../data/seed_kc_mesh.sql):

```python
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from kc_ai_lab.config import KcAiConfig

def build_zero_content_bq_telemetry(cfg: KcAiConfig) -> BigQueryAgentAnalyticsPlugin:
    """Stream metadata-only ADK execution telemetry to kc_ai_workshop.agent_events."""
    logger_cfg = BigQueryLoggerConfig(
        enabled=True,
        log_multi_modal_content=False,
    )
    return BigQueryAgentAnalyticsPlugin(
        project_id=cfg.project_id,
        dataset_id=cfg.bq_dataset,
        table_id="agent_events",
        location=cfg.bq_location,
        config=logger_cfg,
    )
```

For deeper hands-on observability configuration, review [Observability with OpenTelemetry](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb) and [Model Armor and Monitoring on GCP](../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb).

## Quotas, Latency, and Safety Unit Economics

Every extra safety hop trades modest latency and token/byte cost for deterministic risk reduction. Estimate combined Layer 2 + Layer 3 screening spend for `100,000` monthly analytical turns averaging `2 KB` of combined prompt + tool-response text (`~500` tokens per turn, `0.2 GB` total text, `50M` tokens) using the illustrative `2026-12-05` snapshot in [`kc_ai_lab/pricing.json`](../kc_ai_lab/pricing.json):

$$\text{Cost}_{\text{safety}} = \left(\frac{N \times B_{\text{turn}}}{10^9}\right) P_{\text{DLP/GB}} + \left(\frac{N \times T_{\text{turn}}}{10^6}\right) P_{\text{MA/1M}}$$

```python
turns = 100_000
dlp_gb = (turns * 2_000) / 1e9          # 0.2 GB
ma_m_tokens = (turns * 500) / 1e6       # 50.0 M tokens
cost_usd = dlp_gb * 1.00 + ma_m_tokens * 0.10
print(f"Monthly DLP + Model Armor estimate: ${cost_usd:.2f}")  # $5.20
```

At \$5.20 per `100,000` turns, Layer 2 + Layer 3 screening costs roughly \$0.000052 per turn — while Layer 1 (`sql_guard` + `check_metadata_gate`) runs in sub-millisecond local CPU time (`< 1 ms` even on `20 KB` SQL queries) and eliminates `100%` of BigQuery scan spend on blocked probes. Keep Cloud DLP v2 (`us-central1`) and Regional Model Armor REP (`modelarmor.us-central1.rep.googleapis.com`) co-located in the same region as your ADK runtime to avoid cross-region RTT inflation (`~40–120 ms` total for both RPCs when co-located).

## Worked Break-It and Incident Postmortems

### Incident 1: Reversed Safety Order Exposing Synthetic Tax IDs in Model Armor Logs

- **Symptom:** During a compliance audit, security reviewers found synthetic SSN-formatted identifiers (`000-00-1042`) from a customer-support paste inside regional Model Armor inspection logs.
- **Root Cause:** An engineer registered `ModelArmorPlugin` before the Cloud DLP v2 callback, evaluating `Model Armor -> DLP v2`. Whenever Model Armor flagged a prompt injection embedded alongside a tax ID, it logged the raw, unredacted payload.
- **Detection:** Running the causal `NonceDlpSpy` check (covered in detail in [Lecture 09](09_eval_finops_context_testing_and_capstone.md)) revealed `ma_seq < dlp_seq` and raw PII inside `ma_req.user_prompt_data.text`.
- **Fix & Permanent Guardrail:** Consolidated screening through `screen_text_dlp_then_model_armor()`, guaranteeing `dlp_seq < ma_seq` and passing `redacted_text` — never `raw_text` — into `sanitize_user_prompt` / `sanitize_model_response`.

### Incident 2: Prompt Injection Rewriting a Production Data Agent

- **Symptom:** Retail margin answers suddenly stopped excluding `Cancelled` orders across all dashboards after an interactive testing session.
- **Root Cause:** `DataAgentToolset` was initialized without `DataAgentToolConfig(enable_data_agent_modification=False)`, and the runtime service account held edit permissions on the Data Agent resource. An adversarial prompt in a test comment induced the agent to call an agent-update tool and rewrite `system_instruction`.
- **Detection:** Cloud Audit Logs showed `UpdateDataAgent` executed by the conversational runtime identity outside the CI deployment pipeline.
- **Fix & Permanent Guardrail:** Pinned `DataAgentToolConfig(enable_data_agent_modification=False)` in code, removed Data Agent admin/editor IAM roles from all runtime service accounts (least privilege), and added an AST/config assertion in capstone gate `R4`.

### Incident 3: Catastrophic ReDoS Freeze in a Naive SQL Regex Guard

- **Symptom:** A single `4 KB` malformed query containing nested quotes and repeated hyphens stalled an async FastAPI/ADK worker for `18` seconds (`100%` CPU).
- **Root Cause:** A hand-written regex used overlapping quantifiers (`(?:[^']+|\\.)*`) to strip SQL string literals, triggering exponential backtracking (`O(2^n)`) on an unclosed quote.
- **Fix & Permanent Guardrail:** Replaced the regex with the disjoint, zero-backtracking lexer `_SQL_TOKEN_RE` in [`kc_ai_lab/sql_guard.py`](../kc_ai_lab/sql_guard.py) plus hard `MAX_SQL_BYTES = 250_000` and `MAX_SAFE_INT_DIGITS = 100` bounds, verified with adversarial fuzz strings completing in `< 5 ms`.

### Incident 4: `adk web` Skipping Dotted Folders and Global Floor Setting Regression

- **Symptom:** Two classroom failures occurred in one afternoon: (1) running `adk web` on the workshop root showed zero agents, and (2) a Terraform prototype modifying project-wide Model Armor floor settings broke an adjacent team's internal security-research chatbot.
- **Root Cause:** (1) `NestedAgentLoader` rejected dotted folder names like `08.2_*` because they are invalid Python package identifiers; (2) mutating project-level Model Armor floor settings applies globally across every Vertex AI request in that project.
- **Fix & Permanent Guardrail:** Moved all 5 runnable packages into identifier-safe `adk_agents/*` directories, removed Model Armor completely from Terraform, and provisioned only an isolated regional template (`kc-ai-workshop-ma-guard`) via Python SDK targeting `modelarmor.{region}.rep.googleapis.com`.

## Design Trade-Offs and Architectural Comparisons

| Decision Point | Workshop Choice | Alternative | Trade-Off Rationale |
| :--- | :--- | :--- | :--- |
| **Orchestration primitive** | Compiled `Workflow` DAG (direct `LlmAgent` edges) | Free-form single `LlmAgent` with all tools | `Workflow` enforces discovery-before-SQL-before-synthesis deterministically, at the cost of extra stage handoff latency |
| **Safety IaC boundary** | Terraform for Cloud DLP v2; Python SDK for Regional Model Armor REP | Everything in Terraform | Avoids REP provider drift, prevents accidental edits to global floor settings, and ties template cleanup to the per-owner ledger |
| **Catalog MCP transport** | Hosted Remote MCP (`2026-07-28`) + local MCP Toolbox only for `search_aspect_types` | Self-hosted custom MCP wrapper for all APIs | Zero patching overhead for 15 core tools while still supporting aspect-type search locally |
| **DLP `404` fallback** | Fallback to inline `replace_with_info_type_config` on `NotFound`/`InvalidArgument`; fail closed on all other errors | Hard fail on missing template | Smooths first-time developer onboarding while preserving strict fail-closed semantics during outages or auth failures |
| **OTel span content** | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` + `NO_CONTENT` | Full prompt/response span logging | Eliminates PII shadow storage in trace systems; debug quality issues offline using `eval_golden_20.jsonl` |

## Self-Check Review Questions

1. Name all **3 Hosted Remote MCP endpoints** and account for all **15 unique tools** (including the shared async polling tool and protocol revision date).
2. Which specific prebuilt Knowledge Catalog tool requires local **MCP Toolbox** (`toolbox-adk==1.4.0`) instead of `https://dataplex.googleapis.com/mcp`, and how do you expose Data Lineage in Toolbox?
3. Why must runnable ADK agents live under identifier-safe `adk_agents/*` directories rather than `08.2_*` lesson folders?
4. Spot the four bugs in this snippet:
   `from google.adk.tools.bigquery import BigQueryToolset`
   `from google.adk.integrations.data_agent import DataAgentToolset`
   `from google.adk.workflow import AgentNode, SequentialAgent`
5. Why must **Layer 2 (Cloud DLP v2)** always execute strictly *before* **Layer 3 (Regional Model Armor REP)**, and why is Model Armor provisioned via Python SDK instead of altering global floor settings in Terraform?
6. Where inside a Cloud DLP v2 `deidentify_content` response must you read the authoritative transformation count, and why shouldn't you count `"[EMAIL_ADDRESS]"` substrings?
7. Which two environment variables enforce zero-content OpenTelemetry telemetry spans in ADK `2.15.0`?

<details>
<summary>Answer Key</summary>

1. Stateless MCP revision **`2026-07-28`**: (a) `https://dataplex.googleapis.com/mcp` (`3`: `search_entries`, `lookup_context`, `lookup_entry`), (b) `https://dataplex.googleapis.com/mcp/data-products` (`10` CRUD tools: `create/get/list/update/delete_data_product` and `create/get/list/update/delete_data_asset`, plus `1` shared `get_operation` LRO poller), and (c) `https://datalineage.googleapis.com/mcp` (`1`: `search_lineage`). Total: `3 + 10 + 1 + 1 = 15` unique tools.
2. **`search_aspect_types`** (`toolbox --prebuilt dataplex --stdio`, `v0.31.0+`, `DATAPLEX_PROJECT`). Data Lineage is not in the prebuilt `dataplex` bundle and requires an explicit `--config` YAML file mapping `datalineage-search-lineage` -> `search_lineage`.
3. ADK's **`NestedAgentLoader`** imports each agent directory as a Python package; dots and leading digits (`08.2_*`) are invalid Python module identifiers and fail discovery under `adk web`.
4. (a) Use `google.adk.integrations.bigquery` (not deprecated `google.adk.tools.bigquery`); (b) use `google.adk.tools.data_agent` (`google.adk.integrations.data_agent` does not exist); (c) `AgentNode` does not exist — wire `LlmAgent` directly in `Workflow(edges=...)`; (d) `SequentialAgent` is deprecated (use `Workflow`).
5. Model Armor logs inspected text and matches for security auditing; running Cloud DLP v2 first ensures only `[INFO_TYPE]` tokens reach Model Armor logs. Provisioning the regional template (`modelarmor.{region}.rep.googleapis.com`) via Python SDK avoids Terraform REP drift, registers the template for per-owner ledger teardown, and never modifies project-wide global floor settings that impact other workloads.
6. Sum `resp.overview.transformation_summaries[*].results[*].count`. Substring counting is easily spoofed if raw user text already contains literal `"[EMAIL_ADDRESS]"`.
7. `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`.

</details>

## Official Documentation

| Topic | Official Documentation |
| :--- | :--- |
| Knowledge Catalog MCP Overview | [MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview) |
| Use Hosted Remote MCP Servers | [Use Remote MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp) |
| Hosted Remote MCP Tool Reference | [MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp) · [`search_entries`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/search_entries) · [`lookup_context`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/lookup_context) · [`lookup_entry`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/lookup_entry) · [`get_operation`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/get_operation) |
| Data Products MCP Tools | [`create_data_product`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/create_data_product) · [`list_data_products`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/list_data_products) · [`list_data_product_aspect_types`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/list_data_product_aspect_types) · [`update_data_product_aspects`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/mcp/tools_list/update_data_product_aspects) |
| Data Lineage Remote MCP | [Use Lineage MCP](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp) · [Lineage MCP Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp) · [`search_lineage`](https://docs.cloud.google.com/knowledge-catalog/docs/reference/data-lineage/mcp/tools_list/search_lineage) |
| MCP Toolbox (Prebuilt & Lineage) | [Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/knowledge-catalog/docs/pre-built-tools-with-mcp-toolbox) · [Use Lineage MCP Toolbox](https://docs.cloud.google.com/knowledge-catalog/docs/use-lineage-mcp-toolbox) |
| Discovery & Enrichment Agents | [Use Discovery Agent](https://docs.cloud.google.com/knowledge-catalog/docs/use-discovery-agent) · [Build Agent to Enrich Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/build-agent-to-enrich-metadata) |
| Governance Workflows (`changeRequests`) | [About Governance Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/about-governance-workflows) · [Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows) |
| Security, Privacy & Compliance | [Knowledge Catalog Security](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) · [Google ADK Docs](https://adk.dev/) |

## Related Primers and Next Steps

- [Multi-Agent Patterns](../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) — DAG composition, handoffs, and state isolation.
- [Human-in-the-Loop and Permissions](../../../learning/16-agents-and-tool-use/06_human_in_the_loop_and_permissions.ipynb) — approval gates mirroring `enrichment_agent`.
- [Prompt Injection Lab](../../../learning/18-guardrails-security-and-llmops/02_prompt_injection_lab.ipynb) — direct and indirect injection vectors countered by Model Armor.
- [Observability with OpenTelemetry](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb) — span structure and privacy-safe tracing.
- [Model Armor and Monitoring on GCP](../../../learning/18-guardrails-security-and-llmops/06_scale_on_gcp_model_armor_and_monitoring.ipynb) — regional templates and operational monitoring.
- [Next Lecture: Evaluation, FinOps, Context Testing, and Capstone](09_eval_finops_context_testing_and_capstone.md) — quantify context lift with paired bootstrap 95% CIs, track `billableTokenUsage`, pass the 100-point anti-cheater capstone grader, and verify zero-remnant teardown.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
