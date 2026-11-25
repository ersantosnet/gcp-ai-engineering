# ADR 02 — Enterprise Protocols: OpenAPI, MCP Server Hosting, and A2A Federation

- **Module Alignment:** `m02_protocols_openapi_mcp_a2a` (`l02_1_openapi_toolset_for_cloud_run_apis`, `l02_2_expose_agent_as_mcp_server`, `l02_3_a2a_server_on_cloud_run`, `l02_4_a2a_client_via_agent_registry`)
- **Companions:** [Lecture 02](../lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md) | [Cheatsheet 02](../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md) | [Deck 01](../slides/01_durable_agents_and_enterprise_protocols_deck.md)

## 1. Architectural Context and Scope

Production agents rarely operate inside a single monolith. They invoke existing internal REST microservices, expose curated capabilities to external IDEs and agent hosts over Model Context Protocol (MCP), and delegate autonomous multi-turn sub-tasks across organizational boundaries via the **Agent2Agent (A2A)** protocol. Module 02 establishes the three enterprise interoperability bridges for **TheLook**:

1. **REST consumption (`l02_1`):** `OpenAPIToolset` parses OpenAPI 3.x specs for Cloud Run services, injects short-lived Google OIDC ID tokens via `header_provider`, and enforces SSRF protection (`allow_private_network_access=False` by default in ADK `2.15.0`). For enterprise REST catalogs, **Apigee API Hub** (`APIHubToolset`) is documented conceptually alongside the ADK `2.15.0` deprecation of `ApiRegistry` in favor of `AgentRegistry`.
2. **MCP server hosting (`l02_2`):** `to_mcp_server(agent)` wraps an ADK agent inside a `FastMCP` Streamable HTTP server with per-connection session tracking and automatic `_reap_orphaned_sessions()` cleanup.
3. **A2A server and registry-resolved federation (`l02_3`–`l02_4`):** `to_a2a(agent)` exposes a standards-compliant Starlette ASGI application plus `/.well-known/agent-card.json` (built with `AgentCardBuilder` or `adk generate_agent_card --create-file`) on Cloud Run, while upstream orchestrators resolve and call specialists dynamically via `AgentRegistry.get_remote_a2a_agent()` -> `RemoteA2aAgent`.

## 2. Primary System Topology

```mermaid
flowchart LR
    ORCH["TheLook Orchestrator<br/>(ADK 2.15.0 App)"]

    subgraph REST["1. REST Interoperability (l02_1)"]
        OAPI["OpenAPIToolset<br/>header_provider (OIDC ID Token)<br/>allow_private_network_access=False"]
        APIHUB["Conceptual: APIHubToolset<br/>(Migrate legacy ApiRegistry -> AgentRegistry)"]
        CR_API["Cloud Run Internal REST API<br/>(IAM Authenticated)"]
    end

    subgraph MCP["2. Expose Agent as MCP Server (l02_2)"]
        MCP_HOST["External MCP Client<br/>(IDE / Remote Agent)"]
        FASTMCP["to_mcp_server(agent) -> FastMCP<br/>Streamable HTTP + _reap_orphaned_sessions()"]
    end

    subgraph A2A["3. A2A Federation & Registry (l02_3 - l02_4)"]
        REG["Google Cloud Agent Registry (v1)<br/>services/* -> agents/* + bindings/*"]
        REM["RemoteA2aAgent<br/>(AgentRegistry.get_remote_a2a_agent)"]
        A2A_SRV["to_a2a(specialist) Starlette ASGI<br/>/.well-known/agent-card.json on Cloud Run"]
    end

    ORCH --> OAPI
    OAPI --> CR_API
    APIHUB -.-> OAPI
    MCP_HOST --> FASTMCP
    ORCH --> REG
    REG --> REM
    REM -->|"A2A HTTP+JSON Task"| A2A_SRV
```

## 3. Runtime Control and Data Sequence

```mermaid
sequenceDiagram
    participant Orch as TheLook Orchestrator
    participant Reg as Agent Registry (v1)
    participant Card as A2A Specialist (/.well-known/agent-card.json)
    participant Exec as to_a2a Starlette ASGI (Cloud Run)
    participant BQ as BigQuery (thelook_ecommerce)

    Orch->>Reg: Resolve target specialist URN & auth binding
    Reg-->>Orch: Endpoint URL + AgentCard metadata (cached after turn 1)
    Orch->>Card: GET /.well-known/agent-card.json (verify skills & auth)
    Card-->>Orch: Signed AgentCard JSON (skills, input/output modes)
    Orch->>Exec: POST A2A Task (JSON-RPC / HTTP+JSON + OIDC Bearer Token)
    Exec->>BQ: Specialist executes bounded TheLook revenue query
    BQ-->>Exec: Aggregated KPI rows
    Exec-->>Orch: A2A Task Artifact + completed status
    Orch-->>Orch: Synthesize multi-specialist report via event.is_final_response()
```

## 4. Component, IAM, and Service Contract Table

| Component | ADK `2.15.0` Symbol / CLI | Key Parameters & Operational Contract |
| :--- | :--- | :--- |
| **OpenAPI Client** | `OpenAPIToolset` (`google.adk.tools.openapi_tool`) | Keyword-only `spec_dict` / `spec_str`, `header_provider: Callable[[ReadonlyContext], Dict[str, str]]`, `ssl_verify=True`, `allow_private_network_access=False` (SSRF guard blocking loopback, RFC 1918, metadata IP, `.internal`/`.local`) |
| **API Hub (Prose Only)** | `APIHubToolset` (`google.adk.tools.apihub_tool`) | Fetches OpenAPI specs by `apihub_resource_name` from Apigee API Hub (`allow_private_network_access=False`); preferred for governed REST catalogs |
| **Legacy API Registry (Prose Only)** | `ApiRegistry` (`google.adk.integrations.api_registry`) | **Deprecated in ADK `2.15.0` (`CL-172`):** emits `DeprecationWarning`; migrate all discovery to `google.adk.integrations.agent_registry.AgentRegistry` |
| **MCP Server Exposure** | `to_mcp_server` (`google.adk.tools.mcp_tool`) | `to_mcp_server(agent, *, name=None, instructions=None, runner=None) -> FastMCP`; 1 session per MCP connection + `_reap_orphaned_sessions()` prevents memory leaks; never run server code at `agent.py` import time so `adk web` stays clean |
| **A2A Server & Card** | `to_a2a` (`google.adk.a2a.utils.agent_to_a2a`), `AgentCardBuilder`, `adk generate_agent_card` | Returns a Starlette ASGI app (`uvicorn module:app --host 127.0.0.1 --port 8000` locally; Cloud Run `$PORT` in production); generate static cards via `adk generate_agent_card --host 127.0.0.1 --port 8000 --create-file` |
| **A2A Consumer** | `RemoteA2aAgent` (`google.adk.a2a.agent`) + `AgentRegistry` (`google.adk.integrations.agent_registry`) | Prefer `AgentRegistry(project_id, location).get_remote_a2a_agent(...)` over hardcoded service URLs; cache resolved cards across turns to eliminate ~95 ms/turn lookup overhead |

## 5. Trade-Offs and Anti-Patterns

| Protocol | Use When | Avoid When |
| :--- | :--- | :--- |
| **`OpenAPIToolset`** | Target is a deterministic, stateless REST microservice with an existing OpenAPI 3.x specification | Target needs multi-turn autonomous reasoning or streaming task state |
| **MCP (`to_mcp_server`)** | Exposing discrete tools, prompts, or resources to IDEs or agent hosts over JSON-RPC / Streamable HTTP | Delegating open-ended agent-to-agent negotiations with independent memory |
| **A2A (`to_a2a` + `RemoteA2aAgent`)** | Delegating complex, multi-step tasks across teams, runtimes, or frameworks with opaque internal prompts/tools | Wrapping a trivial CRUD lookup (adds ~195 ms p50 serialization overhead vs. OpenAPI) |

**Prohibited Anti-Patterns:**
- Importing `ApiRegistry` in runnable workshop code (triggers `DeprecationWarning` and fails Gate 6).
- Binding local ASGI servers to wildcard all-interface host flags in README commands or exposing Cloud Run's reserved platform health probe paths (use `127.0.0.1` locally and `/health`).
- Launching `to_mcp_server().run()` at top-level import inside `agent.py`, which hangs `adk web` `NestedAgentLoader`.

## 6. Security, Org-Policy, and Cost Guardrails

- **SSRF boundary:** Keep `allow_private_network_access=False` on `OpenAPIToolset` and `APIHubToolset` in production so prompt-injected URLs cannot probe `169.254.169.254` metadata endpoints or private VPC backends. Enable `True` exclusively in controlled local loopback tests.
- **Keyless Cloud Run authentication:** Mint short-lived OIDC ID tokens scoped to the exact Cloud Run service audience inside `header_provider`; never embed static API keys or service account JSON files in container images.
- **Discovery caching & egress governance:** Cache `AgentCard` lookups across multi-turn sessions (saving ~`4.5 s` cumulative latency over a 50-turn session) and route cross-service A2A/MCP calls through Agent Registry bindings and Egress Agent Gateway (ADR 05).

### Canonical ADK `2.15.0` Protocol Wiring Pattern

```python
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.integrations.agent_registry import AgentRegistry
from google.adk.tools.mcp_tool import to_mcp_server
from google.adk.tools.openapi_tool import OpenAPIToolset

# 1. OpenAPI client with OIDC header provider and SSRF guard enabled by default
rest_tools = OpenAPIToolset(
    spec_str=openapi_json,
    header_provider=lambda ctx: {"Authorization": f"Bearer {mint_id_token(audience)}"},
    allow_private_network_access=False,
)

# 2. Expose specialist as Streamable HTTP MCP server or A2A ASGI service
mcp_server = to_mcp_server(specialist_agent, name="thelook_kpi_mcp")
a2a_asgi_app = to_a2a(specialist_agent, host="127.0.0.1", port=8001)

# 3. Resolve remote specialist dynamically through Agent Registry (replaces deprecated ApiRegistry)
registry = AgentRegistry(project_id=project_id, location="us-central1")
remote_specialist = registry.get_remote_a2a_agent(agent_name="thelook-margin-specialist")
```

### Protocol Failure Modes and Diagnostics

| Symptom | Root Cause | Remediation |
| :--- | :--- | :--- |
| `ValueError` / SSRF rejection on local mock REST URL | `OpenAPIToolset` defaults `allow_private_network_access=False` | Set `True` strictly in local unit/mock tests; keep `False` in Cloud Run |
| `DeprecationWarning` referencing `cloudapiregistry` | Imported deprecated `ApiRegistry` (`CL-172`) | Migrate to `google.adk.integrations.agent_registry.AgentRegistry` |
| `adk web` hangs scanning `l02_2` | Top-level `mcp_server.run()` called inside `agent.py` | Keep `agent.py` declarative (`root_agent` only); launch `to_mcp_server` inside `server.py` / `demo.py` |
| `404` on `/.well-known/agent-card.json` | Missing card generation or wrong ASGI entrypoint | Run `adk generate_agent_card --host 127.0.0.1 --port 8001 --create-file` and serve `to_a2a()` |

## 7. Official Documentation References

- [ADK OpenAPI Toolset Guide](https://adk.dev/tools-custom/openapi-tools/)
- [ADK Apigee API Hub Integration](https://adk.dev/integrations/apigee-api-hub/)
- [ADK API Registry Integration (Legacy)](https://adk.dev/integrations/api-registry/)
- [ADK Expose Agent as MCP Server](https://adk.dev/tools-custom/mcp-tools/agent-as-server/)
- [ADK Agent2Agent (A2A) Overview](https://adk.dev/a2a/)
- [A2A Protocol Specification (Latest)](https://a2a-protocol.org/latest/specification)
- [A2A and MCP Protocol Comparison](https://a2a-protocol.org/latest/topics/a2a-and-mcp)
- [Cloud Run: Deploy A2A Agents](https://docs.cloud.google.com/run/docs/deploy-a2a-agents)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
