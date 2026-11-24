# Architecture 05 — MCP Stdio, Cloud Run, and Google Cloud Managed MCP Topology

> [Architectures Index](./README.md) | [Workshop README](../README.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Lecture 05](../lectures/05_model_context_protocol_and_managed_mcp.md) | [Cheatsheet 05](../cheatsheets/05_mcp_transports_and_managed_mcp_endpoints.md)

## 1. Architectural Context and Design Mandate

Module 05 (`m05_model_context_protocol`, Lessons `l05_1`–`l05_4`) standardizes how ADK `2.15.0` agents connect to external tool ecosystems via the **Model Context Protocol (`2026-07-28` specification)**—moving progressively from local developer subprocesses to self-hosted Cloud Run services, Google-hosted Managed Remote MCP servers, and DBA-governed MCP Toolbox SQL templates.

Five non-negotiable architectural principles define Module 05:
1. **CamelCase `McpToolset` & Streamable HTTP Standard:** Always import `McpToolset` (never deprecated `MCPToolset`) and standardize remote transports on `StreamableHTTPConnectionParams` (marking legacy `SseConnectionParams` explicitly deprecated).
2. **Zero API Keys on Managed GCP MCP:** Authenticate to `*.googleapis.com/mcp` exclusively via short-lived OAuth Bearer tokens (`Authorization: Bearer ...`) and `x-goog-user-project` injected per turn through `header_provider`.
3. **Defense-in-Depth IAM + Client Filtering:** Pair client-side `tool_filter=[...]` with server-side `roles/mcp.toolUser` IAM bindings conditioned on `tool.isReadOnly == true` so prompt injection or client misconfiguration cannot execute write SQL.
4. **Discovery Caching (`tool_list_cache_ttl_seconds`):** Cache `tools/list` metadata (e.g., `300s`) to eliminate repeated discovery RPC round-trips across multi-turn sessions.
5. **Parameterized SQL via `ToolboxToolset`:** Offer MCP Toolbox for Databases (`l05_4`) whenever enterprise security policies forbid arbitrary LLM-generated SQL.

## 2. Primary System Topology

```mermaid
flowchart TB
    HOST["ADK Host: TheLook Analyst LlmAgent<br/>(gemini-3.8-flash)"]

    subgraph P1["Pattern 1: Local Subprocess (l05_1)"]
        M1["McpToolset (StdioConnectionParams)"]
        S1["Local FastMCP Python Subprocess<br/>(Zero Network Ports)"]
        M1 -->|"JSON-RPC 2.0 over stdio"| S1
    end

    subgraph P2["Pattern 2: Remote Custom MCP (l05_2)"]
        M2["McpToolset (StreamableHTTPConnectionParams)<br/>+ OIDC ID-Token header_provider"]
        S2["Cloud Run FastMCP Service<br/>(IAM Authenticated / Local 127.0.0.1:8081)"]
        M2 -->|"Streamable HTTP + OIDC Bearer"| S2
    end

    subgraph P3["Pattern 3: Google Cloud Managed MCP (l05_3)"]
        M3["McpToolset (StreamableHTTPConnectionParams)<br/>+ OAuth header_provider + tool_filter + TTL=300s"]
        IAM["Google Cloud IAM Policy Gate<br/>roles/mcp.toolUser + tool.isReadOnly == true"]
        BQ_MCP["https://bigquery.googleapis.com/mcp<br/>(Catalog: dataplex, spanner, dataproc, vectorsearch)"]
        M3 -->|"Bearer OAuth + x-goog-user-project"| IAM --> BQ_MCP
    end

    subgraph P4["Pattern 4: Parameterized Database Tools (l05_4)"]
        TB["ToolboxToolset<br/>(toolset_name + bound_params)"]
        TBS["MCP Toolbox for Databases<br/>(Reviewed tools.yaml Templates)"]
        TB -->|"HTTP Bound Queries"| TBS
    end

    HOST --> M1
    HOST --> M2
    HOST --> M3
    HOST --> TB
```

## 3. Execution and Control-Plane Sequence

```mermaid
sequenceDiagram
    participant Agent as TheLook LlmAgent
    participant MCP as McpToolset (Cache TTL=300s)
    participant Auth as header_provider (ADC OAuth)
    participant IAM as Cloud IAM (roles/mcp.toolUser + CEL)
    participant BQ as bigquery.googleapis.com/mcp

    Note over Agent,BQ: Turn 1 - Tool Discovery (Cached for 300s)
    Agent->>MCP: get_tools(readonly_context)
    MCP->>Auth: compute headers (Bearer token + x-goog-user-project)
    Auth-->>MCP: Fresh OAuth headers
    MCP->>IAM: POST /mcp JSON-RPC tools/list
    IAM->>BQ: Forward authorized principal
    BQ-->>MCP: 9 BigQuery MCP tool schemas
    MCP->>MCP: Apply tool_filter (keep 3 read-only tools) & store cache

    Note over Agent,BQ: Turns 2..20 - Cached Execution (0 Extra tools/list Calls)
    Agent->>MCP: invoke execute_sql_readonly(query)
    MCP->>Auth: refresh OAuth headers if expired
    MCP->>IAM: POST /mcp JSON-RPC tools/call (execute_sql_readonly)
    IAM->>IAM: Evaluate roles/mcp.toolUser & tool.isReadOnly == true
    IAM->>BQ: Execute read-only SQL on thelook_ecommerce
    BQ-->>Agent: Grounded JSON query rows
```

## 4. Service-to-Module and Component Contract Matrix

| Pattern | ADK Class & Transport | Authentication Mechanism | Discovery / Safety Controls | Lesson |
| :--- | :--- | :--- | :--- | :---: |
| **Local FastMCP** | `McpToolset` + `StdioConnectionParams` | OS process boundary (local user) | No open socket; deterministic TheLook fixtures (zero external weather APIs) | `l05_1` |
| **Cloud Run FastMCP** | `McpToolset` + `StreamableHTTPConnectionParams` | Cloud Run OIDC ID token (`id_token.fetch_id_token`) | `header_provider`, `MCP_HTTP_URL` port `8081` local separation from `adk web` `:8000` | `l05_2` |
| **Managed BigQuery MCP** | `McpToolset` + `StreamableHTTPConnectionParams` | OAuth Bearer + `x-goog-user-project` (never API keys) | `roles/mcp.toolUser`, IAM CEL `tool.isReadOnly == true`, `tool_filter`, `tool_list_cache_ttl_seconds=300` | `l05_3` |
| **MCP Toolbox** | `ToolboxToolset` | `auth_token_getters` + server ADC | `tools.yaml` reviewed SQL templates + tamper-proof `bound_params` | `l05_4` |

### Google Cloud Managed MCP Ecosystem Scope (`l05_3` Catalog)

- **GA Endpoints:** `bigquery.googleapis.com/mcp`, `dataplex.googleapis.com/mcp` (Knowledge Catalog), `spanner.googleapis.com/mcp`, `dataproc.googleapis.com/mcp` (Managed Spark—see [Spark MCP Lab](../../apache-spark-ml/07_enterprise_mlops_and_agentic_spark/07.3_managed_spark_and_bigquery_mcp_servers/README.md)), `run.googleapis.com/mcp`, `storage.googleapis.com/storage/mcp`, `logging` / `monitoring` / `cloudtrace` / `iam` / `sqladmin` / `compute` / `container`.
- **Preview Endpoints:** `vectorsearch.googleapis.com/mcp` (Agent Retrieval) and `discoveryengine.googleapis.com/mcp` (Agent Search).

## 5. Architectural Trade-Offs and Anti-Patterns

- **Trade-Off — Managed BigQuery MCP vs. `BigQueryToolset` vs. `ToolboxToolset`:**
  - Use **`BigQueryToolset`** (`l03_2`) for in-process Python integration with `BigQueryToolConfig` byte caps.
  - Use **Managed BigQuery MCP** (`l05_3`) for cross-language MCP standardization and centralized IAM CEL `tool.isReadOnly` governance without hosting a server.
  - Use **`ToolboxToolset`** (`l05_4`) when DBAs require strict pre-approved parameterized SQL queries instead of model-generated SQL.
- **Trade-Off — Streamable HTTP vs. Legacy SSE:** Streamable HTTP (`2026-07-28` spec) supports stateless load balancing behind Cloud Run and unified single-endpoint request/response streaming; `SseConnectionParams` is deprecated because dual-endpoint persistent SSE streams complicate autoscaling and auth refresh.
- **Anti-Pattern 1 — Uncached `tools/list` (`TTL = 0`):** Re-fetching tool schemas on every turn adds `~3.0s` of wasted RPC latency over a 20-turn analyst conversation; always set `tool_list_cache_ttl_seconds=300`.
- **Anti-Pattern 2 — Sending OAuth Access Tokens to Cloud Run:** Cloud Run IAM requires an **OIDC ID token** scoped to the Cloud Run service URL audience, whereas `*.googleapis.com/mcp` requires an **OAuth access token** plus `x-goog-user-project`.
- **Anti-Pattern 3 — Exposing Unfiltered MCP Tool Lists:** Passing 15+ unused MCP tools into every Gemini prompt inflates input token spend and degrades tool-selection precision; always narrow via `tool_filter`.

## 6. Security, Org-Policy, and Cost Guardrails

- **IAM CEL Enforcement:** Bind `roles/mcp.toolUser` with `resource.service == "bigquery.googleapis.com" && tool.isReadOnly == true` so write tools (`execute_sql`) are blocked at Google's edge even if client code changes.
- **Cloud Run Private Ingress:** Deploy custom MCP services with `--no-allow-unauthenticated` and verify callers hold `roles/run.invoker`.
- **Port Hygiene in Development:** Bind local Streamable HTTP MCP test servers to `127.0.0.1:8081` (`MCP_HTTP_URL`, never `0.0.0.0` and never colliding with `adk web` on `:8000`).
- **Ledger Cleanup:** Any Cloud Run service deployed in `l05_2` is recorded in `.adk_lab_state.json` and removed cleanly by `infra/teardown.py`.

## 7. Reference Managed MCP Auth Contract and Verification Criteria

The production `l05_3` configuration enforces dual-layer read-only governance—client-side `tool_filter` paired with server-side IAM CEL:

```python
import os
import google.auth
from google.auth.transport.requests import Request
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

def managed_mcp_headers(_ctx) -> dict[str, str]:
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    if not creds.valid:
        creds.refresh(Request())
    return {
        "Authorization": f"Bearer {creds.token}",
        "x-goog-user-project": os.environ["GOOGLE_CLOUD_PROJECT"],
    }

managed_bigquery_mcp = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://bigquery.googleapis.com/mcp",
        timeout=30.0,
    ),
    header_provider=managed_mcp_headers,
    tool_filter=["list_table_ids", "get_table_info", "execute_sql_readonly"],
    tool_list_cache_ttl_seconds=300,
)
```

Server-side IAM policy binding restricting `roles/mcp.toolUser` to read-only BigQuery MCP calls:

```cel
resource.service == "bigquery.googleapis.com" && tool.isReadOnly == true
```

### Module 05 Acceptance Assertions

- `l05_1` communicates over local Stdio FastMCP with zero external unauthenticated weather calls and clean subprocess teardown.
- `l05_2` binds local Streamable HTTP test servers to `127.0.0.1:8081` (`MCP_HTTP_URL`, avoiding `adk web` `:8000` clash), injects Cloud Run OIDC ID tokens via `header_provider`, and marks `SseConnectionParams` deprecated.
- `l05_3` authenticates to `https://bigquery.googleapis.com/mcp` via OAuth Bearer + `x-goog-user-project` (never API keys), requires `roles/mcp.toolUser`, and caches `tools/list`.
- `l05_4` demonstrates `ToolboxToolset` with parameterized `tools.yaml` queries and `bound_params`.

## 8. Official Documentation References

- [ADK MCP Tools (McpToolset) Guide](https://adk.dev/tools-custom/mcp-tools/)
- [ADK Advanced MCP Patterns](https://adk.dev/tools-custom/mcp-tools/advanced/)
- [Hosting Remote MCP Servers on Cloud Run](https://docs.cloud.google.com/run/docs/host-mcp-servers)
- [Google Cloud Managed MCP Servers Overview](https://docs.cloud.google.com/mcp/overview)
- [Controlling Google Cloud MCP Access with IAM](https://docs.cloud.google.com/mcp/control-mcp-use-iam)
- [Preventing Write Tool Use via MCP IAM Conditions](https://docs.cloud.google.com/mcp/prevent-read-write-tool-use)
- [Using the Google Cloud Managed BigQuery MCP Server](https://docs.cloud.google.com/bigquery/docs/use-bigquery-mcp)
- [ADK MCP Toolbox for Databases (ToolboxToolset)](https://adk.dev/integrations/mcp-toolbox-for-databases/)
- [Model Context Protocol Specification (2026-07-28)](https://modelcontextprotocol.io/specification/2026-07-28)
