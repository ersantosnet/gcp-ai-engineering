# Lecture 02 — Enterprise Protocols: OpenAPI, MCP Server Hosting, and A2A Federation

- **Module Alignment:** `m02_protocols_openapi_mcp_a2a`
- **Lessons Covered:** `l02_1_openapi_toolset_for_cloud_run_apis`, `l02_2_expose_agent_as_mcp_server`, `l02_3_a2a_server_on_cloud_run`, `l02_4_a2a_client_via_agent_registry`
- **Google Cloud Services:** Cloud Run (IAM-authenticated REST, FastMCP, A2A ASGI), Google Cloud Agent Registry (`v1` GA), IAM OIDC ID Tokens, Apigee API Hub (`APIHubToolset`, conceptual prose reference)
- **Companion Navigation:** [Workshop README](../README.md) | [ADR 02](../architectures/02_openapi_mcp_server_and_a2a_federation_topology.md) | [Cheatsheet 02](../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md) | [Deck 01](../slides/01_durable_agents_and_enterprise_protocols_deck.md)

## 1. Engineering Problem & Production Stakes

As soon as an enterprise organization deploys more than one team's agent, monoliths collapse. Finance maintains an internal ERP margin REST API on Cloud Run, analytics engineers want to invoke TheLook KPI tools directly from their coding IDEs, and the Merchandising team runs an independent pricing-optimization agent with proprietary prompts and private tables they refuse to copy into your repository. Bridging those three integration shapes safely exposes three high-severity failure modes:

1. **SSRF & Credential Sprawl in REST Tooling:** Hand-written `requests.get(...)` tool wrappers frequently accept model-supplied hostnames or URLs without validating private IP ranges, enabling prompt-injected Server-Side Request Forgery (SSRF) against the Cloud Run metadata server (`169.254.169.254`) or internal RFC 1918 admin ports. Worse, engineers paste static bearer tokens into `.env` files instead of minting short-lived, audience-scoped Google OIDC ID tokens per request.
2. **Broken Server Lifecycle & Import-Time Hangs When Exposing Agents:** Legacy ADK examples commonly called `mcp_server.run()` or exposed non-runnable ASGI module attributes inside `agent.py`, which hung `adk web`'s `NestedAgentLoader` at discovery time, leaked unbounded in-memory sessions per disconnected MCP client, and returned `404` on `/.well-known/agent-card.json` in Cloud Run.
3. **Hardcoded Service URLs & Stale Discovery APIs:** Wiring `RemoteA2aAgent` to a hardcoded Cloud Run URL breaks every time a downstream team rotates regions, upgrades an API revision, or tightens OAuth scopes. Similarly, copying outdated examples that import `google.adk.integrations.api_registry.ApiRegistry` triggers ADK `2.15.0` deprecation warnings (`CL-172`) because service discovery has unified onto **Google Cloud Agent Registry (`AgentRegistry`)**.

Module 02 resolves all three failure modes with ADK `2.15.0`'s hardened protocol stack: `OpenAPIToolset` (plus conceptual `APIHubToolset` and legacy `ApiRegistry` migration notes), `to_mcp_server()`, `to_a2a()` + `AgentCardBuilder` + `adk generate_agent_card`, and Registry-resolved `RemoteA2aAgent`.

## 2. Core Mental Model & First Principles

Every enterprise agent integration maps cleanly onto one of three orthogonal protocol boundaries. Confusing them causes either unnecessary latency overhead or brittle tight coupling.

### Principle 1: OpenAPI vs. MCP vs. A2A — Choose the Right Boundary

- **OpenAPI (`OpenAPIToolset` / `APIHubToolset`) — Agent-to-Stateless-Service:** Use when the remote system is a deterministic HTTP REST API with an existing OpenAPI 3.x contract (such as an ERP inventory service or Cloud Run microservice). The *calling* agent holds all reasoning state; the remote service merely executes CRUD or compute endpoints.
- **Model Context Protocol (`to_mcp_server`) — Tool/Resource Provider to Any Host:** Use when you want to expose discrete, standardized tools, prompts, or resources to external MCP clients (developer IDEs, Gemini Enterprise hosts, or sibling agents) over JSON-RPC / Streamable HTTP. MCP standardizes *tool invocation and context supply* without exposing an autonomous multi-turn negotiation loop.
- **Agent2Agent (`to_a2a` + `RemoteA2aAgent`) — Agent-to-Autonomous-Agent:** Use when delegating an open-ended, multi-step goal to another team's agent whose internal prompts, tools, memory, and sub-agents must remain opaque behind a versioned **`AgentCard`** (`/.well-known/agent-card.json`). A2A defines task states (`submitted`, `working`, `input-required`, `completed`, `failed`), typed artifacts, and streaming updates over HTTP+JSON.

### Principle 2: Defense-by-Default Network & Identity Boundaries

ADK `2.15.0` treats every model-generated HTTP call as untrusted input:
- **`allow_private_network_access=False`:** Enabled by default on both `OpenAPIToolset` and `APIHubToolset`, blocking loopback (`127.0.0.1`, `::1`), RFC 1918 (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local metadata (`169.254.169.254`), and `.internal` / `.local` hostnames before any socket opens.
- **Dynamic Per-Request OIDC Auth (`header_provider`):** Instead of baking static credentials into specs or container environment variables, `header_provider(ctx: ReadonlyContext) -> dict[str, str]` mints a short-lived Google OIDC ID token scoped strictly to the target Cloud Run service audience and attaches correlation headers (`ctx.session.id`).
- **Separation of Declarative Agent from ASGI/FastMCP Server:** Keep `agent.py` strictly declarative (`root_agent` only, `<= 60` logical lines) so `adk web` and `AgentLoader` load every lesson cleanly; host `to_mcp_server()` and `to_a2a()` inside dedicated `server.py` or `demo.py` entry points.

### Principle 3: Control-Plane Discovery vs. Data-Plane Invocation

Calling `AgentRegistry` on every single turn adds needless control-plane round-trips. The production pattern resolves the target URN, `AgentCard`, and auth binding once on client startup (or TTL refresh), caches the resulting `RemoteA2aAgent` metadata in memory, and sends subsequent turns directly across the data plane to the Cloud Run A2A endpoint (or through Egress Agent Gateway in Module 05).

## 3. Intuition & One Worked Quantitative Example

### Operational Sizing Rule: Protocol Hop Overhead & Discovery Caching

Each protocol layer adds predictable serialization, auth-handshake, and orchestration latency on top of the underlying database query. For a 3-step TheLook revenue-and-fulfillment lookup executed $T$ times in an analyst session:

```python
def session_overhead_ms(turns: int, hop_p50_ms: float, lookup_ms: float, cached: bool) -> float:
    """Compute cumulative protocol + registry discovery latency over a multi-turn session."""
    discovery = lookup_ms + max(turns - 1, 0) * 3.0 if cached else turns * lookup_ms
    return turns * hop_p50_ms + discovery
```

For first-principles protocol semantics comparing MCP and A2A message framing, consult [`learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb`](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

### Worked Numerical Calculation (3-Step Lookup + 50-Turn Registry Caching)

Measure same-region (`us-central1`) Cloud Run reference timings for a TheLook query combining revenue, fulfillment SLA, and margin checks:

1. **Direct 3-Hop Transport Comparison (per single multi-step call):**
   - **`OpenAPIToolset` (Direct REST):** `p50 = 145 ms`, `p95 = 260 ms` per hop -> `3` sequential hops add **`435 ms` p50** (`780 ms` p95).
   - **`to_mcp_server` (FastMCP Streamable HTTP JSON-RPC):** `p50 = 210 ms`, `p95 = 385 ms` per hop -> `3` hops add **`630 ms` p50** (`1,155 ms` p95, `+44.8%` over direct REST due to JSON-RPC session framing and agent loop overhead).
   - **`to_a2a` + `RemoteA2aAgent` (A2A Task Lifecycle):** `p50 = 340 ms`, `p95 = 620 ms` per delegation -> if a single A2A specialist executes all 3 internal lookups inside one delegated task, you pay **`340 ms` p50** network delegation overhead once (instead of `3 x 340 = 1,020 ms`), demonstrating why **coarse-grained delegation** beats chatty fine-grained A2A calls!
2. **AgentRegistry Lookup Caching Across a `50`-Turn Multi-Agent Session:**
   - **Uncached discovery (`95 ms` per turn):** $50 \times 95\text{ ms} = \mathbf{4,750\text{ ms}}$ (`4.75 s`) wasted solely on repeated Registry + `AgentCard` lookups.
   - **Cached discovery (`95 ms` turn 1 + `3 ms` local cache check on turns `2..50`):** $95 + 49 \times 3 = \mathbf{242\text{ ms}}$ total (`0.24 s`).
   - **Net Control-Plane Reduction:** `4,750 - 242 = 4,508 ms` saved (**`94.9%` reduction** in discovery overhead).

This calculation directly drives two architectural rules: keep A2A delegations coarse-grained (one task per specialist domain, not one task per SQL row) and cache `AgentRegistry` / `AgentCard` resolutions across turns.

![Module 02: Enterprise Protocol Overhead and AgentRegistry Discovery Caching](../assets/02_protocol_latency_and_a2a_mcp_overhead.png)

## 4. ADK `2.15.0` Internals & API Surface

### 4.1 `OpenAPIToolset` (`google.adk.tools.openapi_tool`)

Constructor accepts keyword-only arguments:
- `spec_dict: dict | None`, `spec_str: str | None`, `spec_str_type: str = 'json'` (`'json'` or `'yaml'`).
- `auth_scheme`, `auth_credential`, `credential_key` — declarative OpenAPI security scheme bindings.
- `header_provider: Callable[[ReadonlyContext], Dict[str, str]] | None` — dynamic per-call header injector (ideal for Cloud Run OIDC ID tokens).
- `tool_filter`, `tool_name_prefix` — restrict exposed REST operations strictly to read-only `GET` endpoints (principle of least privilege).
- `ssl_verify: bool = True`, `httpx_client_factory`, `preserve_property_names: bool = False`.
- **`allow_private_network_access: bool = False`** — built-in ADK `2.15.0` SSRF guard blocking private IP ranges and metadata endpoints.

### 4.2 Enterprise Catalogs in Prose: `APIHubToolset` & Deprecated `ApiRegistry`

*(Important workshop rule: Both classes below are covered strictly in Lecture 02 and Cheatsheet 02 prose; runnable workshop scripts use `OpenAPIToolset` and `AgentRegistry` so Gate 6 never sees deprecation warnings.)*

1. **`APIHubToolset` (`google.adk.tools.apihub_tool`):** Connects directly to **Apigee API Hub** using keyword-only `apihub_resource_name: str` (`projects/{p}/locations/{l}/apis/{a}/versions/{v}/specs/{s}`), optional `access_token` / `service_account_json` / `apihub_client`, `lazy_load_spec: bool = False`, `tool_filter`, and the same `allow_private_network_access: bool = False` SSRF boundary. Choose `APIHubToolset` when your platform team already governs enterprise OpenAPI contracts in Apigee API Hub.
2. **`ApiRegistry` (`google.adk.integrations.api_registry`) — DEPRECATED in ADK `2.15.0` (`CL-172`):** Previously queried `cloudapiregistry.googleapis.com` / `cloudapiregistry.mtls.googleapis.com`. In ADK `2.15.0`, importing or instantiating `ApiRegistry` emits a `DeprecationWarning` directing immediate migration to **`google.adk.integrations.agent_registry.AgentRegistry`**. Never import `ApiRegistry` in new code or runnable workshop lessons.

### 4.3 `to_mcp_server()` (`google.adk.tools.mcp_tool`)

```python
to_mcp_server(
    agent: BaseAgent,
    *,
    name: str | None = None,
    instructions: str | None = None,
    runner: Runner | None = None,
) -> FastMCP
```

Internals verified in ADK `2.15.0`:
- Allocates one ADK session per connected MCP client session.
- Automatically invokes `_reap_orphaned_sessions()` when backed by `InMemorySessionService`, preventing unbounded memory growth from short-lived IDE/CLI MCP clients.
- Remember managed BigQuery MCP live rule (`L3`): whenever calling Google Cloud's managed BigQuery MCP server from an MCP client, always instruct the model to pass `GOOGLE_CLOUD_PROJECT` as `projectId` (never `bigquery-public-data`).

### 4.4 `to_a2a()`, `AgentCardBuilder`, `adk generate_agent_card`, and `RemoteA2aAgent`

| Symbol / CLI | Exact ADK `2.15.0` Path | Verified Signature & Contract |
| :--- | :--- | :--- |
| `to_a2a` | `google.adk.a2a.utils.agent_to_a2a` | `to_a2a(agent: BaseAgent \| Workflow, *, host='localhost', port=8000, protocol='http', rpc_path='', agent_card=None, push_config_store=None, task_store=None, runner=None, lifespan=None, agent_executor_factory=None) -> Starlette` |
| `AgentCardBuilder` | `google.adk.a2a.utils.agent_card_builder` | Derives a valid A2A `AgentCard` (name, version, URL, capabilities, skills, input/output modes) directly from an ADK agent tree |
| `adk generate_agent_card` | ADK `2.15.0` CLI | `adk generate_agent_card --host 127.0.0.1 --port 8001 --create-file <dir>` emits static `agent-card.json` ready for Cloud Run or Agent Registry `services/*` (`<= 10 KB`) |
| `RemoteA2aAgent` | `google.adk.a2a.agent` | Proxies an external A2A server as a drop-in ADK `sub_agent`; resolve via `AgentRegistry(project_id, location).get_remote_a2a_agent(...)` |

### 4.5 A2A Task State Machine & `AgentCard` JSON Anatomy

Unlike stateless REST endpoints, the open **Agent2Agent (A2A)** specification models every delegated goal as a tracked `Task` with explicit lifecycle states so callers can poll, stream SSE updates, or supply follow-up human inputs cleanly:

| A2A Task State | Meaning | Orchestrator Behavior |
| :--- | :--- | :--- |
| `submitted` | Server accepted the JSON-RPC / HTTP+JSON task payload | Track `task.id` and await status transitions |
| `working` | Remote specialist is actively invoking its private LLM and tools | Stream partial updates or maintain heartbeat |
| `input-required` | Specialist paused for clarification or HITL approval payload | Surface prompt upstream to caller and resume with same `task.id` |
| `completed` | Specialist produced final typed `Artifact` parts | Extract artifacts and fold into parent orchestrator synthesis |
| `failed` / `canceled` | Unrecoverable error or caller-initiated cancellation | Log structured error, avoid silent retry storms, apply fallback policy |

A valid `/.well-known/agent-card.json` emitted by `AgentCardBuilder` or `adk generate_agent_card --create-file` stays compact (strictly `<= 10 KB` so it registers cleanly inside Google Cloud Agent Registry `services/*`):

```json
{
  "name": "thelook_margin_specialist",
  "description": "Computes regional gross margin and markdown impact over thelook_ecommerce.",
  "url": "https://thelook-margin-a2a.run.app/",
  "version": "1.0.0",
  "capabilities": {
    "streaming": true,
    "pushNotifications": false
  },
  "defaultInputModes": ["text/plain"],
  "defaultOutputModes": ["text/plain", "application/json"],
  "skills": [
    {
      "id": "regional_margin_audit",
      "name": "Regional Margin Audit",
      "description": "Breaks down gross margin and return-adjusted revenue by region and category."
    }
  ]
}
```

## 5. Google Cloud Reference Architecture & Dataflow

All three protocols deploy cleanly onto **Cloud Run** (`GOOGLE_CLOUD_REGION=us-central1`) with `--no-allow-unauthenticated`, keyless runtime service account `adk-advanced-rt`, `/health` readiness probes (avoiding Cloud Run reserved platform health paths), and unified discovery in **Google Cloud Agent Registry (`v1`)**.

```mermaid
flowchart TD
    subgraph ClientTier["Orchestrator Service (Cloud Run / Agent Runtime, us-central1)"]
        ORCH["TheLook Stage 3 Orchestrator<br/>(ADK 2.15.0 App, Keyless SA)"]
        OAPI["OpenAPIToolset<br/>OIDC header_provider + SSRF Guard"]
        REMA2A["RemoteA2aAgent<br/>(Cached AgentCard)"]
    end

    subgraph ControlPlane["Google Cloud Control Plane"]
        REG["Agent Registry (v1)<br/>services/* -> agents/*, mcpServers/*, bindings/*"]
        IAM["IAM OIDC ID Tokens<br/>(roles/run.invoker, zero static keys)"]
    end

    subgraph CloudRunServices["Cloud Run Target Services (us-central1, --no-allow-unauthenticated)"]
        REST_SVC["TheLook ERP REST API<br/>(OpenAPI 3.1, /health)"]
        MCP_SVC["TheLook FastMCP Server<br/>(to_mcp_server, --functional-type=mcp-server)"]
        A2A_SVC["TheLook Margin A2A Specialist<br/>(to_a2a Starlette ASGI + /.well-known/agent-card.json)"]
    end

    IDE["External IDE / MCP Host"] -->|"Streamable HTTP + OIDC"| MCP_SVC
    ORCH --> OAPI
    OAPI -->|"HTTPS + OIDC"| REST_SVC
    ORCH --> REG
    REG --> REMA2A
    REMA2A -->|"A2A HTTP+JSON + OIDC"| A2A_SVC
    IAM -.-> OAPI
    IAM -.-> REMA2A
    MCP_SVC -.->|"Auto-Register"| REG
    A2A_SVC -.->|"agent-card.json <= 10 KB"| REG
```

### Registry-Resolved Multi-Protocol Invocation Sequence

```mermaid
sequenceDiagram
    participant Orch as TheLook Orchestrator
    participant OIDC as Google Metadata / OIDC Token Mint
    participant Rest as Cloud Run OpenAPI Service
    participant Reg as Agent Registry (v1)
    participant Spec as Cloud Run to_a2a Specialist

    Orch->>OIDC: Mint OIDC ID token for REST service audience
    OIDC-->>Orch: Short-lived signed JWT
    Orch->>Rest: GET /v1/skus/margins (OpenAPIToolset, allow_private_network_access=False)
    Rest-->>Orch: Structured JSON SKU costs
    Orch->>Reg: get_remote_a2a_agent("thelook-margin-specialist") (cached after Turn 1)
    Reg-->>Orch: Resolved endpoint + auth binding + AgentCard
    Orch->>Spec: POST A2A Task (HTTP+JSON + OIDC Bearer)
    Spec-->>Orch: Completed A2A Task Artifact with regional margin analysis
    Orch-->>Orch: Emit final response checked via event.is_final_response()
```

## 6. Annotated Production Code Walkthrough

### 6.1 Hardened `OpenAPIToolset` with OIDC `header_provider` (`l02_1`)

```python
from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.openapi_tool import OpenAPIToolset

THELOOK_OPENAPI_SPEC = """
{
  "openapi": "3.1.0",
  "info": {"title": "TheLook Margin API", "version": "1.0.0"},
  "servers": [{"url": "https://thelook-margin-api.run.app"}],
  "paths": {
    "/v1/categories/{category}/margin": {
      "get": {
        "operationId": "get_category_margin",
        "parameters": [{"name": "category", "in": "path", "required": true, "schema": {"type": "string"}}],
        "responses": {"200": {"description": "Aggregated category margin"}}
      }
    }
  }
}
"""


def oidc_header_provider(ctx: ReadonlyContext) -> dict[str, str]:
    """Mint audience-scoped OIDC bearer header dynamically per tool call."""
    token = mint_cloud_run_id_token("https://thelook-margin-api.run.app")
    return {
        "Authorization": f"Bearer {token}",
        "X-TheLook-Session": ctx.session.id,
    }


margin_rest_toolset = OpenAPIToolset(
    spec_str=THELOOK_OPENAPI_SPEC,
    spec_str_type="json",
    header_provider=oidc_header_provider,
    tool_filter=["get_category_margin"],
    allow_private_network_access=False,  # Production SSRF default
)
```

### 6.2 Clean `to_mcp_server` & `to_a2a` ASGI Entry Points (`l02_2`–`l02_4`)

Keep `agent.py` exporting `root_agent` only; create the server wrapper in `server.py` so `adk web` never blocks on import:

```python
# server.py — working ASGI / FastMCP entrypoints (never invoked inside agent.py!)
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.tools.mcp_tool import to_mcp_server

from .agent import root_agent

# FastMCP server for l02_2 (auto-reaps orphaned InMemory sessions)
mcp_server = to_mcp_server(
    root_agent,
    name="thelook_kpi_mcp",
    instructions="Read-only TheLook category KPI and margin tools.",
)

# Starlette ASGI application for l02_3 (launch via `adk api_server --a2a` or `uvicorn <pkg>.a2a_server:app`)
app = to_a2a(
    root_agent,
    host="127.0.0.1",
    port=8001,
    protocol="http",
)
```

```python
# l02_4 consumer — resolve remote A2A specialist dynamically via AgentRegistry
from google.adk.agents import LlmAgent
from google.adk.integrations.agent_registry import AgentRegistry


def build_federated_orchestrator(project_id: str, location: str = "us-central1") -> LlmAgent:
    registry = AgentRegistry(project_id=project_id, location=location)
    remote_specialist = registry.get_remote_a2a_agent(agent_name="thelook-margin-specialist")
    return LlmAgent(
        name="thelook_federated_orchestrator",
        model="gemini-3.8-flash",
        instruction="Delegate complex regional margin audits to the remote specialist.",
        sub_agents=[remote_specialist],
    )
```

```bash
# Generate /.well-known/agent-card.json and serve strictly on loopback during local dev
uv run --directory workshops/google-adk-advanced adk generate_agent_card \
  --host 127.0.0.1 --port 8001 --create-file \
  workshops/google-adk-advanced/m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run

uv run --directory workshops/google-adk-advanced uvicorn \
  m02_protocols_openapi_mcp_a2a.l02_3_a2a_server_on_cloud_run.server:app \
  --host 127.0.0.1 --port 8001
```

### 6.3 Production Cloud Run Packaging & `APIHubToolset` Prose Pattern

When packaging an A2A or FastMCP service for Cloud Run (`us-central1`), follow three strict security invariants verified across this repository:
1. **Never bake local `.env` files into Docker image layers** — inject runtime configuration via Cloud Run environment variables and Secret Manager mounts instead.
2. **Expose `/health` for readiness checks** instead of Cloud Run's reserved platform health paths.
3. **Require IAM authentication (`--no-allow-unauthenticated`)** paired with a keyless runtime service account (`adk-advanced-rt`) and register the service in Agent Registry (`--functional-type=mcp-server` for MCP services):

```dockerfile
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml ./
COPY m02_protocols_openapi_mcp_a2a/ ./m02_protocols_openapi_mcp_a2a/
RUN uv sync --no-dev
EXPOSE 8080
# Cloud Run injects $PORT; never bundle local .env files into the image
CMD ["uv", "run", "uvicorn", "m02_protocols_openapi_mcp_a2a.l02_3_a2a_server_on_cloud_run.server:app", "--port", "8080"]
```

```bash
# Deploy A2A ASGI specialist onto Cloud Run with keyless IAM & zero public ingress
gcloud run deploy thelook-margin-a2a \
  --source . \
  --region us-central1 \
  --no-allow-unauthenticated \
  --service-account "adk-advanced-rt@your-gcp-project-id.iam.gserviceaccount.com" \
  --set-env-vars "GOOGLE_GENAI_USE_ENTERPRISE=TRUE,GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_LOCATION=global,ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false"

# Deploy FastMCP agent server with automatic Agent Registry discovery registration
gcloud run deploy thelook-kpi-mcp \
  --source . \
  --region us-central1 \
  --functional-type=mcp-server \
  --no-allow-unauthenticated \
  --service-account "adk-advanced-rt@your-gcp-project-id.iam.gserviceaccount.com"
```

**Prose-Only Reference — Apigee API Hub (`APIHubToolset`) vs. Deprecated `ApiRegistry`:**
For teams whose OpenAPI specifications live centrally in **Apigee API Hub**, ADK `2.15.0` provides `APIHubToolset(apihub_resource_name="projects/{project}/locations/{loc}/apis/{api}/versions/{ver}/specs/{spec}", allow_private_network_access=False)` inside `google.adk.tools.apihub_tool`. By contrast, legacy `google.adk.integrations.api_registry.ApiRegistry` (`cloudapiregistry.googleapis.com`) is **deprecated in `2.15.0` (`CL-172`)** and must be replaced everywhere with `google.adk.integrations.agent_registry.AgentRegistry`.

### 6.4 Protocol Interoperability Testing Checklist

- **Test SSRF fail-closed behavior:** Confirm `OpenAPIToolset(..., allow_private_network_access=False)` rejects `http://169.254.169.254/computeMetadata/v1/` and private RFC 1918 endpoints in unit tests.
- **Test `AgentLoader` cleanliness:** Verify `adk web` discovers `l02_2` and `l02_3` cleanly without hanging or launching background sockets during Python module import.
- **Test `AgentCard` schema parity:** Validate that `/.well-known/agent-card.json` is valid JSON, under `10 KB`, and declares the exact skill IDs invoked by `RemoteA2aAgent`.
- **Test FastMCP session reaping:** Confirm `to_mcp_server()` allocates isolated per-connection sessions and invokes `_reap_orphaned_sessions()` cleanly when IDE clients disconnect unexpectedly.
- **Test OIDC audience enforcement:** Verify that `header_provider` mints a fresh ID token scoped strictly to the exact Cloud Run service URL rather than reusing a broad access token across untrusted hosts.

### 6.5 Comparing OIDC Token Flows Across Protocol Boundaries

| Caller -> Target Hop | Token Type Minted | Audience / Scope | Verified By |
| :--- | :--- | :--- | :--- |
| Orchestrator -> Cloud Run OpenAPI (`l02_1`) | Google OIDC ID Token (`header_provider`) | Target Cloud Run service URL | Cloud Run IAM (`roles/run.invoker`) |
| IDE / Host -> Cloud Run FastMCP (`l02_2`) | Google OIDC ID Token (`Bearer`) | FastMCP Cloud Run service URL | Cloud Run IAM + Agent Registry binding |
| Orchestrator -> Cloud Run A2A (`l02_3`–`l02_4`) | Google OIDC ID Token + optional SPIFFE mTLS (M05) | A2A specialist Cloud Run URL | Cloud Run IAM / Egress Agent Gateway |

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Failure Mode | Symptom Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **SSRF block on local test server (`l02_1` Break-It)** | `OpenAPIToolset` refuses `http://127.0.0.1:8081` | `allow_private_network_access=False` blocks loopback and private subnets by default | Set `allow_private_network_access=True` strictly in controlled local unit/mock tests; keep `False` in Cloud Run |
| **`adk web` hangs discovering `l02_2`** | Workshop web UI stalls during startup | Legacy `mcp_01_server` executed server startup inside `agent.py` | Keep `agent.py` declarative (`root_agent` only); construct `to_mcp_server()` in `server.py` / `demo.py` |
| **`AttributeError` launching A2A server (`l02_3`)** | Old command fails with missing ASGI app symbol | Legacy README referenced a nonexistent ASGI export | Export `app = to_a2a(root_agent, ...)` in `server.py` and run `uvicorn ...server:app --host 127.0.0.1 --port 8001` |
| **Deprecation gate fails on `ApiRegistry` (`CL-172`)** | `DeprecationWarning` referencing `cloudapiregistry.googleapis.com` | Imported legacy `google.adk.integrations.api_registry.ApiRegistry` | Migrate to `google.adk.integrations.agent_registry.AgentRegistry` |
| **Cloud Run health probe returns `404` / `503`** | Revision fails readiness check | Exposed a Cloud Run reserved platform health route or baked local env secrets into the image | Expose `/health` and inject runtime config via Secret Manager / Cloud Run env vars |
| **Managed BigQuery MCP returns `403` (`L3`)** | Remote MCP denies job creation | Model passed `bigquery-public-data` as `projectId` instead of user billing project | Instruct agent explicitly to pass `GOOGLE_CLOUD_PROJECT` as `projectId` |

## 8. Architectural Decision Matrix, Security & Cost Controls

### Protocol & Catalog Decision Matrix

| Integration Scenario | Recommended ADK `2.15.0` Solution | Key Security & Cost Control |
| :--- | :--- | :--- |
| **Internal REST API with standalone spec** | `OpenAPIToolset` + OIDC `header_provider` | `allow_private_network_access=False`, read-only `tool_filter` |
| **Enterprise APIs governed in Apigee** | `APIHubToolset` (`apihub_resource_name`) | Centralized spec versioning + SSRF protection (prose reference) |
| **Expose agent tools to IDEs / MCP hosts** | `to_mcp_server()` on Cloud Run (`--functional-type=mcp-server`) | `--no-allow-unauthenticated`, automatic `_reap_orphaned_sessions()` |
| **Delegate autonomous work across teams** | `to_a2a()` + `AgentRegistry.get_remote_a2a_agent()` | Coarse-grained tasks, cached `AgentCard`, IAM `roles/run.invoker` |

### Security & Operational Guardrails

- **Zero unauthenticated public endpoints:** Deploy Cloud Run MCP and A2A services with `--no-allow-unauthenticated` and grant `roles/run.invoker` exclusively to caller identities (upgraded to SPIFFE `AGENT_IDENTITY` + Egress Agent Gateway in Module 05).
- **Loopback local binding:** Always pass `--host 127.0.0.1` in local development commands so Cloudtop VS Code Remote SSH forwards ports cleanly without exposing network interfaces.
- **Registry card size ceiling:** Keep generated `agent-card.json` and `toolspec.json` payloads under Agent Registry's `10 KB` `services/*` limit by exposing focused, domain-specific skills rather than sprawling mega-schemas.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Review Questions

1. **Coarse vs. Fine-Grained A2A Latency:** A coordinator needs 3 related metrics (gross margin, return rate, and markdown impact) from the Merchandising team. Using the Section 3 timings (`OpenAPI p50 = 145 ms`, `A2A p50 = 340 ms`), compare making 3 separate A2A task calls vs. 1 coarse-grained A2A task vs. 3 direct OpenAPI calls.

<details>
<summary>Worked Solution</summary>

- **3 separate A2A calls:** `3 x 340 ms = 1,020 ms` p50 network delegation overhead (worst).
- **3 direct OpenAPI calls:** `3 x 145 ms = 435 ms` p50 (best if metrics come from a stateless REST endpoint with no specialist reasoning needed).
- **1 coarse-grained A2A task:** `340 ms` p50 network overhead once, letting the remote specialist gather all three metrics internally and synthesize one artifact — `3x` faster than chatty A2A calls and cleanly encapsulated across team boundaries.

</details>

2. **SSRF Protection:** Why does `OpenAPIToolset` reject `http://127.0.0.1:8080/orders` out of the box in ADK `2.15.0`, and how should you handle local testing without weakening production security?

<details>
<summary>Worked Solution</summary>

ADK `2.15.0` defaults `allow_private_network_access=False` to block SSRF attacks targeting loopback interfaces, RFC 1918 networks, and the `169.254.169.254` cloud metadata server. For local mock tests, pass `allow_private_network_access=True` strictly via test dependency injection or local fixture builders — never hardcode `True` inside production `agent.py`.

</details>

3. **Legacy Discovery Migration:** You inherit an agent importing `from google.adk.integrations.api_registry import ApiRegistry`. What happens on ADK `2.15.0`, and what is the exact replacement?

<details>
<summary>Worked Solution</summary>

ADK `2.15.0` emits a `DeprecationWarning` (`CL-172`) because `ApiRegistry` (`cloudapiregistry.googleapis.com`) is deprecated. Replace it with `from google.adk.integrations.agent_registry import AgentRegistry`, calling `registry.get_mcp_toolset(...)` and `registry.get_remote_a2a_agent(...)`.

</details>

4. **MCP Server Hygiene:** Why did legacy `mcp_01_server` break `adk web`, and how does ADK `2.15.0`'s `to_mcp_server()` protect against long-running server memory leaks?

<details>
<summary>Worked Solution</summary>

Legacy `mcp_01_server` executed server setup/blocking code during `agent.py` import, hanging `NestedAgentLoader`. Keeping `agent.py` declarative (`root_agent` only) and creating `to_mcp_server(root_agent)` inside `server.py` eliminates the import hang. At runtime, `to_mcp_server()` allocates one session per MCP connection and invokes `_reap_orphaned_sessions()` for `InMemorySessionService` so disconnected clients do not leak RAM indefinitely.

</details>

### Official References & Go Deeper

- [ADK OpenAPI Toolset Guide](https://adk.dev/tools-custom/openapi-tools/)
- [ADK Apigee API Hub Integration](https://adk.dev/integrations/apigee-api-hub/)
- [ADK API Registry Integration (Legacy)](https://adk.dev/integrations/api-registry/)
- [ADK Expose Agent as MCP Server](https://adk.dev/tools-custom/mcp-tools/agent-as-server/)
- [ADK Agent2Agent (A2A) Overview](https://adk.dev/a2a/)
- [ADK A2A Quickstart: Exposing an Agent](https://adk.dev/a2a/quickstart-exposing/)
- [ADK A2A Quickstart: Consuming a Remote Agent](https://adk.dev/a2a/quickstart-consuming/)
- [A2A Protocol Specification (Latest)](https://a2a-protocol.org/latest/specification)
- [A2A and MCP Protocol Comparison](https://a2a-protocol.org/latest/topics/a2a-and-mcp)
- [Cloud Run: Deploy A2A Agents](https://docs.cloud.google.com/run/docs/deploy-a2a-agents)
- **First-Principles Learning Track:** [`learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb`](../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- **Standalone Reference App:** [`demos/adk-langchain-a2a/README.md`](../../../demos/adk-langchain-a2a/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
