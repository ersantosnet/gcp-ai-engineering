# Cheatsheet 02 — Enterprise Protocol Matrix: OpenAPI, API Hub, MCP Server, and A2A

- **Module Alignment:** `m02_protocols_openapi_mcp_a2a` (`l02_1`–`l02_4`)
- **Companions:** [Lecture 02](../lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md) | [ADR 02](../architectures/02_openapi_mcp_server_and_a2a_federation_topology.md) | [Cheatsheets Index](./README.md)

## 1. Six-Protocol Decision Matrix (ADK `2.15.0`)

| Surface | Exact ADK `2.15.0` Import | Status | Direction | When to Choose It |
| :--- | :--- | :---: | :---: | :--- |
| **`OpenAPIToolset`** | `google.adk.tools.openapi_tool` | **GA** | Client -> REST | Consuming internal Cloud Run / enterprise REST APIs from an OpenAPI 3.x spec with OIDC `header_provider` |
| **`APIHubToolset`** | `google.adk.tools.apihub_tool` | **GA** *(Prose only here)* | Client -> Apigee Hub | Fetching versioned enterprise OpenAPI specs dynamically by `apihub_resource_name` from Apigee API Hub |
| **`ApiRegistry`** | `google.adk.integrations.api_registry` | **Deprecated (`CL-172`)** *(Prose only)* | Legacy Discovery | Emits `DeprecationWarning` in `2.15.0` (`cloudapiregistry.googleapis.com`); **never import in new code — migrate to `AgentRegistry`** |
| **`to_mcp_server`** | `google.adk.tools.mcp_tool` | **GA** | Agent -> MCP Server | Exposing an ADK agent's capabilities as a `FastMCP` Streamable HTTP tool server for IDEs or external MCP clients |
| **`to_a2a` + `AgentCardBuilder`** | `google.adk.a2a.utils.agent_to_a2a` / `agent_card_builder` | **GA** | Agent -> A2A Server | Publishing an autonomous multi-turn ADK specialist as a Starlette ASGI service with `/.well-known/agent-card.json` |
| **`RemoteA2aAgent` + `AgentRegistry`** | `google.adk.a2a.agent` / `google.adk.integrations.agent_registry` | **GA** | Client -> A2A Server | Consuming remote specialists across teams/frameworks using Registry-resolved endpoints instead of hardcoded URLs |

## 2. `OpenAPIToolset` & `APIHubToolset` Security Reference

`OpenAPIToolset` accepts keyword-only parameters and hardens SSRF by default in ADK `2.15.0`:

| Parameter | Type / Default | Security & Usage Notes |
| :--- | :--- | :--- |
| `spec_dict` / `spec_str` | `dict \| None` / `str \| None` | Supply parsed OpenAPI 3.x dict or JSON/YAML string (`spec_str_type='json' \| 'yaml'`) |
| `header_provider` | `Callable[[ReadonlyContext], Dict[str, str]] \| None` | Mint short-lived Google OIDC ID tokens per request for IAM-protected Cloud Run APIs |
| `allow_private_network_access` | `bool = False` | **SSRF Guard:** Blocks loopback (`127.0.0.1`), RFC 1918 private nets, link-local `169.254.169.254`, and `.internal`/`.local` unless set `True` in controlled local tests |
| `ssl_verify` | `bool = True` | Never set `False` in production; keep TLS certificate verification active |
| `tool_filter` / `tool_name_prefix` | `ToolPredicate \| list[str] \| None` / `str \| None` | Whitelist only read-only `operationId`s (e.g., `["get_revenue_summary"]`) and prefix tool names cleanly |
| `preserve_property_names` | `bool = False` | Set `True` when upstream REST APIs require exact `camelCase` JSON keys instead of snake_case conversion |
| `apihub_resource_name` *(APIHubToolset)* | `str` (required on `APIHubToolset`) | Apigee API Hub spec resource name (`projects/{p}/locations/{l}/apis/{a}/versions/{v}/specs/{s}`); supports `lazy_load_spec=False` |

```python
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.openapi_tool import OpenAPIToolset

def cloud_run_oidc_headers(ctx: ReadonlyContext) -> dict[str, str]:
    token = fetch_oidc_id_token(target_audience="https://thelook-kpi-api.run.app")
    return {"Authorization": f"Bearer {token}", "X-Correlation-Id": ctx.session.id}

kpi_rest_toolset = OpenAPIToolset(
    spec_str=openapi_spec_json,
    spec_str_type="json",
    header_provider=cloud_run_oidc_headers,
    tool_filter=["get_category_margins"],
    allow_private_network_access=False,
)
```

## 3. Legacy `ApiRegistry` -> `AgentRegistry` Migration (`CL-172`, Prose Only)

In ADK `2.15.0`, `google.adk.integrations.api_registry.ApiRegistry` (`cloudapiregistry.googleapis.com` / `cloudapiregistry.mtls.googleapis.com`) emits a `DeprecationWarning`. Replace every discovery call with `google.adk.integrations.agent_registry.AgentRegistry`:

| Legacy Deprecated Pattern (Do Not Run) | Modern ADK `2.15.0` Pattern |
| :--- | :--- |
| `from google.adk.integrations.api_registry import ApiRegistry` | `from google.adk.integrations.agent_registry import AgentRegistry` |
| `ApiRegistry(api_registry_project_id=...)` | `AgentRegistry(project_id=project_id, location="us-central1")` |
| `api_reg.get_toolset(mcp_server_name=...)` | `registry.get_mcp_toolset(mcp_server_name=...)` |
| Hardcoded remote A2A URL in `RemoteA2aAgent(agent_card=...)` | `registry.get_remote_a2a_agent(agent_name=...)` |

## 4. `to_mcp_server()` FastMCP Hosting Recipe (`l02_2`)

```python
from google.adk.tools.mcp_tool import to_mcp_server

# Keep agent.py exporting root_agent only; build FastMCP server in server.py / demo.py
mcp_app = to_mcp_server(
    thelook_specialist_agent,
    name="thelook_kpi_mcp_server",
    instructions="Read-only TheLook category and margin analytics.",
)
# ADK maintains 1 session per MCP connection and invokes _reap_orphaned_sessions()
# automatically when backed by InMemorySessionService.
```

## 5. `to_a2a()`, `AgentCardBuilder`, and Cloud Run Recipes (`l02_3`–`l02_4`)

```python
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
from google.adk.a2a.utils.agent_to_a2a import to_a2a

# Working Starlette ASGI entrypoint (launch via `adk api_server --a2a` or `uvicorn <pkg>.a2a_server:app`)
app = to_a2a(
    thelook_margin_specialist,
    host="127.0.0.1",
    port=8001,
    protocol="http",
)
```

```bash
# 1. Generate static /.well-known/agent-card.json for Cloud Run or Registry registration
uv run --directory workshops/google-adk-advanced adk generate_agent_card \
  --host 127.0.0.1 --port 8001 --create-file \
  workshops/google-adk-advanced/m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run

# 2. Run locally bound strictly to loopback (auto-forwarded by Cloudtop VS Code)
uv run --directory workshops/google-adk-advanced uvicorn \
  m02_protocols_openapi_mcp_a2a.l02_3_a2a_server_on_cloud_run.server:app \
  --host 127.0.0.1 --port 8001

# 3. Deploy A2A ASGI container on Cloud Run (keyless IAM, /health readiness probe)
gcloud run deploy thelook-margin-a2a \
  --region us-central1 --no-allow-unauthenticated \
  --service-account "adk-advanced-rt@your-gcp-project-id.iam.gserviceaccount.com"
```

## 6. Protocol Hygiene Checklist

- **Managed BigQuery MCP (`L3`):** Always instruct the model to pass `GOOGLE_CLOUD_PROJECT` as `projectId` (never `bigquery-public-data`) when calling Google Cloud's managed BigQuery MCP endpoint.
- **Registry lookup caching:** Cache resolved `RemoteA2aAgent` cards across multi-turn sessions to avoid repeating ~`95 ms` control-plane discovery hops per turn.
- **Loopback & health probes:** Bind local servers strictly to `127.0.0.1` (never wildcard interfaces) and expose `/health` (avoiding Cloud Run reserved platform health paths).

### Registry-Resolved `RemoteA2aAgent` & `AgentCardBuilder` Recipe (`l02_4`)

```python
from google.adk.a2a.agent import RemoteA2aAgent
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
from google.adk.integrations.agent_registry import AgentRegistry

# Build a typed AgentCard for Cloud Run specialist publication
card = AgentCardBuilder(
    agent=thelook_margin_specialist,
    rpc_url="https://thelook-margin-a2a.run.app/",
).build()

# Consume dynamically through Agent Registry (preferred over static URLs)
registry = AgentRegistry(project_id=project_id, location="us-central1")
remote_margin: RemoteA2aAgent = registry.get_remote_a2a_agent(
    agent_name="thelook-margin-specialist",
)
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
