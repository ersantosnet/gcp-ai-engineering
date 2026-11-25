# Lesson l02_3: Exposing an A2A Server on Cloud Run (`to_a2a`)

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Cloud Run, Vertex AI

## Why This Matters

When separate teams own specialized agents—such as a Treasury FX & Margin Conversion specialist owned by Finance and a Global Revenue Coordinator owned by Merchandising—importing Python code across repositories creates tight release coupling. The **Agent2Agent (A2A) protocol** lets autonomous agents discover each other via a standard **`/.well-known/agent-card.json`** document and exchange tasks over HTTP+JSON-RPC.

ADK `2.15`'s **`to_a2a(agent, host=..., port=..., protocol=...)`** wraps any `BaseAgent` or `Workflow` into a Starlette ASGI application ready for `uvicorn` locally or Cloud Run in production. Separating `agent.py` (pure declarative agent definition) from `server.py` (exporting module-level `app = to_a2a(...)`) gives you both clean `adk web` discovery and a working ASGI target (`server:app`), eliminating broken factory references.

## Learning Objectives

1. Expose a TheLook regional FX specialist (`thelook_fx_a2a_server`) as a Starlette ASGI service via `google.adk.a2a.utils.agent_to_a2a.to_a2a` in `server.py`.
2. Verify `GET /.well-known/agent-card.json` in-process using `asgi_app.router.lifespan_context` and `httpx.ASGITransport` without binding external sockets in CI.
3. Generate static A2A card files with `adk generate_agent_card --host 127.0.0.1 --port 8001 --create-file` and run locally over loopback `127.0.0.1:8001`.
4. Avoid `agent_card` URL / `rpc_path` mismatches when deploying A2A services behind Cloud Run HTTPS endpoints.

## 🧠 Intuition First

### Starlette ASGI + Well-Known AgentCard Discovery

- **What it does:** Exposes two HTTP endpoints automatically from your ADK `LlmAgent`: `GET /.well-known/agent-card.json` (describing skills, schemas, and interfaces) and `POST /` (JSON-RPC A2A task execution).
- **Why you care:** Any remote orchestrator—whether written in ADK, LangGraph, or another A2A v1.0 runtime—can inspect capabilities and delegate currency conversions without importing your Python package.
- **Knob to turn:** Pass `host`, `port`, and `protocol="https"` matching the external Cloud Run service URL (or generate an explicit card via `adk generate_agent_card`) so remote clients receive reachable callback endpoints.
- **Python intuition:**

```python
# illustrative
def build_card_url(protocol: str, host: str, port: int) -> str:
    default_port = (protocol == "https" and port == 443) or (protocol == "http" and port == 80)
    netloc = host if default_port else f"{host}:{port}"
    return f"{protocol}://{netloc}/.well-known/agent-card.json"

print(build_card_url("http", "127.0.0.1", 8001))
```

- **Worked example:** Local loopback serving vs. Cloud Run production deployment settings:

| Setting | Local Cloudtop / VS Code | Cloud Run Production |
| :--- | :--- | :--- |
| ASGI Target | `m02_protocols_openapi_mcp_a2a.l02_3_a2a_server_on_cloud_run.server:app` | Container `CMD` launching `server:app` on `$PORT` |
| Bind Host | `127.0.0.1` (loopback only) | Cloud Run managed HTTPS ingress (`adk deploy cloud_run`) |
| Card Protocol | `http` (`http://127.0.0.1:8001/.well-known/agent-card.json`) | `https` (`https://<service>-<hash>.a.run.app/.well-known/agent-card.json`) |

- **Go deeper:** Review protocol architecture in [`05_mcp_and_a2a.ipynb`](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) and cross-framework A2A delegation in [`demos/adk-langchain-a2a`](../../../../demos/adk-langchain-a2a/README.md).

## Architecture

```mermaid
flowchart LR
    C["A2A Client / Agent Registry<br/>(Lesson l02_4)"] -->|"GET /.well-known/agent-card.json"| S["server.py<br/>to_a2a Starlette ASGI"]
    C -->|"POST / JSON-RPC task"| S
    S --> A["agent.py<br/>thelook_fx_a2a_server"]
    A --> T["convert_thelook_revenue<br/>USD -> EUR / GBP / BRL / JPY"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_protocols_openapi_mcp_a2a/l02_2_expose_agent_as_mcp_server/agent.py
+++ m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l02_2: Self-contained TheLook order-triage agent exposed over MCP via server.py."""
+"""Lesson l02_3: TheLook Regional FX & Margin Conversion specialist exposed over A2A."""
 
 from __future__ import annotations
@@ -10,39 +10,41 @@
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
 
-_THELOOK_ORDERS: dict[str, dict[str, Any]] = {
-    "ORD-1001": {"order_id": "ORD-1001", "status": "Complete", "items": 2, "total_usd": 203.50},
-    "ORD-1002": {"order_id": "ORD-1002", "status": "Shipped", "items": 1, "total_usd": 74.00},
-    "ORD-1003": {"order_id": "ORD-1003", "status": "Returned", "items": 3, "total_usd": 248.75},
+FX_RATES_FROM_USD: dict[str, float] = {
+    "USD": 1.00,
+    "EUR": 0.92,
+    "GBP": 0.79,
+    "BRL": 5.05,
+    "JPY": 154.00,
 }
 
 
-def lookup_thelook_order(order_id: str) -> dict[str, Any]:
-    """Fetch a TheLook order summary record by identifier (for example ORD-1003)."""
-    key = order_id.strip().upper()
-    record = _THELOOK_ORDERS.get(key)
-    if record is None:
-        return {"order_id": key, "status": "NOT_FOUND", "items": 0, "total_usd": 0.0}
-    return dict(record)
-
-
-def flag_return_anomaly(order_id: str, reason: str) -> dict[str, Any]:
-    """Record a return-rate anomaly flag for downstream TheLook merchandising review."""
+def convert_thelook_revenue(amount_usd: float, target_currency: str) -> dict[str, Any]:
+    """Convert TheLook USD revenue into EUR, GBP, BRL, or JPY using deterministic treasury rates."""
+    code = target_currency.strip().upper()
+    rate = FX_RATES_FROM_USD.get(code)
+    if rate is None:
+        return {
+            "status": "UNSUPPORTED_CURRENCY",
+            "target_currency": code,
+            "supported": sorted(FX_RATES_FROM_USD.keys()),
+        }
+    converted = round(float(amount_usd) * rate, 2)
     return {
-        "order_id": order_id.strip().upper(),
-        "flagged": True,
-        "reason": reason.strip(),
-        "queue": "thelook_return_triage",
+        "status": "OK",
+        "amount_usd": round(float(amount_usd), 2),
+        "target_currency": code,
+        "fx_rate": rate,
+        "converted_amount": converted,
     }
 
 
 root_agent = LlmAgent(
-    name="thelook_order_mcp_agent",
+    name="thelook_fx_a2a_server",
     model=MODEL_ID,
-    description="TheLook order lookup and return-anomaly specialist exposed over MCP.",
+    description="Converts TheLook regional revenue metrics across USD, EUR, GBP, BRL, and JPY over A2A.",
     instruction=(
-        "Use `lookup_thelook_order` to inspect TheLook order status and item counts, "
-        "and call `flag_return_anomaly` when a multi-item order is returned. "
-        "Include the MCP server name `thelook_order_analyst` in your concise triage summary."
+        "Use `convert_thelook_revenue` to convert USD figures into the requested target currency "
+        "and report both the USD input and formatted converted revenue concisely."
     ),
-    tools=[lookup_thelook_order, flag_return_anomaly],
+    tools=[convert_thelook_revenue],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Deterministic Treasury FX Specialist (`agent.py`):** `convert_thelook_revenue` converts USD revenue figures across EUR, GBP, BRL, and JPY cleanly with zero network dependencies.

```python
from google.adk.agents import LlmAgent

def convert_thelook_revenue(amount_usd: float, target_currency: str) -> dict[str, Any]:
    code = target_currency.strip().upper()
    rate = FX_RATES_FROM_USD.get(code)
    if rate is None:
        return {
            "status": "UNSUPPORTED_CURRENCY",
            "target_currency": code,
            "supported": sorted(FX_RATES_FROM_USD.keys()),
        }
    converted = round(float(amount_usd) * rate, 2)
    return {
        "status": "OK",
        "amount_usd": round(float(amount_usd), 2),
        "target_currency": code,
        "fx_rate": rate,
        "converted_amount": converted,
    }
```

2. **Module-Level Starlette ASGI App (`server.py`):** Exporting `app = to_a2a(...)` directly in `server.py` lets `uvicorn` boot cleanly on `127.0.0.1:8001` while keeping `agent.py` lightweight for `adk web`.

```python
from google.adk.a2a.utils.agent_to_a2a import to_a2a

app = to_a2a(
    root_agent,
    host=os.getenv("A2A_HOST", "127.0.0.1"),
    port=int(os.getenv("PORT", "8001")),
    protocol=os.getenv("A2A_PROTOCOL", "http"),
)
```

3. **In-Process `AgentCard` Verification (`demo.py`):** `_fetch_inprocess_agent_card` enters `a2a_asgi.router.lifespan_context(a2a_asgi)` (so ADK builds the card lazily during startup), calls `GET /.well-known/agent-card.json` through `httpx.ASGITransport`, and asserts `card["name"] == "thelook_fx_a2a_server"` with at least one advertised skill.

## Run It

```bash
# Live default on Google Cloud Vertex AI (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/demo.py

# Deterministic offline CI mode (in-process ASGI AgentCard verification, zero sockets)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/demo.py --offline

# Serve the A2A ASGI microservice locally on loopback 127.0.0.1:8001
uv run --directory workshops/google-adk-advanced uvicorn m02_protocols_openapi_mcp_a2a.l02_3_a2a_server_on_cloud_run.server:app --host 127.0.0.1 --port 8001

# Generate a static AgentCard JSON file using ADK CLI
uv run --directory workshops/google-adk-advanced adk generate_agent_card --host 127.0.0.1 --port 8001 --create-file m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run
```

## Break-It

Stage 5 (`run_break_it`) passes BOTH a custom `AgentCard` (whose URL targets `/`) AND a non-empty `rpc_path="/a2a/rpc"` into `to_a2a(...)`, capturing ADK's mismatch warning. When customizing `rpc_path`, either let `to_a2a` generate the card automatically or ensure your custom `AgentCard` URL includes the identical path suffix so remote clients do not hit HTTP 404.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (1 FX conversion tool call + 1 synthesis turn).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI.
- **Cleanup check:** No Cloud Run revisions are deployed by `demo.py`; confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_a2a_service(agent, host="127.0.0.1", port=8001, rpc_path="")` and `fetch_agent_card(asgi_app)` tested in-process over `httpx.ASGITransport`. Verify against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/exercise.py
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l02_2_expose_agent_as_mcp_server`](../l02_2_expose_agent_as_mcp_server/README.md) (exposing an ADK agent over MCP).
- **Next lesson:** [`l02_4_a2a_client_via_agent_registry`](../l02_4_a2a_client_via_agent_registry/README.md) (consuming the FX A2A server via `RemoteA2aAgent` and Google Cloud Agent Registry).
- **Companion Reference Hubs:** [Module 02 Overview](../README.md) | [Lecture 02](../../lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md) | [Architecture 02](../../architectures/02_openapi_mcp_server_and_a2a_federation_topology.md) | [Cheatsheet 02](../../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md).

## Official Documentation

- [ADK A2A Overview](https://adk.dev/a2a/)
- [ADK Quickstart: Exposing an Agent via A2A](https://adk.dev/a2a/quickstart-exposing/)
- [A2A Protocol Specification](https://a2a-protocol.org/latest/specification)
- [Deploy A2A Agents on Cloud Run](https://docs.cloud.google.com/run/docs/deploy-a2a-agents)

## Go Deeper

- [MCP and A2A Protocol Foundations](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [See Also: ADK + LangChain A2A Demo](../../../../demos/adk-langchain-a2a/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
