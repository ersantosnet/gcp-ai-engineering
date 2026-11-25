# Lesson l03_5: Consumption Tiers (`Standard`, `Flex`, `Priority`) and `trafficType` Verification

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI PayGo Consumption Tiers

## Why This Matters

Not every TheLook agent request shares the same latency SLA or unit-economics budget. Nightly cohort backfills can tolerate higher latency in exchange for **Flex PayGo's 50% token discount**, whereas executive morning Q&A needs **Priority PayGo** capacity protection. However, ADK `2.15` hides a critical trap: setting **`RunConfig(service_tier="flex")`** only reaches the **interactions API** (`interactions.create`)—standard Vertex AI **`generate_content`** calls silently ignore `RunConfig.service_tier` unless you send explicit `X-Vertex-AI-LLM-*` HTTP headers!

Furthermore, Flex PayGo works strictly on the **`global`** endpoint with select Gemini 3.x models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`)—NOT `gemini-4-argon` and NOT regional `us-central1`. Even when headers are configured properly, Priority requests can downgrade to `ON_DEMAND` under contention unless your observability layer asserts **`usage_metadata.traffic_type`** (`ON_DEMAND_FLEX`, `ON_DEMAND_PRIORITY`, or `ON_DEMAND`).

## Learning Objectives

1. Distinguish ADK `2.15`'s `RunConfig.service_tier` (interactions API only) from `types.HttpOptions(headers=...)` required on Vertex AI `generate_content`.
2. Inject `X-Vertex-AI-LLM-Request-Type: shared` and `X-Vertex-AI-LLM-Shared-Request-Type: flex|priority` dynamically inside `before_model_callback` (`inject_consumption_tier_headers`).
3. Enforce Flex PayGo eligibility (`location == "global"` and `flex_supported=True` in `adk_lab/pricing.json`, rejecting `gemini-4-argon` and regional endpoints).
4. Inspect `usage_metadata.traffic_type` (`google.genai.types.TrafficType`) to catch silent tier downgrades and compare Standard vs. Flex unit economics with `adk_lab.usage.estimate_usage_cost`.

## 🧠 Intuition First

### Header-Driven PayGo Routing + Response `trafficType` Auditing

- **What it does:** Attaches explicit Vertex AI PayGo headers per workload (`standard`, `flex`, `priority`) inside `before_model_callback`, then verifies the server's actual billing/routing lane via `usage_metadata.traffic_type`.
- **Why you care:** Prevents "silent full-price batch runs" where a developer sets `RunConfig(service_tier="flex")` on `generate_content` and assumes they are receiving a 50% discount while paying 100% Standard PayGo rates.
- **Knob to turn:** Route nightly batch jobs to `flex` on `global` + `gemini-3.8-flash` (`X-Server-Timeout: 600`), keep interactive turns on `standard`, and reserve `priority` for strict executive SLAs.
- **Python intuition:**

```python
# illustrative
std_per_1m_in, std_per_1m_out = 0.75, 3.75  # gemini-3.8-flash
std_usd = 1.0 * std_per_1m_in + 0.2 * std_per_1m_out
flex_usd = std_usd * 0.5
print(f"Standard=${std_usd:.4f} vs Flex=${flex_usd:.4f} (saved ${std_usd - flex_usd:.4f})")
```

- **Worked example:** Comparing Vertex AI PayGo consumption tiers for `gemini-3.8-flash` (1M input / 200K output tokens, `adk_lab/pricing.json`):

| Tier | `generate_content` HTTP Headers | Endpoint & Model Rules | Expected `trafficType` | 1M In / 200K Out Cost |
| :--- | :--- | :--- | :--- | :---: |
| **Standard PayGo** | `X-Vertex-AI-LLM-Request-Type: shared` | `global` or regional; all GA models | `ON_DEMAND` | \$1.5000 |
| **Flex PayGo** | `+ X-Vertex-AI-LLM-Shared-Request-Type: flex`, `X-Server-Timeout: 600` | **`global` ONLY**; Gemini 3.x (`flex_supported=True`, NOT `gemini-4-argon`) | `ON_DEMAND_FLEX` | \$0.7500 (`50%` off) |
| **Priority PayGo** | `+ X-Vertex-AI-LLM-Shared-Request-Type: priority` | Eligible Priority PayGo models | `ON_DEMAND_PRIORITY` | Priority tariff |

- **Go deeper:** Review serving economics in [`06_serving_economics_simulator.ipynb`](../../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb), GCP consumption scaling in [`07_scale_on_gcp_serving_and_consumption.ipynb`](../../../../learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb), and live demos in [`demos/vertex-consumption-options`](../../../../demos/vertex-consumption-options/README.md) and [`demos/adk-model-routing`](../../../../demos/adk-model-routing/README.md).

## Architecture

```mermaid
flowchart LR
    W["TheLook Workload<br/>state['paygo_tier']"] --> CB["before_model_callback<br/>inject_consumption_tier_headers"]
    CB -->|"Standard / Flex (global) / Priority<br/>X-Vertex-AI-LLM-* Headers"| V["Vertex AI generate_content<br/>global endpoint"]
    V --> TT["Inspect usage_metadata.traffic_type<br/>ON_DEMAND / ON_DEMAND_FLEX / ON_DEMAND_PRIORITY"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution/agent.py
+++ m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/agent.py
@@ -1,55 +1,57 @@
-"""Lesson l03_4: Isolated AgentEngineSandboxCodeExecutor (Preview) & CloudRunSandboxCodeExecutor."""
+"""Lesson l03_5: Standard, Flex (global-only), and Priority PayGo HTTP headers on generate_content."""
 
 from __future__ import annotations
 
 import os
-from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.code_executors.agent_engine_sandbox_code_executor import (
-    AgentEngineSandboxCodeExecutor,
-)
-from google.adk.integrations.cloud_run import CloudRunSandboxCodeExecutor
+from google.adk.agents.callback_context import CallbackContext
+from google.adk.models.llm_request import LlmRequest
+from google.adk.models.llm_response import LlmResponse
+from google.genai import types
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
 
-
-def get_thelook_extract_sample() -> dict[str, Any]:
-    """Return a bounded TheLook category order-price extract for isolated Python analysis."""
-    return {
-        "dataset": "bigquery-public-data.thelook_ecommerce",
-        "categories": {
-            "Outerwear & Coats": [98.0, 129.5, 129.5, 164.0, 215.0],
-            "Jeans": [58.0, 74.0, 74.0, 89.5, 112.0],
-        },
-        "currency": "USD",
-    }
+TIER_HEADERS: dict[str, dict[str, str]] = {
+    "standard": {
+        "X-Vertex-AI-LLM-Request-Type": "shared",
+    },
+    "flex": {
+        "X-Vertex-AI-LLM-Request-Type": "shared",
+        "X-Vertex-AI-LLM-Shared-Request-Type": "flex",
+        "X-Server-Timeout": "600",
+    },
+    "priority": {
+        "X-Vertex-AI-LLM-Request-Type": "shared",
+        "X-Vertex-AI-LLM-Shared-Request-Type": "priority",
+    },
+}
 
 
-def build_cloud_run_sandbox_executor(
-    timeout_seconds: int = 300,
-    allow_egress: bool = False,
-) -> CloudRunSandboxCodeExecutor:
-    """Create a stateless Cloud Run container-local code execution sandbox."""
-    return CloudRunSandboxCodeExecutor(
-        timeout_seconds=timeout_seconds,
-        allow_egress=allow_egress,
-    )
+def inject_consumption_tier_headers(
+    callback_context: CallbackContext,
+    llm_request: LlmRequest,
+) -> LlmResponse | None:
+    """Attach Vertex AI PayGo HTTP headers for generate_content based on `state['paygo_tier']`."""
+    tier = str(callback_context.state.get("paygo_tier", "standard")).strip().lower()
+    tier_headers = dict(TIER_HEADERS.get(tier, TIER_HEADERS["standard"]))
+    if llm_request.config is None:
+        llm_request.config = types.GenerateContentConfig()
+    existing_opts = getattr(llm_request.config, "http_options", None)
+    merged = dict(getattr(existing_opts, "headers", None) or {})
+    merged.update(tier_headers)
+    llm_request.config.http_options = types.HttpOptions(headers=merged)
+    callback_context.state["applied_headers"] = dict(merged)
+    return None
 
 
-# Omit static `sandbox_resource_name` so ADK provisions isolated per-session sandboxes cleanly.
-sandbox_executor = AgentEngineSandboxCodeExecutor(
-    agent_engine_resource_name=(os.getenv("AGENT_ENGINE_RESOURCE_NAME") or "").strip() or None,
+root_agent = LlmAgent(
+    name="thelook_consumption_tier_analyst",
+    model=MODEL_ID,
+    description="Routes TheLook workloads across Standard, Flex, and Priority PayGo tiers.",
+    instruction=(
+        "Answer the TheLook analyst request concisely in 1-2 sentences, noting the active "
+        "PayGo tier (Standard, Flex, or Priority) and trafficType audit posture."
+    ),
+    before_model_callback=inject_consumption_tier_headers,
 )
-
-root_agent = LlmAgent(
-    name="thelook_sandbox_analyst",
-    model=MODEL_ID,
-    description="Runs isolated Python percentile analytics on TheLook extracts inside Agent Sandbox.",
-    instruction=(
-        "Call `get_thelook_extract_sample` to fetch the TheLook category order prices, compute "
-        "median order values for Outerwear & Coats and Jeans inside the isolated sandbox, and report concisely."
-    ),
-    code_executor=sandbox_executor,
-    tools=[get_thelook_extract_sample],
-)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Explicit `generate_content` Tier Header Map (`agent.py`):** `TIER_HEADERS` declares the exact Vertex AI PayGo HTTP headers (bypassing Provisioned Throughput via `X-Vertex-AI-LLM-Request-Type: shared` when targeting shared Flex/Priority pools).

```python
TIER_HEADERS: dict[str, dict[str, str]] = {
    "standard": {
        "X-Vertex-AI-LLM-Request-Type": "shared",
    },
    "flex": {
        "X-Vertex-AI-LLM-Request-Type": "shared",
        "X-Vertex-AI-LLM-Shared-Request-Type": "flex",
        "X-Server-Timeout": "600",
    },
    "priority": {
        "X-Vertex-AI-LLM-Request-Type": "shared",
        "X-Vertex-AI-LLM-Shared-Request-Type": "priority",
    },
}
```

2. **Dynamic Header Injection in `before_model_callback` (`agent.py`):** `inject_consumption_tier_headers` merges the selected tier headers into `llm_request.config.http_options` and records `applied_headers` in session state for deterministic auditing.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

def inject_consumption_tier_headers(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> LlmResponse | None:
    tier = str(callback_context.state.get("paygo_tier", "standard")).strip().lower()
    tier_headers = dict(TIER_HEADERS.get(tier, TIER_HEADERS["standard"]))
    if llm_request.config is None:
        llm_request.config = types.GenerateContentConfig()
    existing_opts = getattr(llm_request.config, "http_options", None)
    merged = dict(getattr(existing_opts, "headers", None) or {})
    merged.update(tier_headers)
    llm_request.config.http_options = types.HttpOptions(headers=merged)
    callback_context.state["applied_headers"] = dict(merged)
    return None
```

3. **Three-Tier Execution & `trafficType` Audit (`demo.py`):** `run_consumption_tiers_demo` executes Standard, Flex (verified on `global` + `gemini-3.8-flash`), and Priority turns, confirms every injected header in session state, checks live `usage_metadata.traffic_type` for downgrades, and computes exact USD savings via `adk_lab.usage.estimate_usage_cost`.

## Run It

```bash
# Live default on Google Cloud Vertex AI (hits global endpoint and inspects real trafficType)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/demo.py

# Deterministic offline CI mode (verifies headers, eligibility rules, and pricing math)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/demo.py --offline

# Inspect the consumption-tier analyst in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) validates three real misconfigurations:
1. Requesting Flex PayGo on **`gemini-4-argon`** (`flex_supported=False` in `pricing.json`) -> rejected immediately.
2. Requesting Flex PayGo on regional **`us-central1`** instead of **`global`** -> rejected immediately.
3. Passing `RunConfig(service_tier=ServiceTier.DEFERRED, streaming_mode=StreamingMode.SSE)` -> ADK `2.15` raises Pydantic `ValidationError` because deferred batching cannot stream SSE tokens.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=20)` (3 concise turns across Standard, Flex, and Priority).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.03 live on Vertex AI (`gemini-3.8-flash` on `global`).
- **Cleanup check:** No persistent cloud resources are provisioned; confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `validate_consumption_request(model, location, tier)` and `assert_traffic_type_not_downgraded(requested_tier, observed_traffic_type)`. Verify against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/exercise.py
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_5_consumption_tiers_and_model_routing/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l03_4_agent_sandbox_code_execution`](../l03_4_agent_sandbox_code_execution/README.md) (isolated code execution sandboxes).
- **Next lesson:** [`l04_1_agent_runtime_sessions`](../../m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/README.md) (`VertexAiSessionService` and `agentengine://` URIs).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | [Architecture 03](../../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) | [Cheatsheet 03](../../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md).

## Official Documentation

- [ADK Model Routing](https://adk.dev/agents/models/routing/)
- [ADK RunConfig Reference](https://adk.dev/runtime/runconfig/)
- [Vertex AI Consumption Options](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/deploy/consumption-options)
- [Standard PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/standard-paygo)
- [Flex PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/flex-paygo)
- [Priority PayGo](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/priority-paygo)
- [Provisioned Throughput Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/provisioned-throughput/overview)
- [Gemini 4 Argon Model Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-argon)

## Go Deeper

- [Serving Economics Simulator](../../../../learning/17-inference-optimization-and-serving/06_serving_economics_simulator.ipynb)
- [Scale on GCP: Serving and Consumption Tiers](../../../../learning/17-inference-optimization-and-serving/07_scale_on_gcp_serving_and_consumption.ipynb)
- [See Also: Vertex Consumption Options Demo](../../../../demos/vertex-consumption-options/README.md)
- [See Also: ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
