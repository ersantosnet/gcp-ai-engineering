# Lesson l02_1: `OpenAPIToolset` for Private Cloud Run APIs

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Cloud Run, Vertex AI

## Why This Matters

Most enterprise systems already expose versioned OpenAPI 3.x REST microservices on Cloud Run rather than MCP servers. Rewriting every internal REST endpoint as a hand-coded Python tool duplicates validation logic and quickly drifts from the backend contract. Conversely, mounting a raw OpenAPI spec without authentication headers or SSRF protection risks leaking Cloud Run identity tokens or letting prompt injection reach the GCE metadata server (`169.254.169.254`).

ADK `2.15`'s **`OpenAPIToolset`** parses `openapi_spec.json` directly into typed function declarations, injects per-request Cloud Run OIDC Bearer tokens through a `header_provider(readonly_context: ReadonlyContext)` callback, and blocks loopback, RFC1918, and link-local metadata endpoints by default via **`allow_private_network_access=False`**. Naming every `operationId` in snake_case (`get_thelook_product`, `check_fulfillment_stock`) keeps spec, agent instructions, and ADK runtime tool names aligned 1:1.

## Learning Objectives

1. Define an OpenAPI 3.0 specification (`openapi_spec.json`) using snake_case `operationId`s so ADK's synthesized tool names match your agent instructions identically.
2. Inject short-lived Cloud Run OIDC ID tokens and session tracing headers per request using `OpenAPIToolset(header_provider=id_token_header_provider)`.
3. Enforce ADK `2.15`'s built-in SSRF guard (`allow_private_network_access=False`) and test that calls to `169.254.169.254` and `127.0.0.1` are rejected before leaving the process.
4. Choose between `OpenAPIToolset`, Apigee `APIHubToolset`, and `AgentRegistry` (replacing deprecated `ApiRegistry`) across enterprise REST catalogs.

## 🧠 Intuition First

### Spec-Driven REST Tools + Zero-Trust Headers

- **What it does:** Compiles OpenAPI path/query parameters directly into ADK tool schemas, attaches dynamic per-call OIDC headers via `header_provider`, and pins resolved public IPs to block SSRF redirects.
- **Why you care:** Eliminates brittle wrapper boilerplate, avoids baking static bearer secrets into prompts or `.env` files, and prevents metadata-server credential theft.
- **Knob to turn:** Pass `tool_filter=[...]` to expose strictly read-only operations to an analyst agent even when the OpenAPI spec includes write endpoints, and keep `allow_private_network_access=False`.
- **Python intuition:**

```python
# illustrative
def is_safe_rest_config(allow_private: bool, has_tool_filter: bool, uses_oidc_provider: bool) -> bool:
    return (not allow_private) and has_tool_filter and uses_oidc_provider

print("production_ready:", is_safe_rest_config(False, True, True))
```

- **Worked example:** Comparing ADK `2.15` REST & API catalog integration options (prose reference only; never depend on deprecated `ApiRegistry` in runnable Python code):

| Integration Option | Best For | Discovery Source | ADK `2.15` Status |
| :--- | :--- | :--- | :--- |
| `OpenAPIToolset` (`l02_1`) | Direct Cloud Run / internal REST APIs with local or fetched OpenAPI 3.x spec | `spec_dict` / `spec_str` | **GA (Recommended)** |
| `APIHubToolset` | Enterprise REST APIs centrally cataloged and governed in Apigee API Hub | `apihub_resource_name` | **GA (Enterprise API Catalog)** |
| `ApiRegistry` *(legacy)* | Older Cloud API Registry integrations | `cloudapiregistry.googleapis.com` | **Deprecated in ADK `2.15`** — migrate to `AgentRegistry` (`l02_4`) |

- **Go deeper:** Review function-calling schemas in [`02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and tool patterns in [`demos/adk-tools-showcase`](../../../../demos/adk-tools-showcase/README.md).

## Architecture

```mermaid
flowchart LR
    A["thelook_inventory_rest_agent<br/>LlmAgent"] --> T["OpenAPIToolset<br/>allow_private_network_access=False"]
    S["openapi_spec.json<br/>get_thelook_product<br/>check_fulfillment_stock"] --> T
    H["id_token_header_provider<br/>Bearer OIDC + X-TheLook-Session"] --> T
    T -->|"Public HTTPS + Pinned IP"| CR["Private Cloud Run<br/>TheLook Inventory API"]
    T -.->|"Blocked host (SSRF)"| META["169.254.169.254 / 127.0.0.1"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/agent.py
+++ m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/agent.py
@@ -1,77 +1,46 @@
-"""Lesson l01_3: Dynamic structured-payload HITL confirmation with full Turn 2 resume."""
+"""Lesson l02_1: OpenAPIToolset with OIDC header_provider and SSRF private-network guard."""
 
 from __future__ import annotations
 
+import json
 import os
+from pathlib import Path
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.apps import App, ResumabilityConfig
-from google.adk.tools import ToolContext
+from google.adk.agents.readonly_context import ReadonlyContext
+from google.adk.tools.openapi_tool import OpenAPIToolset
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-BULK_EXPORT_THRESHOLD = 10_000
-VALID_APPROVAL_CODE = "TL-4821"
+SPEC_PATH = Path(__file__).resolve().parent / "openapi_spec.json"
+OPENAPI_SPEC: dict[str, Any] = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
 
 
-def export_thelook_cohort(
-    dataset_table: str,
-    row_limit: int,
-    tool_context: ToolContext,
-) -> dict[str, Any]:
-    """Export a TheLook BigQuery cohort, requiring a structured approval payload above 10,000 rows."""
-    if row_limit <= BULK_EXPORT_THRESHOLD:
-        tool_context.state["last_export_status"] = "EXPORTED"
-        return {
-            "status": "EXPORTED",
-            "dataset_table": dataset_table,
-            "row_limit": row_limit,
-            "approval_required": False,
-        }
-
-    conf = tool_context.tool_confirmation
-    if conf is None:
-        tool_context.request_confirmation(
-            hint=(
-                f"Approve bulk export of {row_limit:,} rows from `{dataset_table}` "
-                "by supplying `approval_code` and `cost_center`."
-            ),
-            payload={"approval_code": "", "cost_center": ""},
-        )
-        return {
-            "status": "PENDING_CONFIRMATION",
-            "required_fields": ["approval_code", "cost_center"],
-        }
-
-    payload = conf.payload if isinstance(conf.payload, dict) else {}
-    approval_code = str(payload.get("approval_code", "")).strip()
-    cost_center = str(payload.get("cost_center", "")).strip()
-    is_approved = bool(conf.confirmed) and approval_code == VALID_APPROVAL_CODE and bool(cost_center)
-    status = "EXPORTED" if is_approved else "REJECTED"
-    tool_context.state["last_export_status"] = status
-    tool_context.state["last_cost_center"] = cost_center if is_approved else ""
-    return {
-        "status": status,
-        "dataset_table": dataset_table,
-        "row_limit": row_limit,
-        "cost_center": cost_center,
-        "reason": "approved" if is_approved else "invalid_or_rejected_approval_payload",
-    }
+def id_token_header_provider(readonly_context: ReadonlyContext) -> dict[str, str]:
+    """Attach per-request Cloud Run OIDC Bearer token and TheLook session header."""
+    headers: dict[str, str] = {"X-TheLook-Session": readonly_context.session.id}
+    token = str(
+        readonly_context.state.get("cloud_run_id_token")
+        or os.getenv("CLOUD_RUN_ID_TOKEN", "")
+    ).strip()
+    if token:
+        headers["Authorization"] = f"Bearer {token}"
+    return headers
 
 
-root_agent = LlmAgent(
-    name="thelook_export_approver",
-    model=MODEL_ID,
-    description="Exports TheLook cohorts with structured operator payload confirmation above 10,000 rows.",
-    instruction=(
-        "Call `export_thelook_cohort` with the requested `dataset_table` and `row_limit`. "
-        "Report the final status, row count, and cost_center concisely."
-    ),
-    tools=[export_thelook_cohort],
+openapi_toolset = OpenAPIToolset(
+    spec_dict=OPENAPI_SPEC,
+    header_provider=id_token_header_provider,
+    allow_private_network_access=False,
 )
 
-app = App(
-    name="thelook_payload_approval_app",
-    root_agent=root_agent,
-    resumability_config=ResumabilityConfig(is_resumable=True),
+root_agent = LlmAgent(
+    name="thelook_inventory_rest_agent",
+    model=MODEL_ID,
+    description="Queries TheLook Cloud Run Inventory REST APIs via OpenAPIToolset with OIDC headers.",
+    instruction=(
+        "Use `get_thelook_product` and `check_fulfillment_stock` to inspect TheLook SKU metadata "
+        "and regional stock availability, then summarize category, price, and units available."
+    ),
+    tools=[openapi_toolset],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Per-Request OIDC Header Injection (`agent.py`):** `id_token_header_provider` reads the session ID from `ReadonlyContext.session.id` and attaches the `Authorization: Bearer ...` OIDC token dynamically per call.

```python
from google.adk.agents.readonly_context import ReadonlyContext

def id_token_header_provider(readonly_context: ReadonlyContext) -> dict[str, str]:
    headers: dict[str, str] = {"X-TheLook-Session": readonly_context.session.id}
    token = str(
        readonly_context.state.get("cloud_run_id_token")
        or os.getenv("CLOUD_RUN_ID_TOKEN", "")
    ).strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers
```

2. **SSRF-Guarded `OpenAPIToolset` & Agent Binding (`agent.py`):** `openapi_toolset` loads `openapi_spec.json`, binds `id_token_header_provider`, and explicitly enforces `allow_private_network_access=False`.

```python
from google.adk.agents import LlmAgent
from google.adk.tools.openapi_tool import OpenAPIToolset

openapi_toolset = OpenAPIToolset(
    spec_dict=OPENAPI_SPEC,
    header_provider=id_token_header_provider,
    allow_private_network_access=False,
)

root_agent = LlmAgent(
    name="thelook_inventory_rest_agent",
    model=MODEL_ID,
    description="Queries TheLook Cloud Run Inventory REST APIs via OpenAPIToolset with OIDC headers.",
    instruction=(
        "Use `get_thelook_product` and `check_fulfillment_stock` to inspect TheLook SKU metadata "
        "and regional stock availability, then summarize category, price, and units available."
    ),
    tools=[openapi_toolset],
)
```

3. **Zero-Network Offline Testing via `httpx.MockTransport` (`demo.py`):** Under `--offline`, `demo.py` injects `httpx_client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(_mock_cloud_run_api))`, proving `id_token_header_provider` actually executes inside `InMemoryRunner` and transmits both `Authorization` and `X-TheLook-Session` headers without hitting external DNS or the internet.

## Run It

```bash
# Live default on Google Cloud Vertex AI (set THELOOK_CLOUD_RUN_API_URL for a deployed service)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/demo.py

# Deterministic offline CI mode (in-memory httpx.MockTransport, zero network calls)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/demo.py --offline

# Inspect the OpenAPI agent in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) builds a fresh `OpenAPIToolset(allow_private_network_access=False)` whose OpenAPI server points at the GCE/Cloud Run instance metadata endpoint `http://169.254.169.254`. Invoking the generated tool proves ADK `2.15` immediately rejects the request and returns an execution error containing `Blocked host: 169.254.169.254` before opening any socket.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (2 REST tool calls + 1 grounded synthesis turn).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI.
- **Cleanup check:** No persistent cloud resources are created; verify zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_filtered_openapi_toolset(spec_dict, allowed_operations, token_provider)` using `tool_filter` and `allow_private_network_access=False`. Verify read-only filtering and `127.0.0.1` SSRF rejection against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/exercise.py
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_1_openapi_toolset_for_cloud_run_apis/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l01_3_structured_payload_approvals`](../../m01_advanced_agents_and_durable_orchestration/l01_3_structured_payload_approvals/README.md) (structured operator approvals).
- **Next lesson:** [`l02_2_expose_agent_as_mcp_server`](../l02_2_expose_agent_as_mcp_server/README.md) (exposing an ADK agent as an MCP server via `to_mcp_server`).
- **Companion Reference Hubs:** [Module 02 Overview](../README.md) | [Lecture 02](../../lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md) | [Architecture 02](../../architectures/02_openapi_mcp_server_and_a2a_federation_topology.md) | [Cheatsheet 02](../../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md).

## Official Documentation

- [ADK OpenAPI Tools](https://adk.dev/tools-custom/openapi-tools/)
- [ADK Apigee API Hub Integration](https://adk.dev/integrations/apigee-api-hub/)
- [ADK API Registry Integration (Migration Reference)](https://adk.dev/integrations/api-registry/)

## Go Deeper

- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [See Also: ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
