---
marp: true
theme: default
paginate: true
---

# Google ADK Advanced — Deck 01
## Durable Custom Agents & Enterprise Protocols (Modules M01–M02)

- **Stage 3 Scenario:** **TheLook Governed Data Agent** over `bigquery-public-data.thelook_ecommerce`
- **Runtime:** Python 3.12 · `uv` · `google-adk==2.15.0` · Vertex AI (`GOOGLE_CLOUD_LOCATION=global` for GA Gemini 3.x/4; `GOOGLE_CLOUD_REGION=us-central1` for regional GCP)
- **Author:** Eri Santos (`Apache-2.0`)
- **Companions:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Cheatsheet 01](../cheatsheets/01_app_runconfig_resumability_and_base_agent.md) | [Cheatsheet 02](../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md)

---

## Why Custom `BaseAgent` Cascades Beat Single-Model Wrappers (`l01_1`)

- Sending every query to `gemini-4-argon` wastes `7.2x` more spend on simple KPI lookups.
- Subclass `google.adk.agents.BaseAgent` (`_run_async_impl`) for deterministic routing without paying an extra LLM routing turn.
- **Worked `10,000`-Query Profile (`2,000` in / `500` out, `pricing.json` `2026-11-24`):**

| Strategy | Model Routing | Spend (`10k` Queries) | Delta vs. All-Argon |
| :--- | :--- | :---: | :---: |
| All-Argon | `100%` `gemini-4-argon` (`\$4.00/\$20.00`) | `\$180.00` | Baseline |
| All-Flash | `100%` `gemini-3.8-flash` (`\$0.75/\$3.75`) | `\$33.75` | `-81.3%` |
| **3-Tier Cascade** | `75%` Flash-Lite / `20%` Flash / `5%` Argon | **`\$25.13`** | **`-86.0%`** |

---

## Durable Resumability Across Container Restarts (`l01_2`)

- Cloud Run revisions scale to zero and roll over while waiting for slow jobs or human sign-offs.
- Wrap your root agent inside `App(..., resumability_config=ResumabilityConfig(is_resumable=True))`.
- Pair with a persistent `SessionService` (`VertexAiSessionService` `agentengine://` or DB) — `InMemorySessionService` loses checkpoints on restart.
- **ADK `2.15.0` Contracts:**
  - Attach all plugins on `App(plugins=[...])` — never deprecated `Runner(plugins=...)`.
  - Check terminal events with **`event.is_final_response()`** (method call, never bare attribute).
  - Never catch `BaseException` around `run_async` (would swallow `NodeInterruptedError`).

---

## Structured Payload HITL Approvals (`l01_3`)

- Boolean yes/no confirmation lacks audit provenance (who approved, which ticket, what scan cap).
- **Two-Turn Resumable Protocol:**
  1. **Turn 1:** Tool with `require_confirmation=True` emits `adk_request_confirmation` (`event.actions.requested_tool_confirmations`) and checkpoints session state.
  2. **Process Restart:** Fresh worker process rehydrates the session cleanly.
  3. **Turn 2:** Client submits `Part.from_function_response(name="adk_request_confirmation", response={"confirmed": True, "payload": {"approver": "finance_lead", "ticket_id": "FIN-418", "max_mb": 50}})`.
- Always validate the payload server-side and enforce BigQuery `maximum_bytes_billed >= 10 MB`.

---

## `OpenAPIToolset` for Cloud Run APIs: OIDC & SSRF Guard (`l02_1`)

- Turn existing internal OpenAPI 3.x REST microservices into typed ADK tools without writing brittle wrapper glue.
- **ADK `2.15.0` Security Defaults (`google.adk.tools.openapi_tool`):**
  - `allow_private_network_access=False` blocks loopback (`127.0.0.1`), RFC 1918, link-local metadata `169.254.169.254`, and `.internal`/`.local` against SSRF.
  - `header_provider: Callable[[ReadonlyContext], Dict[str, str]]` mints short-lived Google OIDC ID tokens scoped to the exact Cloud Run audience.
  - `tool_filter` whitelists read-only `operationId`s; `ssl_verify=True` enforces TLS validation.
- Enable `allow_private_network_access=True` strictly in controlled local loopback tests.

---

## Enterprise API Discovery: `APIHubToolset` & `ApiRegistry` Deprecation

- **Apigee API Hub (`APIHubToolset` — prose reference):**
  - Fetches governed enterprise OpenAPI specs dynamically via `apihub_resource_name` (`google.adk.tools.apihub_tool`) with the same `allow_private_network_access=False` SSRF guard.
- **Legacy `ApiRegistry` Deprecation (`CL-172` — prose reference only):**
  - `google.adk.integrations.api_registry.ApiRegistry` (`cloudapiregistry.googleapis.com`) is **deprecated in ADK `2.15.0`** and emits `DeprecationWarning`.
  - **Never import `ApiRegistry` in runnable code** — migrate every MCP and A2A lookup to `google.adk.integrations.agent_registry.AgentRegistry`.

---

## Exposing ADK Agents as MCP Servers: `to_mcp_server()` (`l02_2`)

- Expose curated TheLook analytics capabilities to external IDEs and MCP-compatible agent hosts.
- `to_mcp_server(agent, *, name=None, instructions=None, runner=None) -> FastMCP` (`google.adk.tools.mcp_tool`).
- **Two Production Reliability Fixes in ADK `2.15.0`:**
  1. Maintains 1 session per MCP client connection and automatically runs `_reap_orphaned_sessions()` on `InMemorySessionService` to prevent memory leaks.
  2. Keep `agent.py` purely declarative (`root_agent` only); run the `FastMCP` server in `server.py` / `demo.py` so `adk web` `NestedAgentLoader` never blocks at import time.

---

## A2A Server on Cloud Run: `to_a2a()` & `AgentCard` (`l02_3`)

- Publish an autonomous specialist agent as a standard **Agent2Agent (A2A)** Starlette ASGI service:
  ```python
  from google.adk.a2a.utils.agent_to_a2a import to_a2a
  app = to_a2a(thelook_margin_specialist, host="127.0.0.1", port=8001)
  ```
- Generate `/.well-known/agent-card.json` deterministically via `AgentCardBuilder` or CLI:
  ```bash
  uv run --directory workshops/google-adk-advanced adk generate_agent_card \
    --host 127.0.0.1 --port 8001 --create-file <lesson_dir>
  ```
- Deploy on Cloud Run with `--no-allow-unauthenticated`, keyless service account, `/health` readiness probe, and zero baked-in `.env` secret files.

---

## Consuming Remote Agents via `AgentRegistry` (`l02_4`)

```mermaid
flowchart LR
    ORCH["TheLook Orchestrator"] --> REG["AgentRegistry (v1)<br/>get_remote_a2a_agent()"]
    REG --> REM["RemoteA2aAgent<br/>(Cached AgentCard)"]
    REM -->|"A2A HTTP+JSON + OIDC"| SPEC["to_a2a Cloud Run Specialist<br/>/.well-known/agent-card.json"]
```

- Replace hardcoded remote URLs with `AgentRegistry(project_id, location).get_remote_a2a_agent(...)`.
- Cache resolved `AgentCard` bindings across turns to eliminate ~`95 ms` control-plane overhead per turn (`4.5 s` saved across a 50-turn session).

---

## Protocol Selection Matrix: OpenAPI vs. MCP vs. A2A

| Dimension | `OpenAPIToolset` | `to_mcp_server` (MCP) | `to_a2a` / `RemoteA2aAgent` (A2A) |
| :--- | :--- | :--- | :--- |
| **Target Abstraction** | Stateless REST API | Discrete tools, prompts, resources | Autonomous multi-turn specialist agent |
| **Typical p50 Overhead** | `~145 ms` (lowest) | `~210 ms` (JSON-RPC) | `~340 ms` (task lifecycle) |
| **Opaque Internal Memory** | No | No | Yes (encapsulated specialist state) |
| **Best Fit in TheLook** | Internal SKU / ERP REST lookup | Sharing KPI queries with IDEs | Delegating cross-team margin audits |

---

## Break-It Forensics & Cost Guardrails

- **Loop & Call Bounds (`L4`):** Set `RunConfig(max_llm_calls >= 20)` on multi-branch cascades and payload-resume flows.
- **Managed BigQuery MCP (`L3`):** Always instruct the model to pass `GOOGLE_CLOUD_PROJECT` as `projectId` (never `bigquery-public-data`).
- **Loopback Safety:** Bind local `adk web` and `uvicorn` servers strictly to `127.0.0.1` (never wildcard all-interface bindings) so Cloudtop VS Code Remote SSH forwards ports safely.
- **Trace Privacy:** Set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.env` by default.

---

## M01–M02 Lab Checkpoints & Transition to Context Engineering

- **Verify before moving to Deck 02 (M03–M04):**
  1. `l01_1`: Confirm Flash-Lite -> Flash -> Argon cascade routes cleanly (`86.0%` blended savings vs. all-Argon).
  2. `l01_2`–`l01_3`: Confirm checkpoint resumes across runner re-instantiation with structured approval payload.
  3. `l02_1`–`l02_4`: Confirm SSRF guard blocks loopback by default, `to_mcp_server` imports cleanly under `adk web`, and `RemoteA2aAgent` resolves the specialist card via `AgentRegistry`.
- **Up Next (Deck 02):** Context caching, **10:1 vs. 20:1 PT burndown**, `ToolCallIntegrityPlugin` HMAC, Sandboxes, PayGo tiers, Sessions, Memory Bank, RAG, Data Agents & Spanner.

*Copyright 2026 Eri Santos (`Apache-2.0`).*
