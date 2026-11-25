# Module 02: Enterprise Protocols — OpenAPI, MCP Server, and A2A (`m02_protocols_openapi_mcp_a2a`)

> **Track:** Google ADK Advanced (Stage 3 — TheLook Governed Data Agent) | **Estimated time:** 2 h 15 min | **Lessons:** 4 (`l02_1`–`l02_4`) | **Google Cloud services:** Cloud Run, Agent Registry, Vertex AI

## Overview

Module 02 connects the Stage 3 **TheLook governed data agent** to enterprise services and peer agents across three open protocols supported natively in ADK `2.15`: **OpenAPI 3.x REST** (`OpenAPIToolset`), **Model Context Protocol (MCP)** server hosting (`to_mcp_server`), and **Agent2Agent (A2A)** service exposure and discovery (`to_a2a`, `RemoteA2aAgent`, and Google Cloud **Agent Registry**).

Every lesson eliminates common production integration hazards: snake_case `operationId` alignment, per-request OIDC ID-token injection via `header_provider`, ADK `2.15`'s built-in SSRF private-network guard (`allow_private_network_access=False`), package-clean `agent.py` -> `server.py` module direction so `adk web` `NestedAgentLoader` loads cleanly, working Starlette ASGI `server:app` entry points, and lazy `AgentRegistry` resolution that never calls ADC at import time.

## Module Progression

```mermaid
flowchart LR
    L1["l02_1<br/>OpenAPIToolset + OIDC<br/>& SSRF Guard"] --> L2["l02_2<br/>Expose ADK Agent<br/>as MCP Server"]
    L2 --> L3["l02_3<br/>Expose ADK Agent<br/>as A2A Server"]
    L3 --> L4["l02_4<br/>A2A Client via<br/>Agent Registry"]
```

## Lesson Map

| Lesson | Concept Focus | Primary ADK `2.15` APIs | Google Cloud Services | Stage | Live Smoke |
| :--- | :--- | :--- | :--- | :---: | :---: |
| [`l02_1_openapi_toolset_for_cloud_run_apis`](l02_1_openapi_toolset_for_cloud_run_apis/README.md) | Private Cloud Run REST APIs with OIDC `header_provider` and SSRF protection | `OpenAPIToolset`, `ReadonlyContext`, `allow_private_network_access=False` | Cloud Run, Vertex AI | GA | Optional |
| [`l02_2_expose_agent_as_mcp_server`](l02_2_expose_agent_as_mcp_server/README.md) | Host an ADK agent as an MCP server over stdio or Streamable HTTP | `to_mcp_server`, `FastMCP`, session reaping | Cloud Run, Vertex AI | GA | Optional |
| [`l02_3_a2a_server_on_cloud_run`](l02_3_a2a_server_on_cloud_run/README.md) | Serve an A2A Starlette ASGI microservice with `AgentCard` discovery | `to_a2a`, `adk generate_agent_card --create-file`, `server:app` | Cloud Run, Vertex AI | GA | Optional |
| [`l02_4_a2a_client_via_agent_registry`](l02_4_a2a_client_via_agent_registry/README.md) | Dynamically resolve remote A2A specialists through Google Cloud Agent Registry | `RemoteA2aAgent`, `AgentRegistry.get_remote_a2a_agent` | Agent Registry, Vertex AI | GA | Optional |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [Lecture 02 — Enterprise Protocols: OpenAPI, MCP Server Hosting & A2A Federation](../lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md)
- **Architecture Decision Record:** [Architecture 02 — OpenAPI, MCP Server, and A2A Federation Topology](../architectures/02_openapi_mcp_server_and_a2a_federation_topology.md)
- **Quick Reference Cheatsheet:** [Cheatsheet 02 — Protocol Matrix: OpenAPI, MCP, and A2A](../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md)
- **Instructor Slide Deck:** [Deck 01 — Durable Agents and Enterprise Protocols](../slides/01_durable_agents_and_enterprise_protocols_deck.md)

## Key Intuitions and Production Guardrails

| Protocol / API | Operational Rule | Why It Matters in Production |
| :--- | :--- | :--- |
| **`OpenAPIToolset` (`l02_1`)** | Use snake_case `operationId`s (`get_thelook_product`) and keep `allow_private_network_access=False`. | Eliminates camelCase-vs-snake_case tool name mismatches and blocks SSRF calls against GCE metadata (`169.254.169.254`), loopback, and RFC1918 ranges. |
| **API Governance (`l02_1`)** | Use `APIHubToolset` for Apigee API Hub catalogs and `AgentRegistry` for unified agent/MCP discovery; treat `ApiRegistry` as deprecated in ADK `2.15`. | Avoids `DeprecationWarning` noise and standardizes enterprise discovery on `AgentRegistry` (`v1`). |
| **`to_mcp_server` (`l02_2`)** | Keep `agent.py` self-contained and import `root_agent` inside `server.py` (never `from server import ...` in `agent.py`). | Prevents `ModuleNotFoundError` under `adk web` `NestedAgentLoader` while exposing a clean FastMCP server on `127.0.0.1` or Cloud Run (`--functional-type=mcp-server`). |
| **`to_a2a` ASGI (`l02_3`)** | Export module-level `app = to_a2a(...)` in `server.py` and serve `server:app` on `127.0.0.1:8001` locally (never `agent:a2a_app`). | Gives `uvicorn` and Cloud Run a real Starlette ASGI callable that serves `/.well-known/agent-card.json` and JSON-RPC cleanly. |
| **Lazy `AgentRegistry` (`l02_4`)** | Construct `AgentRegistry(project_id, location)` inside a runtime helper—never at module top level in `agent.py`. | `AgentRegistry.__init__()` connects via ADC immediately; keeping it lazy allows offline `AgentLoader` imports without cloud credentials. |

## Quickstart Commands

```bash
# Run Module 02 lessons deterministically offline (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/demo.py --offline
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/demo.py --offline
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/demo.py --offline
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/demo.py --offline

# Launch the l02_3 A2A ASGI server locally on loopback (127.0.0.1:8001)
uv run --directory workshops/google-adk-advanced uvicorn m02_protocols_openapi_mcp_a2a.l02_3_a2a_server_on_cloud_run.server:app --host 127.0.0.1 --port 8001

# Inspect all Module 02 agents in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Protocol Selection Matrix

| Integration Need | Choose | Key Transport & Auth Pattern |
| :--- | :--- | :--- |
| Call an existing internal REST microservice on Cloud Run | `OpenAPIToolset` (`l02_1`) | HTTPS + per-request OIDC ID token in `header_provider` + SSRF guard |
| Expose an ADK specialist to MCP-native IDEs or agent clients | `to_mcp_server` (`l02_2`) | `stdio` locally or Streamable HTTP on Cloud Run (`--functional-type=mcp-server`) |
| Expose an autonomous specialist to peer A2A orchestrators | `to_a2a` (`l02_3`) | Starlette ASGI `server:app`, `/.well-known/agent-card.json`, JSON-RPC |
| Consume remote A2A specialists without hardcoded host URLs | `RemoteA2aAgent` + `AgentRegistry` (`l02_4`) | Registry URN lookup (`projects/<id>/locations/<loc>/agents/<name>`) |

## Common Pitfalls and Remediation

- **camelCase `operationId`s in OpenAPI specs (`l02_1`):** ADK `2.15` normalizes OpenAPI operation identifiers to snake_case when generating tool declarations. Define snake_case `operationId`s (`get_thelook_product`, `check_fulfillment_stock`) directly in `openapi_spec.json` so instructions, specs, and tool calls match 1:1.
- **Disabling SSRF guards (`allow_private_network_access=True`) in production (`l02_1`):** Never enable private-network access on untrusted specs; ADK `2.15`'s default `allow_private_network_access=False` blocks GCE metadata (`169.254.169.254`), loopback (`127.0.0.1`), and RFC1918 ranges automatically.
- **Importing `server.py` inside `agent.py` (`l02_2`):** Running `from server import ...` inside `agent.py` breaks `adk web`'s `NestedAgentLoader` with `ModuleNotFoundError`. Keep `agent.py` self-contained and import `root_agent` inside `server.py`.
- **Launching non-existent `agent:a2a_app` targets (`l02_3`):** Always expose a module-level Starlette ASGI `app = to_a2a(...)` in `server.py` and run `uvicorn ...server:app --host 127.0.0.1 --port 8001` locally.
- **Calling `AgentRegistry(...)` at module top level (`l02_4`):** `AgentRegistry.__init__()` resolves ADC eagerly. Keep it inside a lazy runtime builder (`build_registry_coordinator`) so offline `AgentLoader` imports succeed with zero cloud calls.

## Verification Quickstart

```bash
# Run offline unit solutions across all four Module 02 lessons
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/solution.py --offline
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/solution.py --offline
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/solution.py --offline
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/solution.py --offline

# Confirm zero orphaned cloud resources in the teardown ledger
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Module Completion Checklist

- [ ] Executed `demo.py --offline` and `solution.py --offline` for `l02_1` through `l02_4` with zero errors and zero deprecation warnings.
- [ ] Verified SSRF rejection of `169.254.169.254` (`l02_1`), FastMCP tool registration (`l02_2`), in-process `/.well-known/agent-card.json` HTTP 200 (`l02_3`), and Agent Registry URN validation (`l02_4`).
- [ ] Completed `exercise.py` in all four lessons and confirmed parity with `solution.py`.
- [ ] Proceeded to [Module 03: Context Engineering, Plugins, Sandboxes, and Consumption Tiers](../m03_context_engineering_and_extensibility/README.md).

## Official Documentation

- [ADK OpenAPI Tools](https://adk.dev/tools-custom/openapi-tools/)
- [ADK Exposing Agents as MCP Servers](https://adk.dev/tools-custom/mcp-tools/agent-as-server/)
- [ADK A2A Overview](https://adk.dev/a2a/)
- [ADK Agent Registry Integration](https://adk.dev/integrations/agent-registry/)
- [Deploy A2A Agents on Cloud Run](https://docs.cloud.google.com/run/docs/deploy-a2a-agents)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
