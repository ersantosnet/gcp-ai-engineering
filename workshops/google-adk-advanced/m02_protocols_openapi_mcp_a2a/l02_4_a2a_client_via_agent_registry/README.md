# Lesson l02_4: A2A Client Discovery via Google Cloud Agent Registry

> **Estimated time:** 30 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Agent Registry, Vertex AI

## Why This Matters

Hardcoding `http://127.0.0.1:8001` or static Cloud Run revision URLs inside a coordinator agent breaks every time a remote specialist rotates endpoints, changes authentication bindings, or moves across regions. Google Cloud **Agent Registry** (`v1` GA) acts as a central enterprise catalog of agents, MCP servers, and endpoints so coordinators resolve remote A2A specialists dynamically by resource name (`projects/<project>/locations/<location>/agents/<agent-id>`).

In ADK `2.15`, **`AgentRegistry(project_id=..., location=...).get_remote_a2a_agent(...)`** returns a configured **`RemoteA2aAgent`** ready to mount in `sub_agents=[...]`. Because `AgentRegistry.__init__()` connects eagerly via Application Default Credentials (ADC), production modules keep `AgentRegistry` inside a lazy runtime builder (`build_registry_coordinator`) while exporting a pure declarative `RemoteA2aAgent` on `root_agent` so `adk web` and offline `AgentLoader` imports stay fast and credential-free.

## Learning Objectives

1. Wire a remote A2A specialist into an ADK coordinator via `google.adk.agents.remote_a2a_agent.RemoteA2aAgent` as a `sub_agent`.
2. Resolve remote specialists dynamically from Google Cloud Agent Registry using `AgentRegistry(project_id=..., location=...).get_remote_a2a_agent(agent_resource_name)` inside a lazy helper.
3. Avoid import-time ADC crashes in `adk web` (`NestedAgentLoader`) by never invoking `AgentRegistry(...)` at module top level in `agent.py`.
4. Validate canonical Agent Registry resource paths and A2A `AgentCard` endpoint/skill fields before delegation.

## 🧠 Intuition First

### Lazy Registry Resolution vs. Hardcoded URLs

- **What it does:** Decouples the coordinator (`thelook_global_revenue_coordinator`) from static hostnames by resolving the latest A2A `AgentCard` and auth binding from Agent Registry at startup or request time.
- **Why you care:** Security teams can rotate endpoints, revoke bindings, or update scopes in Agent Registry without redeploying every consuming coordinator.
- **Knob to turn:** Set `AGENT_REGISTRY_A2A_NAME` in production environments to switch seamlessly from the local loopback `A2A_AGENT_CARD_URL` fallback to live Agent Registry resolution.
- **Python intuition:**

```python
# illustrative
def registry_agent_path(project: str, region: str, agent_id: str) -> str:
    return f"projects/{project}/locations/{region}/agents/{agent_id}"

print(registry_agent_path("my-project-id", "us-central1", "thelook-fx-specialist"))
```

- **Worked example:** Comparing static `RemoteA2aAgent` URLs against Google Cloud Agent Registry discovery:

| Discovery Pattern | Import-Time Network Calls | Supports Endpoint Rotation & Bindings | Best Environment |
| :--- | :---: | :---: | :--- |
| Declarative `RemoteA2aAgent(agent_card=URL)` | 0 (lazy card fetch) | No (URL updated via env/redeploy) | Local dev & offline `AgentLoader` |
| `AgentRegistry(...).get_remote_a2a_agent(name)` inside builder | 0 on module import; 1 on build | Yes (central IAM & auth bindings) | Multi-team production GCP deployments |

- **Go deeper:** Review multi-protocol delegation in [`05_mcp_and_a2a.ipynb`](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) and cross-framework A2A demos in [`demos/adk-langchain-a2a`](../../../../demos/adk-langchain-a2a/README.md).

## Architecture

```mermaid
flowchart LR
    U["Global Revenue Query"] --> C["thelook_global_revenue_coordinator<br/>LlmAgent"]
    R["Google Cloud Agent Registry<br/>projects/.../agents/thelook-fx-specialist"] -.->|"get_remote_a2a_agent()"| RA["RemoteA2aAgent<br/>thelook_fx_specialist"]
    C -->|"sub_agents delegation"| RA
    RA -->|"A2A JSON-RPC"| S["l02_3 A2A Server<br/>thelook_fx_a2a_server"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_protocols_openapi_mcp_a2a/l02_3_a2a_server_on_cloud_run/agent.py
+++ m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/agent.py
@@ -1,50 +1,53 @@
-"""Lesson l02_3: TheLook Regional FX & Margin Conversion specialist exposed over A2A."""
+"""Lesson l02_4: RemoteA2aAgent coordinator with lazy Google Cloud AgentRegistry resolution."""
 
 from __future__ import annotations
 
 import os
-from typing import Any
 
 from google.adk.agents import LlmAgent
+from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
+from google.adk.integrations.agent_registry import AgentRegistry
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+DEFAULT_A2A_CARD_URL = (
+    os.getenv("A2A_AGENT_CARD_URL", "").strip()
+    or "http://127.0.0.1:8001/.well-known/agent-card.json"
+)
 
-FX_RATES_FROM_USD: dict[str, float] = {
-    "USD": 1.00,
-    "EUR": 0.92,
-    "GBP": 0.79,
-    "BRL": 5.05,
-    "JPY": 154.00,
-}
+remote_fx_specialist = RemoteA2aAgent(
+    name="thelook_fx_specialist",
+    agent_card=DEFAULT_A2A_CARD_URL,
+    description="Remote A2A FX conversion specialist for TheLook regional revenue.",
+)
 
 
-def convert_thelook_revenue(amount_usd: float, target_currency: str) -> dict[str, Any]:
-    """Convert TheLook USD revenue into EUR, GBP, BRL, or JPY using deterministic treasury rates."""
-    code = target_currency.strip().upper()
-    rate = FX_RATES_FROM_USD.get(code)
-    if rate is None:
-        return {
-            "status": "UNSUPPORTED_CURRENCY",
-            "target_currency": code,
-            "supported": sorted(FX_RATES_FROM_USD.keys()),
-        }
-    converted = round(float(amount_usd) * rate, 2)
-    return {
-        "status": "OK",
-        "amount_usd": round(float(amount_usd), 2),
-        "target_currency": code,
-        "fx_rate": rate,
-        "converted_amount": converted,
-    }
+def build_registry_coordinator(
+    project_id: str,
+    location: str,
+    agent_resource_name: str,
+) -> LlmAgent:
+    """Resolve a remote A2A specialist dynamically via Google Cloud Agent Registry at runtime."""
+    registry = AgentRegistry(project_id=project_id, location=location)
+    remote_agent = registry.get_remote_a2a_agent(agent_resource_name)
+    return LlmAgent(
+        name="thelook_global_revenue_coordinator",
+        model=MODEL_ID,
+        description="Coordinates TheLook global revenue analysis and delegates FX conversion over A2A.",
+        instruction=(
+            "Answer TheLook global revenue questions and delegate regional FX conversions "
+            "to the registered A2A specialist."
+        ),
+        sub_agents=[remote_agent],
+    )
 
 
 root_agent = LlmAgent(
-    name="thelook_fx_a2a_server",
+    name="thelook_global_revenue_coordinator",
     model=MODEL_ID,
-    description="Converts TheLook regional revenue metrics across USD, EUR, GBP, BRL, and JPY over A2A.",
+    description="Coordinates TheLook global revenue reporting and delegates FX conversions to `thelook_fx_specialist`.",
     instruction=(
-        "Use `convert_thelook_revenue` to convert USD figures into the requested target currency "
-        "and report both the USD input and formatted converted revenue concisely."
+        "Answer TheLook revenue questions and delegate currency conversions to `thelook_fx_specialist`. "
+        "Include the Agent Registry URN context and converted currency figure concisely."
     ),
-    tools=[convert_thelook_revenue],
+    sub_agents=[remote_fx_specialist],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Declarative `RemoteA2aAgent` (Zero Import-Time Network Calls, `agent.py`):** `remote_fx_specialist` configures the card URL lazily so `NestedAgentLoader` can inspect `root_agent` without opening sockets.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

remote_fx_specialist = RemoteA2aAgent(
    name="thelook_fx_specialist",
    agent_card=DEFAULT_A2A_CARD_URL,
    description="Remote A2A FX conversion specialist for TheLook regional revenue.",
)
```

2. **Lazy `AgentRegistry` Coordinator Builder (`agent.py`):** Placing `AgentRegistry(project_id=project_id, location=location)` inside `build_registry_coordinator` guarantees ADC is only touched when live registry resolution is explicitly invoked.

```python
from google.adk.integrations.agent_registry import AgentRegistry

def build_registry_coordinator(
    project_id: str,
    location: str,
    agent_resource_name: str,
) -> LlmAgent:
    registry = AgentRegistry(project_id=project_id, location=location)
    remote_agent = registry.get_remote_a2a_agent(agent_resource_name)
    return LlmAgent(
        name="thelook_global_revenue_coordinator",
        model=MODEL_ID,
        description="Coordinates TheLook global revenue analysis and delegates FX conversion over A2A.",
        instruction=(
            "Answer TheLook global revenue questions and delegate regional FX conversions "
            "to the registered A2A specialist."
        ),
        sub_agents=[remote_agent],
    )
```

3. **Offline Parity & In-Process Card Verification (`demo.py`):** In `--offline` mode, `adk_lab.offline.patch_agent_models` safely strips `RemoteA2aAgent` from `sub_agents` so `InMemoryRunner` makes zero live socket calls, while `run_a2a_registry_demo` validates an in-process `to_a2a` AgentCard and prints the masked Agent Registry resource path.

## Run It

```bash
# Live default on Google Cloud Vertex AI (set AGENT_REGISTRY_A2A_NAME for live Registry lookup)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/demo.py --offline

# Inspect the coordinator agent tree in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) invokes `AgentRegistry(project_id="", location="")` directly and verifies ADK `2.15` fails fast with `ValueError`. It reinforces why `AgentRegistry` coordinates must be validated explicitly and constructed lazily inside runtime builders rather than at module import time.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (1 coordinator turn).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.02 live on Vertex AI.
- **Cleanup check:** No Agent Registry entries are created by `demo.py`; confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `format_registry_agent_resource(project_id, location, agent_id)` and `validate_agent_card_endpoints(card_dict)`, then verify against a live in-process `to_a2a` card in `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/exercise.py
uv run --directory workshops/google-adk-advanced python m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l02_3_a2a_server_on_cloud_run`](../l02_3_a2a_server_on_cloud_run/README.md) (exposing the FX specialist as an A2A Starlette ASGI service).
- **Next lesson:** [`l03_1_context_caching_and_compaction`](../../m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/README.md) (Vertex AI context caching and sliding-window event compaction).
- **Companion Reference Hubs:** [Module 02 Overview](../README.md) | [Lecture 02](../../lectures/02_enterprise_protocols_openapi_mcp_server_and_a2a.md) | [Architecture 02](../../architectures/02_openapi_mcp_server_and_a2a_federation_topology.md) | [Cheatsheet 02](../../cheatsheets/02_protocol_matrix_openapi_mcp_and_a2a.md).

## Official Documentation

- [ADK Quickstart: Consuming a Remote A2A Agent](https://adk.dev/a2a/quickstart-consuming/)
- [ADK Agent Registry Integration](https://adk.dev/integrations/agent-registry/)
- [Google Cloud Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Manage Agent Registry Bindings](https://docs.cloud.google.com/agent-registry/manage-bindings)

## Go Deeper

- [MCP and A2A Protocol Foundations](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [See Also: ADK + LangChain A2A Demo](../../../../demos/adk-langchain-a2a/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
