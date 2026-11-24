# Lesson `l05_2`: Remote MCP on Cloud Run (Streamable HTTP)

> **Estimated time:** 25 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI, Cloud Run

## Why This Matters

Stdio MCP servers live inside the same container as the agent and cannot scale independently or share tools across teams. Older remote MCP tutorials split into two conflicting patterns—legacy HTTP+SSE (`SseConnectionParams`, now **deprecated** under MCP `2026-07-28`) and unauthenticated Streamable HTTP servers bound to port `:8000` (colliding directly with `adk web`).

This consolidated lesson standardizes on GA **Streamable HTTP (`StreamableHTTPConnectionParams`)**, resolves the `:8000` port clash by binding local servers to **`127.0.0.1:8081/mcp`**, and authenticates remote Cloud Run endpoints with an OIDC ID-token **`header_provider`**.

## Learning Objectives

1. Host a FastMCP server over GA **Streamable HTTP** (`transport="streamable-http"`) bound locally to `127.0.0.1:8081/mcp` (and Cloud Run `PORT` when deployed).
2. Connect an ADK 2.15 agent via `McpToolset(connection_params=StreamableHTTPConnectionParams(...), header_provider=...)`.
3. Attach Google Cloud OIDC ID tokens (`google.oauth2.id_token.fetch_id_token`) automatically for HTTPS Cloud Run services while forwarding `X-ADK-Session-Id` (`readonly_context.session.id`) on local loopback.
4. Explain why legacy HTTP+SSE (`SseConnectionParams`) is deprecated and kept strictly for legacy migration.

## Intuition First

- **What it does:** Streamable HTTP replaces dual-endpoint SSE (`/sse` + `/messages`) with a single stateless-friendly `/mcp` HTTP endpoint that works cleanly behind Cloud Run load balancers and IAM ingress authentication.
- **Why you care:** Deploying your MCP server on Cloud Run with `--no-allow-unauthenticated` and granting `roles/run.invoker` solely to the agent service account enforces zero-trust identity between agent and tool server without static API keys.
- **Knob to turn:** Pass `header_provider=cloud_run_id_token_headers` to `McpToolset` so ADK fetches fresh short-lived OIDC ID tokens per session instead of hard-coding expiring bearer headers in `StreamableHTTPConnectionParams(headers=...)`.
- **Python intuition:**
  ```python
  # illustrative
  # Local loopback binds 127.0.0.1:8081/mcp (never :8000, reserved for adk web)
  params = StreamableHTTPConnectionParams(url="http://127.0.0.1:8081/mcp", timeout=15.0)
  ```
- **Worked example:** On Cloud Run (scale-to-zero `min_instances=0`), a light Streamable HTTP MCP server handling 1,000 KPI tool calls per month (150 ms each on 1 vCPU / 512 MiB) fits well within Cloud Run's monthly free tier (\$0.00 compute), while `tool_list_cache_ttl_seconds=300` prevents redundant `tools/list` round-trips across multi-turn chats.
- **Go deeper:** Review remote protocol transports in [MCP and A2A](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

## Architecture

```mermaid
flowchart LR
    A["thelook_cloud_run_mcp_analyst<br/>(McpToolset + StreamableHTTP)"] --> HP["header_provider<br/>(OIDC ID Token for HTTPS<br/>or X-ADK-Session-Id locally)"]
    HP --> CR["FastMCP Streamable HTTP Server<br/>127.0.0.1:8081/mcp or Cloud Run HTTPS"]
    CR --> T["get_regional_revenue_summary<br/>(TheLook Regional KPIs)"]
    W["adk web<br/>127.0.0.1:8000"] -.->|"Port isolated<br/>(zero :8000 clash)"| A
```

### Transport Decision Matrix (`2026-07-28` Spec)

| Transport | ADK 2.15 Class | Status | Recommended Use |
| :--- | :--- | :---: | :--- |
| **Stdio** | `StdioConnectionParams` | **GA** | Local developer tools and CLI subprocesses (`l05_1`) |
| **Streamable HTTP** | `StreamableHTTPConnectionParams` | **GA** | Remote Cloud Run MCP servers and Google Cloud Managed MCP (`l05_2`, `l05_3`) |
| **Legacy SSE** | `SseConnectionParams` | **Deprecated** | Legacy migration only; replace `/sse` with `/mcp` |

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_model_context_protocol/l05_1_local_mcp_stdio/agent.py
+++ m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/agent.py
@@ -1,35 +1,44 @@
-"""TheLook analyst connected to a local FastMCP stdio server via camelCase McpToolset."""
+"""TheLook analyst connecting to a Streamable HTTP MCP server with Cloud Run ID-token auth."""
 
 from __future__ import annotations
 
 import os
-import sys
-from pathlib import Path
 
 from google.adk.agents import LlmAgent
-from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
-from mcp import StdioServerParameters
+from google.adk.agents.readonly_context import ReadonlyContext
+from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-SERVER_SCRIPT = Path(__file__).resolve().parent / "server.py"
+MCP_HTTP_URL = os.getenv("MCP_HTTP_URL", "http://127.0.0.1:8081/mcp")
+
+
+def cloud_run_id_token_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
+    """Attach an OIDC ID token for HTTPS Cloud Run endpoints or a session header locally."""
+    if MCP_HTTP_URL.startswith("https://"):
+        from google.auth.transport.requests import Request
+        from google.oauth2 import id_token
+
+        audience = MCP_HTTP_URL.removesuffix("/mcp")
+        token = id_token.fetch_id_token(Request(), audience)
+        return {"Authorization": f"Bearer {token}"}
+    return {"X-ADK-Session-Id": readonly_context.session.id}
+
 
 toolset = McpToolset(
-    connection_params=StdioConnectionParams(
-        server_params=StdioServerParameters(
-            command=sys.executable,
-            args=["-B", str(SERVER_SCRIPT)],
-        ),
+    connection_params=StreamableHTTPConnectionParams(
+        url=MCP_HTTP_URL,
         timeout=15.0,
-    )
+    ),
+    header_provider=cloud_run_id_token_headers,
 )
 
 root_agent = LlmAgent(
-    name="thelook_stdio_mcp_analyst",
+    name="thelook_cloud_run_mcp_analyst",
     model=DEFAULT_MODEL,
-    description="TheLook analyst querying local catalog benchmarks over MCP stdio.",
+    description="TheLook analyst calling a remote Streamable HTTP MCP endpoint.",
     instruction=(
-        "You are the TheLook catalog benchmark analyst connected to a local FastMCP "
-        "stdio server. Call `list_thelook_categories` or `get_category_benchmark` to "
-        "retrieve exact margin targets and return-rate SLAs before replying."
+        "You are the TheLook regional KPI analyst connected over Streamable HTTP MCP.\n"
+        "Call the remote MCP tool to retrieve regional revenue summaries and report "
+        "completed order volume and top categories clearly."
     ),
     tools=[toolset],
```
<!-- adk-lesson-diff:end -->

- Switches `McpToolset` from local `StdioConnectionParams` (`l05_1`) to GA `StreamableHTTPConnectionParams` targeting `MCP_HTTP_URL` (`http://127.0.0.1:8081/mcp` locally or a deployed Cloud Run URL).
- Adds `cloud_run_id_token_headers(readonly_context)` as `McpToolset.header_provider`, minting OIDC ID tokens for HTTPS Cloud Run endpoints and propagating `readonly_context.session.id` on loopback.

## Code Walkthrough

`server.py` binds to `127.0.0.1:8081` by default (honoring Cloud Run's `PORT` environment variable in production) and serves Streamable HTTP on `/mcp`:

```python
mcp = FastMCP(
    "TheLook Remote KPI MCP",
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("PORT", "8081")),
)


@mcp.tool()
def get_regional_revenue_summary(country: str) -> dict[str, object]:
    """Return completed TheLook order volume and top category revenue for a country."""
    cleaned = country.strip()
    for name, payload in REGIONAL_SUMMARIES.items():
        if name.lower() == cleaned.lower():
            return dict(payload)
    return {
        "error": f"Unknown region: {country!r}",
        "supported_countries": sorted(REGIONAL_SUMMARIES),
    }
```

`agent.py` wires dynamic authentication headers through `header_provider`:

```python
MCP_HTTP_URL = os.getenv("MCP_HTTP_URL", "http://127.0.0.1:8081/mcp")


def cloud_run_id_token_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
    """Attach an OIDC ID token for HTTPS Cloud Run endpoints or a session header locally."""
    if MCP_HTTP_URL.startswith("https://"):
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token

        audience = MCP_HTTP_URL.removesuffix("/mcp")
        token = id_token.fetch_id_token(Request(), audience)
        return {"Authorization": f"Bearer {token}"}
    return {"X-ADK-Session-Id": readonly_context.session.id}


toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=MCP_HTTP_URL,
        timeout=15.0,
    ),
    header_provider=cloud_run_id_token_headers,
)
```

In `--offline` mode, `adk_lab.offline.patch_agent_models` automatically swaps remote HTTP `McpToolset` instances to `_offline_remote_mcp_stub` while `demo.py` also verifies `server.py` directly and tests `cloud_run_id_token_headers` against a real `ReadonlyContext`.

## Run It

```bash
# Terminal 1 (optional local live test): start Streamable HTTP MCP server on 127.0.0.1:8081/mcp
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/server.py

# Terminal 2 (live default against local 127.0.0.1:8081/mcp or HTTPS Cloud Run MCP_HTTP_URL)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/demo.py

# Deterministic offline CI mode (zero network calls)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/demo.py --offline

# Interactive ADK Web UI (loopback :8000, zero port conflict with :8081)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) validates that `MCP_HTTP_URL` never binds port `:8000` (which collides with `adk web`) and never exposes unauthenticated `0.0.0.0` listeners. On Cloud Run, always deploy with `--no-allow-unauthenticated` and grant `roles/run.invoker` to the runtime service account.

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` caps Vertex AI turns (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output).
- **Cloud cleanup:** Local runs create zero cloud resources. If you optionally deploy `server.py` to Cloud Run, delete the service with `gcloud run services delete <service-name> --region us-central1` or record it in `adk_lab.ledger` for `infra/teardown.py`.

## Exercise

Open `exercise.py` and implement `build_cloud_run_mcp_toolset(service_url)` enforcing `/mcp` Streamable HTTP paths, rejecting `:8000` port collisions, and attaching an OIDC `header_provider`.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l05_1`: Local MCP over Stdio](../l05_1_local_mcp_stdio/README.md)
- **Next:** [Lesson `l05_3`: Google Cloud Managed MCP (BigQuery)](../l05_3_google_cloud_managed_mcp/README.md)
- **Module Home:** [Module 05 — Model Context Protocol (MCP)](../README.md)

## Official Documentation

- [ADK Deploying MCP Servers](https://adk.dev/tools-custom/mcp-tools/deployment/)
- [ADK Advanced MCP Patterns](https://adk.dev/tools-custom/mcp-tools/advanced/)
- [Hosting Remote MCP Servers on Cloud Run](https://docs.cloud.google.com/run/docs/host-mcp-servers)
- [Model Context Protocol Specification (2026-07-28)](https://modelcontextprotocol.io/specification/2026-07-28)

## Go Deeper

- [MCP and A2A Notebook](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [Scale on GCP ADK and Agent Runtime Notebook](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- **See Also:** [ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
