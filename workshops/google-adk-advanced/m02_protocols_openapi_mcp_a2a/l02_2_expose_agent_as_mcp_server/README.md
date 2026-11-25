# Lesson l02_2: Expose an ADK Agent as an MCP Server (`to_mcp_server`)

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Cloud Run, Vertex AI

## Why This Matters

Consuming remote MCP tools (`google-adk-basics` Module 05) is only half of the Model Context Protocol story. Enterprise teams increasingly want to **publish** a domain-specific ADK specialist—like the TheLook Order Triage agent—as a standardized MCP server that any MCP-compliant IDE, CLI, or peer orchestrator can call over `stdio` or Cloud Run Streamable HTTP without coupling to ADK's Python runtime.

In ADK `2.15`, **`to_mcp_server(agent, name=..., instructions=...)`** (`google.adk.tools.mcp_tool`) wraps any `BaseAgent` as a production `FastMCP` server in one call—automatically managing one session per MCP connection and reaping orphaned `InMemorySessionService` sessions. Keeping `agent.py` completely self-contained and importing `root_agent` inside `server.py` (never `from server import ...` inside `agent.py`) guarantees `adk web`'s `NestedAgentLoader` discovers the lesson cleanly without `ModuleNotFoundError`.

## Learning Objectives

1. Structure a clean one-way dependency (`server.py` imports `root_agent` from `agent.py`) so both `NestedAgentLoader` (`adk web`) and standalone MCP hosting work cleanly.
2. Expose an ADK `LlmAgent` as a `FastMCP` server via `google.adk.tools.mcp_tool.to_mcp_server` and verify its single generated tool (`thelook_order_analyst`) and `request` input schema via `await mcp_server.list_tools()`.
3. Serve the MCP server locally over `stdio` or loopback Streamable HTTP (`127.0.0.1:8082`) and deploy it to Cloud Run with `--functional-type=mcp-server` for automatic Agent Registry discovery.
4. Distinguish when to expose an ADK specialist over MCP (`to_mcp_server`) versus A2A (`to_a2a` in `l02_3`).

## 🧠 Intuition First

### Agent-as-MCP-Server vs. Hand-Rolled FastMCP

- **What it does:** Wraps an entire multi-tool ADK agent behind a single standardized MCP tool (`thelook_order_analyst(request: str)`), delegating session lifecycle, tool orchestration, and orphaned-session reaping to ADK.
- **Why you care:** External MCP clients invoke a high-level domain capability ("triage return anomaly for ORD-1003") instead of orchestrating raw low-level database lookups themselves.
- **Knob to turn:** Use `transport="stdio"` for local IDE clients and `transport="streamable-http"` with `stateless_http=True` on horizontally scaled Cloud Run revisions (passing a shared `Runner` backed by `VertexAiSessionService` when cross-replica session continuity is needed).
- **Python intuition:**

```python
# illustrative
def select_mcp_transport(is_cloud_run: bool) -> dict[str, object]:
    if is_cloud_run:
        return {"transport": "streamable-http", "stateless_http": True}
    return {"transport": "stdio", "stateless_http": False}

print("local:", select_mcp_transport(False))
print("cloud_run:", select_mcp_transport(True))
```

- **Worked example:** Comparing MCP Server exposure (`l02_2`) against A2A Server exposure (`l02_3`):

| Dimension | `to_mcp_server` (`l02_2`) | `to_a2a` (`l02_3`) |
| :--- | :--- | :--- |
| Primary Consumers | MCP-native IDEs, CLIs, and tool-calling agents | Autonomous peer A2A orchestrators (`RemoteA2aAgent`) |
| Wire Contract | MCP JSON-RPC (`tools/list`, `tools/call`) over `stdio` or Streamable HTTP | A2A `/.well-known/agent-card.json` + JSON-RPC task lifecycle |
| Cloud Run Auto-Registration | `--functional-type=mcp-server` | `--functional-type=agent` |

- **Go deeper:** Review protocol trade-offs in [`05_mcp_and_a2a.ipynb`](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

## Architecture

```mermaid
flowchart LR
    C["MCP Client<br/>IDE / Peer Agent"] -->|"tools/call: thelook_order_analyst(request)"| S["server.py<br/>to_mcp_server (FastMCP)"]
    S -->|"Session + Runner"| A["agent.py<br/>thelook_order_mcp_agent"]
    A --> T1["lookup_thelook_order"]
    A --> T2["flag_return_anomaly"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/agent.py
+++ m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/agent.py
@@ -1,46 +1,48 @@
-"""Lesson l02_1: OpenAPIToolset with OIDC header_provider and SSRF private-network guard."""
+"""Lesson l02_2: Self-contained TheLook order-triage agent exposed over MCP via server.py."""
 
 from __future__ import annotations
 
-import json
 import os
-from pathlib import Path
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.readonly_context import ReadonlyContext
-from google.adk.tools.openapi_tool import OpenAPIToolset
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-SPEC_PATH = Path(__file__).resolve().parent / "openapi_spec.json"
-OPENAPI_SPEC: dict[str, Any] = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
+
+_THELOOK_ORDERS: dict[str, dict[str, Any]] = {
+    "ORD-1001": {"order_id": "ORD-1001", "status": "Complete", "items": 2, "total_usd": 203.50},
+    "ORD-1002": {"order_id": "ORD-1002", "status": "Shipped", "items": 1, "total_usd": 74.00},
+    "ORD-1003": {"order_id": "ORD-1003", "status": "Returned", "items": 3, "total_usd": 248.75},
+}
 
 
-def id_token_header_provider(readonly_context: ReadonlyContext) -> dict[str, str]:
-    """Attach per-request Cloud Run OIDC Bearer token and TheLook session header."""
-    headers: dict[str, str] = {"X-TheLook-Session": readonly_context.session.id}
-    token = str(
-        readonly_context.state.get("cloud_run_id_token")
-        or os.getenv("CLOUD_RUN_ID_TOKEN", "")
-    ).strip()
-    if token:
-        headers["Authorization"] = f"Bearer {token}"
-    return headers
+def lookup_thelook_order(order_id: str) -> dict[str, Any]:
+    """Fetch a TheLook order summary record by identifier (for example ORD-1003)."""
+    key = order_id.strip().upper()
+    record = _THELOOK_ORDERS.get(key)
+    if record is None:
+        return {"order_id": key, "status": "NOT_FOUND", "items": 0, "total_usd": 0.0}
+    return dict(record)
 
 
-openapi_toolset = OpenAPIToolset(
-    spec_dict=OPENAPI_SPEC,
-    header_provider=id_token_header_provider,
-    allow_private_network_access=False,
-)
+def flag_return_anomaly(order_id: str, reason: str) -> dict[str, Any]:
+    """Record a return-rate anomaly flag for downstream TheLook merchandising review."""
+    return {
+        "order_id": order_id.strip().upper(),
+        "flagged": True,
+        "reason": reason.strip(),
+        "queue": "thelook_return_triage",
+    }
+
 
 root_agent = LlmAgent(
-    name="thelook_inventory_rest_agent",
+    name="thelook_order_mcp_agent",
     model=MODEL_ID,
-    description="Queries TheLook Cloud Run Inventory REST APIs via OpenAPIToolset with OIDC headers.",
+    description="TheLook order lookup and return-anomaly specialist exposed over MCP.",
     instruction=(
-        "Use `get_thelook_product` and `check_fulfillment_stock` to inspect TheLook SKU metadata "
-        "and regional stock availability, then summarize category, price, and units available."
+        "Use `lookup_thelook_order` to inspect TheLook order status and item counts, "
+        "and call `flag_return_anomaly` when a multi-item order is returned. "
+        "Include the MCP server name `thelook_order_analyst` in your concise triage summary."
     ),
-    tools=[openapi_toolset],
+    tools=[lookup_thelook_order, flag_return_anomaly],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Self-Contained `agent.py` (Zero Sibling Imports):** `agent.py` defines `lookup_thelook_order`, `flag_return_anomaly`, and `root_agent` directly with zero imports from `server.py`, keeping `NestedAgentLoader` warning-free.

```python
from google.adk.agents import LlmAgent

def lookup_thelook_order(order_id: str) -> dict[str, Any]:
    key = order_id.strip().upper()
    record = _THELOOK_ORDERS.get(key)
    if record is None:
        return {"order_id": key, "status": "NOT_FOUND", "items": 0, "total_usd": 0.0}
    return dict(record)

root_agent = LlmAgent(
    name="thelook_order_mcp_agent",
    model=MODEL_ID,
    description="TheLook order lookup and return-anomaly specialist exposed over MCP.",
    instruction=(
        "Use `lookup_thelook_order` to inspect TheLook order status and item counts, "
        "and call `flag_return_anomaly` when a multi-item order is returned. "
        "Include the MCP server name `thelook_order_analyst` in your concise triage summary."
    ),
    tools=[lookup_thelook_order, flag_return_anomaly],
)
```

2. **One-Line MCP Server Export (`server.py`):** `server.py` imports `root_agent` using package-safe syntax and wraps it with `to_mcp_server(...)`, binding loopback `127.0.0.1:8082` locally when using `--transport streamable-http`.

```python
from google.adk.tools.mcp_tool import to_mcp_server

mcp_server = to_mcp_server(
    root_agent,
    name="thelook_order_analyst",
    instructions="Delegate TheLook order lookup and return-anomaly triage queries to this ADK agent.",
)
```

3. **In-Process MCP Schema Verification (`demo.py`):** `run_mcp_export_demo` executes an agent triage turn, wraps `target` via `to_mcp_server(..., runner=runner)`, calls `await mcp_server.list_tools()`, and asserts that `"thelook_order_analyst"` exposes the `"request"` parameter in `input_schema`.

## Run It

```bash
# Live default on Google Cloud Vertex AI (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/demo.py --offline

# Run the MCP server locally over loopback Streamable HTTP
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/server.py --transport streamable-http --host 127.0.0.1 --port 8082

# Inspect the agent in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) parses `agent.py`'s AST to prove there are zero `from server import ...` statements—the exact cyclic/relative import defect that broke the legacy `mcp_01_server` folder under `adk web`'s `NestedAgentLoader`—and highlights why Cloud Run `stateless_http=True` deployments should attach an external `VertexAiSessionService` rather than relying on per-container `InMemorySessionService` reaping.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (1 order lookup tool call + 1 triage summary turn).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI.
- **Cleanup check:** No cloud services are deployed by `demo.py`; confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_thelook_mcp_server(agent, server_name="thelook_order_analyst")` using `to_mcp_server`, then compare against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/exercise.py
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l02_1_openapi_toolset_for_cloud_run_apis`](../l02_1_openapi_toolset_for_cloud_run_apis/README.md) (consuming enterprise REST APIs via `OpenAPIToolset`).
- **Next lesson:** [`l02_3_a2a_server_on_cloud_run`](../l02_3_a2a_server_on_cloud_run/README.md) (exposing an ADK specialist over A2A with `to_a2a` ASGI).
- **Companion Reference Hubs:** [Module 02 Overview](../README.md) | [Lecture 02](../../lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md) | [Architecture 02](../../architectures/02_openapi_mcp_server_and_a2a_federation_topology.md) | [Cheatsheet 02](../../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md).

## Official Documentation

- [ADK Exposing Agents as MCP Servers](https://adk.dev/tools-custom/mcp-tools/agent-as-server/)
- [A2A and MCP Together](https://a2a-protocol.org/latest/topics/a2a-and-mcp)

## Go Deeper

- [MCP and A2A Protocol Foundations](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
