# Lecture 05 — Model Context Protocol: Stdio, Cloud Run, Managed GCP MCP, and Toolbox

> [Lectures Index](./README.md) | [Workshop README](../README.md) | [Architecture 05](../architectures/05_mcp_stdio_cloud_run_and_managed_mcp_topology.md) | [Cheatsheet 05](../cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md) | [Slide Deck 03](../slides/03_mcp_config_testing_and_first_deploy_deck.md)

**Module Covered:** `m05_model_context_protocol` (`l05_1_local_mcp_stdio`, `l05_2_remote_mcp_on_cloud_run`, `l05_3_google_cloud_managed_mcp`, `l05_4_mcp_toolbox_for_databases`)

## 1. Engineering Problem and Production Stakes

As enterprise organizations scale beyond a single **TheLook Analyst** agent to dozens of agents across Python, Go, Java, and TypeScript teams, copying and pasting custom `FunctionTool` wrappers into every repository collapses under operational drift. Every time BigQuery governance rules change, a retail SKU schema evolves, or IAM scopes tighten, engineers have to patch and redeploy every single agent repository independently.

The **Model Context Protocol (MCP, `2026-07-28` specification)** solves this `M x N` integration explosion by defining a single JSON-RPC 2.0 contract between AI hosts and external tool servers. Yet naïve MCP rollouts trigger four concrete production failures that Module 05 eliminates head-on:

1. **Legacy SSE Transport Debt and Cloud Run Autoscaling Breaks:** Early MCP examples relied on dual-endpoint HTTP+SSE (`SseConnectionParams`), which pins long-lived server-sent event streams to individual container instances and breaks clean scale-to-zero load balancing on Cloud Run. The `2026-07-28` MCP specification standardizes remote servers on **Streamable HTTP** (`StreamableHTTPConnectionParams`), and ADK `2.15.0` explicitly deprecates SSE.
2. **Authentication Mix-Ups and Static API Keys:** Teams routinely confuse two distinct Google Cloud bearer tokens: **OIDC ID tokens** (required by private Cloud Run IAM ingress in `l05_2`) versus **OAuth 2.0 access tokens** plus `x-goog-user-project` headers (required by Google Cloud Managed MCP endpoints like `https://bigquery.googleapis.com/mcp` in `l05_3`). Worse, attempting to authenticate Managed MCP with static API keys fails immediately and violates enterprise zero-secret mandates.
3. **Unfiltered Discovery Latency and Prompt Token Bloat:** Left at default settings (`tool_list_cache_ttl_seconds=0` and `tool_filter=None`), an MCP client calls `tools/list` on **every single model turn** and injects every exposed tool schema from the remote server into Gemini's system prompt. Over a 20-turn analyst session, repeated remote discovery wastes seconds of cumulative wall-clock latency while bloated tool schemas degrade tool-calling accuracy and inflate input token costs.
4. **Prompt-Only Read-Only Guardrails:** Relying solely on client-side prompts (*"Only run SELECT queries"*) or even client-side `tool_filter` is insufficient when regulated datasets are involved. Enterprise teams require **server-side IAM CEL enforcement** (`roles/mcp.toolUser` with `tool.isReadOnly == true`) or pre-reviewed, parameterized SQL templates served through **MCP Toolbox for Databases** (`ToolboxToolset`).

Module 05 builds all four MCP integration patterns cleanly (`l05_1`–`l05_4`), removes every legacy third-party weather call across the old MCP lessons, fixes the local `:8000` port collision with `adk web`, and connects directly into Google Cloud's Managed MCP ecosystem.

## 2. Core Mental Model and First Principles

The MCP `2026-07-28` architecture defines three distinct runtime roles communicating over JSON-RPC 2.0:

| Role | Concrete Implementation in Basics | Primary Responsibility |
| :--- | :--- | :--- |
| **MCP Host** | ADK `LlmAgent` + `Runner` (`gemini-3.8-flash`) | Orchestrates user conversation, decides when to call tools, enforces `RunConfig` budgets. |
| **MCP Client** | ADK `McpToolset` (`google.adk.tools.mcp_tool`) | Manages transport connection, injects auth headers via `header_provider`, runs `tools/list` and `tools/call`, applies `tool_filter` and TTL caching. |
| **MCP Server** | FastMCP Stdio (`l05_1`), Cloud Run FastMCP (`l05_2`), Google Managed MCP (`l05_3`), or MCP Toolbox (`l05_4`) | Advertises JSON-Schema tool definitions and executes validated backend operations under least-privilege IAM. |

### Four First-Principles MCP Integration Patterns

Rather than forcing every workload through one transport, choose the simplest pattern that matches your deployment boundary:

1. **Pattern 1 — Local Stdio Subprocess (`l05_1`):** `McpToolset` spawns a local FastMCP Python subprocess and exchanges JSON-RPC messages over `stdin`/`stdout`. Zero network sockets open, making Stdio ideal for developer CLI tooling and local deterministic testing.
2. **Pattern 2 — Custom Remote Streamable HTTP on Cloud Run (`l05_2`):** When multiple agents share proprietary business logic (such as custom TheLook promotional pricing calculators), deploy FastMCP over Streamable HTTP behind Cloud Run IAM (`--no-allow-unauthenticated`) and inject fresh audience-scoped OIDC ID tokens per turn using `header_provider`.
3. **Pattern 3 — Google Cloud Managed Remote MCP (`l05_3`):** For native Google Cloud services (BigQuery, Knowledge Catalog, Spanner, Managed Spark, Cloud Run, Storage, Observability), skip building and patching custom MCP servers altogether! Connect directly to Google's managed endpoints (e.g., `https://bigquery.googleapis.com/mcp`) using ADC OAuth tokens, `x-goog-user-project`, `roles/mcp.toolUser`, and IAM CEL read-only conditions.
4. **Pattern 4 — MCP Toolbox for Databases (`l05_4`):** When database administrators prohibit arbitrary model-generated SQL altogether, author parameterized SQL statements inside `tools.yaml`, host MCP Toolbox, and connect ADK via `ToolboxToolset(server_url=..., toolset_name=..., bound_params=...)`.

## 3. Intuition and Worked Quantitative Example

### Operational Intuition: Discovery Caching (`tool_list_cache_ttl_seconds`) and `tool_filter`

Every time an `LlmAgent` begins a turn, ADK calls `toolset.get_tools(readonly_context)` to construct Gemini's tool declaration list. When `McpToolset` connects to a remote Streamable HTTP server:
- If `tool_list_cache_ttl_seconds=0` (uncached), **every single turn** fires a remote `tools/list` JSON-RPC round-trip (`~150–180 ms` per turn including TLS/OAuth check).
- If `tool_list_cache_ttl_seconds=300` (5-minute cache), turn 1 fetches `tools/list` once (`~160 ms`), and turns 2 through 20 reuse the cached schemas locally in `< 1 ms`!
- Pairing that cache with `tool_filter=["list_table_ids", "get_table_info", "execute_sql_readonly"]` prunes 6 unused BigQuery MCP tool schemas (`~1,200` tokens saved **per turn** = `24,000` input tokens saved per 20-turn session!).

| Knob on `McpToolset` | Default / Unoptimized | Tuned Basics Setting | Measured Engineering Benefit |
| :--- | :--- | :--- | :--- |
| `tool_list_cache_ttl_seconds` | `0` (or unset) | `300` (5 minutes) | Eliminates `19` redundant `tools/list` RPCs over a 20-turn session (`~3.04s` saved). |
| `tool_filter` | `None` (expose all tools) | `["list_table_ids", "get_table_info", "execute_sql_readonly"]` | Blocks write tools client-side and cuts ~`1,200` schema tokens/turn. |
| `tool_name_prefix` | `None` | `"bq_mcp_"` (multi-server) | Prevents name collisions when attaching BigQuery + Spark + Dataplex MCP servers. |
| `timeout` | `5.0`–`30.0s` | `30.0` seconds | Prevents premature cancellation on analytical BigQuery SQL queries. |

### 4-Line Python Discovery Latency Sizing Rule

```python
def mcp_session_overhead_s(turns: int, list_ms: float, call_ms: float, cached: bool) -> float:
    discovery_calls = 1 if cached else turns
    return round((discovery_calls * list_ms + turns * call_ms) / 1000.0, 2)
```

### Worked Numerical Example: 20-Turn TheLook Analyst Session Over Managed BigQuery MCP

Consider an executive analyst conducting a **20-turn interactive session** against `https://bigquery.googleapis.com/mcp`, where each remote `tools/list` RPC takes `160 ms` (`0.16 s`) and each remote `tools/call` averages `120 ms` (`0.12 s`) of MCP protocol overhead:

1. **Uncached Managed BigQuery MCP (`tool_list_cache_ttl_seconds=0`):**
   - Discovery overhead: `20 turns * 0.16 s = 3.20 s`
   - Tool execution overhead: `20 turns * 0.12 s = 2.40 s`
   - **Total MCP protocol overhead: `5.60 s`** (more than half spent re-fetching static tool schemas!).
2. **Cached Managed BigQuery MCP (`tool_list_cache_ttl_seconds=300`):**
   - Discovery overhead: `1 initial call * 0.16 s = 0.16 s` (turns 2–20 hit memory cache)
   - Tool execution overhead: `20 turns * 0.12 s = 2.40 s`
   - **Total MCP protocol overhead: `2.56 s`** — saving **`3.04 seconds` (`54.3%` protocol reduction)** per session!
3. **Token Savings From `tool_filter` Across 1,000 Monthly Sessions:**
   - Pruning 6 unused write/job-management schemas saves ~`1,200` input tokens/turn x `20` turns = `24,000` tokens/session.
   - Over 1,000 sessions (`24M` saved input tokens) on `gemini-3.8-flash` (\$0.75 / 1M input), `tool_filter` saves **\$18.00 / month** in pure prompt bloat while reducing tool-selection errors.

![Module 05 MCP Transports, Discovery Caching, and Managed BigQuery MCP](../assets/05_mcp_transport_latency_and_discovery_overhead.png)

*Figure 5.1: Stacked 20-turn cumulative discovery (`tools/list`, amber) vs. execution (`tools/call`, blue) overhead across local Stdio, Cloud Run Streamable HTTP, Managed BigQuery MCP (uncached vs. `300s` TTL), and MCP Toolbox.*

## 4. ADK 2.15.0 Internals and API Surface

### 4.1 Canonical `McpToolset` & Transport Symbols

Always import camelCase `McpToolset`—legacy uppercase `MCPToolset` emits a `DeprecationWarning` in ADK `2.15.0`:

| Symbol | Canonical Import Path | Status in ADK `2.15.0` |
| :--- | :--- | :---: |
| `McpToolset` | `google.adk.tools.mcp_tool.McpToolset` | **GA (Canonical)** |
| `StdioConnectionParams` | `google.adk.tools.mcp_tool.StdioConnectionParams` | **GA** |
| `StreamableHTTPConnectionParams` | `google.adk.tools.mcp_tool.StreamableHTTPConnectionParams` | **GA (Remote Standard)** |
| `SseConnectionParams` | `google.adk.tools.mcp_tool.SseConnectionParams` | **Deprecated** |
| `ToolboxToolset` | `google.adk.tools.toolbox_toolset.ToolboxToolset` | **GA** |

### 4.2 Google Cloud Managed Remote MCP Catalog & BigQuery Tools

Google Cloud exposes production Managed MCP servers over Streamable HTTP with unified IAM governance:

| Google Cloud Service | Endpoint URL | Stage | Highlighted Tools & Cross-Links |
| :--- | :--- | :---: | :--- |
| **BigQuery** (`l05_3` live lab) | `https://bigquery.googleapis.com/mcp` | **GA** | `list_dataset_ids`, `get_dataset_info`, `list_table_ids`, `get_table_info`, `execute_sql_readonly`, `execute_sql`, `get_query_results`, `get_job`, `cancel_job` |
| **Knowledge Catalog (Dataplex)** | `https://dataplex.googleapis.com/mcp` | **GA** | Catalog search, entry metadata, lineage, sensitivity aspect lookup |
| **Spanner** | `https://spanner.googleapis.com/mcp` | **GA** | Schema DDL lookup, instance inspection, read-only SQL |
| **Managed Service for Apache Spark** | `https://dataproc.googleapis.com/mcp` *(regional: `dataproc-{region}.googleapis.com/mcp`)* | **GA** | 15 Spark batch/session/cluster tools — see [Spark MCP Lab 07.3](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md) & [Lakehouse Capstone 07.4](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.4_adk2_agentic_lakehouse_ml_capstone/README.md) |
| **Cloud Run & Cloud Storage** | `https://run.googleapis.com/mcp`, `https://storage.googleapis.com/storage/mcp` | **GA** | Service revisions, logs, bucket metadata, object listing |
| **Observability & Infrastructure** | `logging`, `monitoring`, `cloudtrace`, `iam`, `sqladmin`, `compute`, `container` (`*.googleapis.com/mcp`) | **GA** | Operational logs, PromQL metrics, traces, IAM and resource queries |
| **Agent Retrieval (Vector Search)** | `https://vectorsearch.googleapis.com/mcp` | **Preview** | Semantic vector similarity retrieval |
| **Agent Search (Discovery Engine)** | `https://discoveryengine.googleapis.com/mcp` | **Preview** | Enterprise search retrieval over Discovery Engine stores |

### 4.3 IAM Governance and CEL Conditions for Managed MCP

Every call to a Google Cloud Managed MCP server undergoes **two** authorization gates before executing:
1. **MCP Protocol Gate (`roles/mcp.toolUser`):** Principal must hold `roles/mcp.toolUser` (granted automatically to `adk-basics-rt` and optionally `active_principal_member` in `workshops/google-adk-shared/infra/modules/base/main.tf`).
2. **Underlying Service Role + IAM CEL Condition:** Principal must hold service permissions (`roles/bigquery.jobUser` + `roles/bigquery.dataViewer`), optionally narrowed by an IAM CEL condition evaluating live MCP tool attributes:
   - `tool.isReadOnly == true` (blocks write tools like `execute_sql` server-side!)
   - `tool.name == "execute_sql_readonly"` (explicit per-tool allowlisting)
   - `resource.service == "bigquery.googleapis.com"` (service scoping)
   - VPC Service Controls conditions: `mcp.is_mcp` and `mcp.tool.is_read_only`.

### 4.4 JSON-RPC 2.0 Wire Anatomy (`tools/list` and `tools/call`)

Understanding the exact wire payloads transmitted over Streamable HTTP (`2026-07-28` specification) helps you debug `HTTP 401`/`403` and schema mismatch failures quickly:

```json
// Request 1: Tool discovery (cached for 300s when tool_list_cache_ttl_seconds=300)
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}

// Request 2: Read-only BigQuery invocation gated by roles/mcp.toolUser + CEL
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "execute_sql_readonly",
    "arguments": {
      "project_id": "my-project-id",
      "query": "SELECT category, COUNT(*) AS products FROM `bigquery-public-data.thelook_ecommerce.products` GROUP BY 1 LIMIT 5"
    }
  }
}
```

When `McpToolset` evaluates `tool_filter`, it filters the `result.tools` array returned by Request 1 locally before passing declarations to Gemini—keeping prompt schemas lean while server-side IAM CEL independently verifies `tool.isReadOnly == true` on Request 2.

## 5. Google Cloud Reference Architecture and Dataflow

```mermaid
flowchart TB
    ROOT["ADK Host: TheLook Analyst LlmAgent<br/>(gemini-3.8-flash)"]

    subgraph LOCAL["Local Dev Pattern (l05_1)"]
        C1["McpToolset (StdioConnectionParams)"]
        S1["FastMCP Subprocess (server.py)<br/>(Deterministic TheLook Tools, Zero Network)"]
        C1 -->|"JSON-RPC 2.0 stdin/stdout"| S1
    end

    subgraph RUN_PAT["Custom Remote Pattern (l05_2)"]
        C2["McpToolset (StreamableHTTP)<br/>+ OIDC ID-Token header_provider"]
        S2["Cloud Run FastMCP Service<br/>(IAM Invoker / Local 127.0.0.1:8081)"]
        C2 -->|"Streamable HTTP + OIDC Token"| S2
    end

    subgraph GCP_MCP["Google Cloud Managed MCP (l05_3)"]
        C3["McpToolset (StreamableHTTP)<br/>+ OAuth header_provider + tool_filter + TTL=300s"]
        GATE["IAM Gate: roles/mcp.toolUser<br/>+ CEL: tool.isReadOnly == true"]
        ENDP["https://bigquery.googleapis.com/mcp<br/>(Plus dataplex, spanner, dataproc, vectorsearch)"]
        C3 -->|"Bearer OAuth + x-goog-user-project"| GATE --> ENDP
    end

    subgraph TBOX["DBA-Governed SQL Pattern (l05_4)"]
        C4["ToolboxToolset<br/>(toolset_name + bound_params)"]
        S4["MCP Toolbox for Databases<br/>(Reviewed tools.yaml Templates)"]
        C4 -->|"Parameterized Tool Calls"| S4
    end

    ROOT --> C1
    ROOT --> C2
    ROOT --> C3
    ROOT --> C4
```

### Managed BigQuery MCP Discovery Caching and IAM CEL Sequence (`l05_3`)

```mermaid
sequenceDiagram
    participant Agent as TheLook LlmAgent
    participant Client as McpToolset (TTL=300s)
    participant Auth as header_provider (ADC)
    participant IAM as Cloud IAM + CEL Gate
    participant BQ as bigquery.googleapis.com/mcp

    Note over Agent,BQ: Turn 1 - Authenticated Discovery (Cached for 300s)
    Agent->>Client: get_tools(readonly_context)
    Client->>Auth: fetch fresh OAuth access token + x-goog-user-project
    Auth-->>Client: Bearer token headers
    Client->>IAM: JSON-RPC tools/list
    IAM->>BQ: Authorize roles/mcp.toolUser
    BQ-->>Client: 9 BigQuery MCP tool schemas
    Client->>Client: Filter to 3 read-only tools & cache for 300s

    Note over Agent,BQ: Turn 2 - Cached Call + Server-Side Read-Only Check
    Agent->>Client: call execute_sql_readonly("SELECT category, ...")
    Client->>IAM: JSON-RPC tools/call (0 extra tools/list calls)
    IAM->>IAM: Verify tool.isReadOnly == true
    IAM->>BQ: Run read-only query on thelook_ecommerce
    BQ-->>Agent: Grounded JSON rows

    Note over Agent,IAM: Break-It: Attempt Write Tool (execute_sql)
    Client->>IAM: JSON-RPC tools/call (execute_sql DROP TABLE)
    IAM-->>Client: HTTP 403 Permission Denied (IAM CEL blocked write)
```

### Module 05 Lesson Progression Map

| Lesson Directory | Legacy Source(s) | Transport & Service | Stage 5 Break-It Exercise |
| :--- | :--- | :--- | :--- |
| `l05_1_local_mcp_stdio` | `mcp_server_00_custom` | `StdioConnectionParams` + local FastMCP (zero external weather APIs) | Invalid SKU/category returns structured MCP error cleanly |
| `l05_2_remote_mcp_on_cloud_run` | `mcp_server_01_remote_sse` + `mcp_server_02_remote_streamablehttp` *(merged)* | `StreamableHTTPConnectionParams` + OIDC ID token (`127.0.0.1:8081`, SSE marked deprecated) | Unauthenticated call rejected with HTTP `401`/`403` |
| `l05_3_google_cloud_managed_mcp` | *(new)* | `https://bigquery.googleapis.com/mcp`, OAuth Bearer + `x-goog-user-project`, `roles/mcp.toolUser`, IAM CEL | Missing `x-goog-user-project` or blocked write tool (`execute_sql`) |
| `l05_4_mcp_toolbox_for_databases` | *(new)* | `ToolboxToolset` + declarative `tools.yaml` (`thelook_analytics`) BigQuery templates + `bound_params` | Out-of-range `@row_limit` (`> 20`) and mutating DDL/DML rejected cleanly |

## 6. Annotated Production Code Walkthrough

### 6.1 Local FastMCP Stdio Server and ADK `McpToolset` (`l05_1`)

```python
import sys
from pathlib import Path
from mcp import StdioServerParameters
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams

SERVER_SCRIPT = Path(__file__).resolve().parent / "server.py"

local_mcp = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=["-B", str(SERVER_SCRIPT)],
        ),
        timeout=30.0,
    ),
    tool_filter=["list_thelook_categories", "get_category_margin_benchmark"],
    tool_list_cache_ttl_seconds=300,
)

root_agent = LlmAgent(
    name="thelook_stdio_mcp_analyst",
    model="gemini-3.8-flash",
    instruction="Use the local TheLook MCP tools to answer margin benchmark questions.",
    tools=[local_mcp],
)
```

### 6.2 Cloud Run Remote Streamable HTTP + OIDC ID-Token `header_provider` (`l05_2`)

Always use `StreamableHTTPConnectionParams` (never deprecated `SseConnectionParams`) and keep local test runs on port `8081` (`MCP_HTTP_URL`) so `adk web` on `:8000` never collides:

```python
import os
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

MCP_HTTP_URL = os.getenv("MCP_HTTP_URL", "http://127.0.0.1:8081/mcp")

def cloud_run_oidc_headers(_readonly_context) -> dict[str, str]:
    """Mint a short-lived OIDC ID token scoped to the Cloud Run MCP audience."""
    if not MCP_HTTP_URL.startswith("https://"):
        return {}
    audience = MCP_HTTP_URL.rstrip("/").removesuffix("/mcp")
    token = id_token.fetch_id_token(Request(), audience)
    return {"Authorization": f"Bearer {token}"}

remote_mcp = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=MCP_HTTP_URL,
        timeout=30.0,
        terminate_on_close=True,
    ),
    header_provider=cloud_run_oidc_headers,
    tool_list_cache_ttl_seconds=300,
)
```

### 6.3 Google Cloud Managed BigQuery MCP (`l05_3`)

```python
import os
import google.auth
from google.auth.transport.requests import Request
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

def managed_bq_mcp_headers(_readonly_context) -> dict[str, str]:
    """Inject ADC OAuth Bearer token and quota project header (never API keys)."""
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    if not creds.valid:
        creds.refresh(Request())
    return {
        "Authorization": f"Bearer {creds.token}",
        "x-goog-user-project": os.environ["GOOGLE_CLOUD_PROJECT"],
    }

managed_bq_mcp = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://bigquery.googleapis.com/mcp",
        timeout=30.0,
    ),
    header_provider=managed_bq_mcp_headers,
    tool_filter=["list_table_ids", "get_table_info", "execute_sql_readonly"],
    tool_list_cache_ttl_seconds=300,
)

root_agent = LlmAgent(
    name="thelook_managed_bq_mcp_analyst",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    instruction="Discover schemas via get_table_info and query thelook_ecommerce via execute_sql_readonly.",
    tools=[managed_bq_mcp],
)
```

### 6.4 MCP Toolbox for Databases (`l05_4` `tools.yaml` + `ToolboxToolset`)

```yaml
# Declarative DBA-reviewed SQL template in tools.yaml
sources:
  thelook-bq:
    kind: bigquery
    project: ${GOOGLE_CLOUD_PROJECT}
    location: US
tools:
  top_categories_by_revenue:
    kind: bigquery-sql
    source: thelook-bq
    description: Return top TheLook product categories ranked by completed order revenue.
    parameters:
      - name: row_limit
        type: integer
        description: Maximum number of categories to return (1-20).
    statement: |
      SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) AS revenue_usd
      FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
      JOIN `bigquery-public-data.thelook_ecommerce.products` AS p ON oi.product_id = p.id
      WHERE oi.status = 'Complete'
      GROUP BY p.category
      ORDER BY revenue_usd DESC
      LIMIT @row_limit;
toolsets:
  thelook_analytics:
    - top_categories_by_revenue
```

```python
import os
from google.adk.tools.toolbox_toolset import ToolboxToolset

toolbox = ToolboxToolset(
    server_url=os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000"),
    toolset_name="thelook_analytics",
    bound_params={"row_limit": 10},  # Optional server-enforced parameter hidden from LLM overrides
)
```

### 6.5 Private Cloud Run MCP Deployment Command (`l05_2`)

Deploy custom Streamable HTTP MCP services behind Cloud Run IAM (`--no-allow-unauthenticated`), tagging with `workshop=google-adk` so teardown and billing filters track them cleanly:

```bash
gcloud run deploy thelook-mcp-server \
  --source workshops/google-adk-basics/m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run \
  --region us-central1 \
  --no-allow-unauthenticated \
  --service-account "adk-basics-rt@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com" \
  --labels "workshop=google-adk,lesson=l05_2"
```

## 7. Failure Modes, Forensics, and Break-It Diagnostics

| Failure Mode | Trigger (Stage 5 Break-It) | Forensic Symptom | Verified ADK `2.15.0` Fix |
| :--- | :--- | :--- | :--- |
| **Missing `roles/mcp.toolUser` (`l05_3`)** | Calling `https://bigquery.googleapis.com/mcp` with only `roles/bigquery.jobUser`. | `HTTP 403 Permission Denied` on `tools/list`. | Grant `roles/mcp.toolUser` (via `active_principal_member` in Terraform) alongside BigQuery roles. |
| **Missing `x-goog-user-project` Header** | Passing only `Authorization: Bearer ...` to Managed BigQuery MCP. | `HTTP 403` quota project error. | Always return `"x-goog-user-project": os.environ["GOOGLE_CLOUD_PROJECT"]` from `header_provider`. |
| **Wrong Token Type for Cloud Run (`l05_2`)** | Sending an OAuth access token instead of an OIDC ID token to private Cloud Run. | `HTTP 401 Unauthorized` at Cloud Run IAM proxy. | Mint an audience-scoped ID token via `google.oauth2.id_token.fetch_id_token(Request(), url)`. |
| **Local Port `:8000` Collision (`l05_2`)** | Starting local FastMCP HTTP server on default `:8000` alongside `adk web`. | `OSError: [Errno 98] Address already in use`. | Run `adk web` on `127.0.0.1:8000` and local remote-MCP server (`MCP_HTTP_URL`) on `127.0.0.1:8081`. |
| **Uncached `tools/list` Latency Spike** | Leaving `tool_list_cache_ttl_seconds=0` on remote MCP endpoints. | `+3.0s` wasted across a 20-turn session. | Set `tool_list_cache_ttl_seconds=300` and narrow `tool_filter`. |
| **Deprecated `MCPToolset` / `SseConnectionParams`** | Importing legacy uppercase class or SSE transport. | `DeprecationWarning` fails Gate 6. | Use camelCase `McpToolset` and `StreamableHTTPConnectionParams`. |

## 8. Architectural Decision Matrix, Security, and Cost Controls

### Choosing Between Native BigQuery Tools, Managed MCP, and Toolbox

| Decision Factor | `BigQueryToolset` (`l03_2`) | Managed BigQuery MCP (`l05_3`) | `ToolboxToolset` (`l05_4`) |
| :--- | :--- | :--- | :--- |
| **SQL Authoring Freedom** | Exploratory ad-hoc SQL | Exploratory ad-hoc SQL | Strictly pre-reviewed `tools.yaml` SQL templates |
| **Server Hosting Needed** | None (in-process Python) | None (Google-hosted `googleapis.com/mcp`) | Self-hosted binary / Cloud Run Toolbox |
| **Primary Governance Layer** | `BigQueryToolConfig` (`WriteMode.BLOCKED`, byte cap) | `roles/mcp.toolUser` + IAM CEL `tool.isReadOnly == true` | DBA PR review on `tools.yaml` + `bound_params` |
| **Cross-Language Reuse** | Python ADK only | Any MCP `2026-07-28` host (Python/Go/TS/IDE) | Any MCP or Toolbox SDK client |

### Security and Cost Controls

1. **Zero Static API Keys:** Authenticate Managed MCP exclusively with short-lived ADC OAuth tokens and Cloud Run MCP exclusively with OIDC ID tokens minted inside `header_provider`.
2. **Server-Side IAM CEL (`tool.isReadOnly == true`):** Never trust client-side `tool_filter` alone for production read-only enforcement; attach `resource.service == "bigquery.googleapis.com" && tool.isReadOnly == true` to the `roles/mcp.toolUser` binding.
3. **Zero Unauthenticated Cloud Run Services:** Deploy custom remote MCP services in `l05_2` with `--no-allow-unauthenticated` and record them in `adk_lab.ledger` so `infra/teardown.py` deletes them cleanly after class.
4. **Schema Pruning Savings:** Restrict `tool_filter` to the 3–5 tools needed per agent so unused schemas neither confuse Gemini nor add unnecessary input token spend.

## 9. Self-Check Review Questions and Official References

**Q1.** Why does `l05_2` mint an OIDC **ID token** for Cloud Run remote MCP while `l05_3` mints an OAuth **access token** plus `x-goog-user-project` for `https://bigquery.googleapis.com/mcp`?

<details>
<summary>Worked Solution</summary>

Private Cloud Run IAM ingress validates an audience-scoped **OIDC ID token** (`id_token.fetch_id_token(Request(), cloud_run_url)`) proving caller identity to that specific service URL. Google Cloud Managed MCP endpoints (`*.googleapis.com/mcp`) are Google Cloud APIs that authorize **OAuth 2.0 access tokens** (`cloud-platform` scope) billed against the project specified in `x-goog-user-project`. Swapping them returns `HTTP 401` or `HTTP 403`.
</details>

**Q2.** On a 20-turn session where `tools/list` takes `160 ms` and `tools/call` takes `120 ms`, how many seconds does `tool_list_cache_ttl_seconds=300` save compared to uncached discovery?

<details>
<summary>Worked Solution</summary>

Uncached discovery makes `20` `tools/list` calls (`20 * 0.16 s = 3.20 s`). With a 300-second TTL, only turn 1 calls `tools/list` (`0.16 s`), skipping 19 redundant round-trips and saving **`3.04 seconds`** (`5.60 s -> 2.56 s`, a `54.3%` reduction in protocol overhead).
</details>

**Q3.** A developer sets `tool_filter=["execute_sql_readonly"]` on `McpToolset` for `https://bigquery.googleapis.com/mcp`. Why should security teams still attach an IAM CEL condition to `roles/mcp.toolUser`?

<details>
<summary>Worked Solution</summary>

`tool_filter` is a client-side convenience filter inside Python code. If a developer removes the filter or a compromised client calls `execute_sql` directly, only a server-side IAM binding conditioned on `resource.service == "bigquery.googleapis.com" && tool.isReadOnly == true` prevents write SQL from executing at Google's edge.
</details>

**Q4.** When should a team choose `ToolboxToolset` (`l05_4`) over `BigQueryToolset` (`l03_2`) or Managed BigQuery MCP (`l05_3`)?

<details>
<summary>Worked Solution</summary>

Choose `ToolboxToolset` when DBAs or compliance policies forbid letting an LLM author arbitrary SQL at runtime. `tools.yaml` restricts execution to code-reviewed parameterized SQL templates, and `bound_params` locks tenant/limit parameters from trusted caller code so prompt injection cannot alter query predicates.
</details>

**Q5.** Which MCP transport class is deprecated in ADK `2.15.0`, and what replaces it for remote servers?

<details>
<summary>Worked Solution</summary>

`SseConnectionParams` (legacy HTTP+SSE) is deprecated. Replace all remote MCP connections with **`StreamableHTTPConnectionParams`** (the GA `2026-07-28` MCP specification standard) alongside camelCase **`McpToolset`**.
</details>

### Official Documentation and Companion Curriculum Links

- **Official ADK, MCP & Google Cloud Docs:**
  - [ADK MCP Tools (McpToolset) Guide](https://adk.dev/tools-custom/mcp-tools/)
  - [ADK Advanced MCP Patterns](https://adk.dev/tools-custom/mcp-tools/advanced/)
  - [ADK Deploying MCP Servers](https://adk.dev/tools-custom/mcp-tools/deployment/)
  - [Hosting Remote MCP Servers on Cloud Run](https://docs.cloud.google.com/run/docs/host-mcp-servers)
  - [Google Cloud Managed MCP Servers Overview](https://docs.cloud.google.com/mcp/overview)
  - [Controlling Google Cloud MCP Access with IAM](https://docs.cloud.google.com/mcp/control-mcp-use-iam)
  - [Preventing Write Tool Use via MCP IAM Conditions](https://docs.cloud.google.com/mcp/prevent-read-write-tool-use)
  - [Using the Google Cloud Managed BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
  - [BigQuery Managed MCP Tool Reference](https://docs.cloud.google.com/bigquery/docs/reference/mcp)
  - [Using the Managed Service for Apache Spark MCP Server](https://docs.cloud.google.com/managed-spark/docs/guides/use-dataproc-mcp)
  - [ADK MCP Toolbox for Databases (ToolboxToolset)](https://adk.dev/integrations/mcp-toolbox-for-databases/)
  - [BigQuery Pre-Built Tools with MCP Toolbox](https://docs.cloud.google.com/bigquery/docs/pre-built-tools-with-mcp-toolbox)
  - [Model Context Protocol Specification (2026-07-28)](https://modelcontextprotocol.io/specification/2026-07-28)
  - [Model Context Protocol Architecture Specification](https://modelcontextprotocol.io/specification/2026-07-28/architecture)
- **Companion Workshop & Curriculum Links:**
  - [Architecture 05 — MCP Stdio, Cloud Run, and Managed MCP Topology](../architectures/05_mcp_stdio_cloud_run_and_managed_mcp_topology.md)
  - [Cheatsheet 05 — MCP Transports and Managed Endpoints](../cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md)
  - [Managed Spark and BigQuery MCP Servers (`apache-spark-ml` 07.3)](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md)
  - [ADK 2 Agentic Lakehouse ML Capstone (`apache-spark-ml` 07.4)](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.4_adk2_agentic_lakehouse_ml_capstone/README.md)
  - [Agents and Tool Use Curriculum](../../../learning/16-agents-and-tool-use/README.md)
