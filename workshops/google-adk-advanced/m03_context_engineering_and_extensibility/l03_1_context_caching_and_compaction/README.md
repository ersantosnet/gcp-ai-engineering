# Lesson l03_1: Context Caching and Sliding-Window Events Compaction

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI Context Cache

## Why This Matters

Enterprise TheLook analysts rely on a large, shared Data Dictionary and Merchandising Governance Handbook (`> 4,096` tokens) attached to every session turn. Re-sending that static prefix uncached across hundreds of multi-turn analyst sessions multiplies input token bills and Time-to-First-Token (TTFT), while unbounded multi-turn conversation logs steadily inflate prompt windows until latency and cost degrade.

ADK `2.15` addresses both problems declaratively on **`App`**: **`ContextCacheConfig(cache_intervals=5, ttl_seconds=600, min_tokens=4096)`** caches static prefixes on Vertex AI (90% PayGo cached-input discount; 10:1 Provisioned Throughput burndown on Gemini 3.x and 20:1 on Gemini 4), and **`EventsCompactionConfig(compaction_interval=3, overlap_size=1)`** summarizes completed turn windows into compact session events automatically. In offline CI mode, `ScriptedLlm` reports **0 cached tokens** (never fabricating fake cache hits), while executing real sliding-window compaction after Turn 3.

## Learning Objectives

1. Attach `ContextCacheConfig` and `EventsCompactionConfig` (`google.adk.apps.app`) to an ADK `App` wrapping a `> 4,096`-token TheLook Governance Handbook.
2. Verify real sliding-window compaction events (`event.actions.compaction`) emitted into `session.events` after 3 invocations.
3. Measure honest cached token counts (`usage_metadata.cached_content_token_count`) in live Vertex AI runs while enforcing zero fabrication (`0` cached tokens) in `--offline` mode.
4. Compute multi-turn PayGo savings (90% cached input discount) and model-specific PT burndown ratios (`0.1` Gemini 3.x vs. `0.05` Gemini 4) via `adk_lab.usage`.

## 🧠 Intuition First

### Static Prefix Caching + Bounded History Windows

- **What it does:** Keeps large static instructions pinned in Vertex AI KV cache across turns (`ContextCacheConfig`) while periodically folding older conversation turns into a single summary event (`EventsCompactionConfig`).
- **Why you care:** Prevents quadratic multi-turn token growth and cuts input spend by up to 90% on cache hits without shrinking domain policy fidelity.
- **Knob to turn:** Set `min_tokens=4096`, tune `ttl_seconds` to match average analyst session duration, and keep dynamic timestamps or UUIDs OUT of the system prompt prefix.
- **Python intuition:**

```python
# illustrative
def pt_effective_input(uncached: int, cached: int, ratio: float) -> float:
    return uncached + cached * ratio

print("Gemini 3.x (10:1):", pt_effective_input(2_000, 8_000, 0.1))
print("Gemini 4   (20:1):", pt_effective_input(2_000, 8_000, 0.05))
```

- **Worked example:** 10-turn analyst session with 10,000 input tokens/turn (8,000 static cached handbook tokens + 2,000 dynamic tokens) and 200 output tokens/turn using `adk_lab/pricing.json`:

| Model | Uncached 10-Turn PayGo | Cached 10-Turn PayGo (90% off cached hits) | PT Cached Burndown Ratio | Effective PT Input Tokens / Hit |
| :--- | :---: | :---: | :---: | :---: |
| `gemini-3.8-flash` | \$0.0825 | \$0.0339 | `10:1` (`0.1`) | `2,800` |
| `gemini-4-argon` | \$0.4400 | \$0.1808 | `20:1` (`0.05`) | `2,400` |

- **Go deeper:** Review prompt caching economics in [`05_caching_layout_and_cost.ipynb`](../../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb), context engineering patterns in [`04_context_engineering.ipynb`](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb), and live benchmarks in [`demos/adk-context-caching`](../../../../demos/adk-context-caching/README.md).

## Architecture

```mermaid
flowchart LR
    T1["Turns 1–3<br/>TheLook Governance Queries"] --> APP["App<br/>thelook_context_engineering_app"]
    APP --> CC["ContextCacheConfig<br/>min_tokens=4096, ttl=600s"]
    CC --> V["Vertex AI Context Cache<br/>90% cached-input discount"]
    APP --> EC["EventsCompactionConfig<br/>interval=3, overlap=1"]
    EC --> S["Session Event Log<br/>Compacted Summary Event"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/agent.py
+++ m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l02_4: RemoteA2aAgent coordinator with lazy Google Cloud AgentRegistry resolution."""
+"""Lesson l03_1: Vertex AI ContextCacheConfig (>4,096 tokens) and EventsCompactionConfig."""
 
 from __future__ import annotations
@@ -6,48 +6,40 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
-from google.adk.integrations.agent_registry import AgentRegistry
+from google.adk.apps.app import App, ContextCacheConfig, EventsCompactionConfig
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-DEFAULT_A2A_CARD_URL = (
-    os.getenv("A2A_AGENT_CARD_URL", "").strip()
-    or "http://127.0.0.1:8001/.well-known/agent-card.json"
+
+THELOOK_GOVERNANCE_HANDBOOK = "\n".join(
+    [
+        f"Policy Rule TL-{idx:03d}: For TheLook e-commerce analytics over "
+        f"`bigquery-public-data.thelook_ecommerce` partition slice {idx}, completed revenue "
+        f"must filter `status = 'Complete'`, cap scan volume via `maximum_bytes_billed`, "
+        f"mask customer email/PII before escalation, and benchmark category gross margin "
+        f"against Outerwear & Coats (target 46.5%) and Jeans (target 41.0%) within 30-day return SLAs."
+        for idx in range(1, 240)
+    ]
 )
 
-remote_fx_specialist = RemoteA2aAgent(
-    name="thelook_fx_specialist",
-    agent_card=DEFAULT_A2A_CARD_URL,
-    description="Remote A2A FX conversion specialist for TheLook regional revenue.",
+root_agent = LlmAgent(
+    name="thelook_handbook_advisor",
+    model=MODEL_ID,
+    description="Answers TheLook merchandising governance questions using a cached >4,096-token handbook.",
+    instruction=(
+        "Answer concisely in 2 sentences grounded exclusively in the TheLook Analytics "
+        f"Governance Handbook below:\n\n{THELOOK_GOVERNANCE_HANDBOOK}"
+    ),
 )
 
-
-def build_registry_coordinator(
-    project_id: str,
-    location: str,
-    agent_resource_name: str,
-) -> LlmAgent:
-    """Resolve a remote A2A specialist dynamically via Google Cloud Agent Registry at runtime."""
-    registry = AgentRegistry(project_id=project_id, location=location)
-    remote_agent = registry.get_remote_a2a_agent(agent_resource_name)
-    return LlmAgent(
-        name="thelook_global_revenue_coordinator",
-        model=MODEL_ID,
-        description="Coordinates TheLook global revenue analysis and delegates FX conversion over A2A.",
-        instruction=(
-            "Answer TheLook global revenue questions and delegate regional FX conversions "
-            "to the registered A2A specialist."
-        ),
-        sub_agents=[remote_agent],
-    )
-
-
-root_agent = LlmAgent(
-    name="thelook_global_revenue_coordinator",
-    model=MODEL_ID,
-    description="Coordinates TheLook global revenue reporting and delegates FX conversions to `thelook_fx_specialist`.",
-    instruction=(
-        "Answer TheLook revenue questions and delegate currency conversions to `thelook_fx_specialist`. "
-        "Include the Agent Registry URN context and converted currency figure concisely."
+app = App(
+    name="thelook_context_engineering_app",
+    root_agent=root_agent,
+    context_cache_config=ContextCacheConfig(
+        cache_intervals=5,
+        ttl_seconds=600,
+        min_tokens=4_096,
     ),
-    sub_agents=[remote_fx_specialist],
+    events_compaction_config=EventsCompactionConfig(
+        compaction_interval=3,
+        overlap_size=1,
+    ),
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Static `> 4,096`-Token Governance Prefix (`agent.py`):** `THELOOK_GOVERNANCE_HANDBOOK` generates a deterministic static policy corpus exceeding the `4,096`-token Vertex AI explicit caching threshold without dynamic timestamps.

```python
from google.adk.agents import LlmAgent
from google.adk.apps.app import App, ContextCacheConfig, EventsCompactionConfig

root_agent = LlmAgent(
    name="thelook_handbook_advisor",
    model=MODEL_ID,
    description="Answers TheLook merchandising governance questions using a cached >4,096-token handbook.",
    instruction=(
        "Answer concisely in 2 sentences grounded exclusively in the TheLook Analytics "
        f"Governance Handbook below:\n\n{THELOOK_GOVERNANCE_HANDBOOK}"
    ),
)
```

2. **Declarative Caching & Compaction on `App` (`agent.py`):** Note that `EventsCompactionConfig` is imported from `google.adk.apps.app` and shares `root_agent`'s model automatically when `summarizer=None`.

```python
app = App(
    name="thelook_context_engineering_app",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        cache_intervals=5,
        ttl_seconds=600,
        min_tokens=4_096,
    ),
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=3,
        overlap_size=1,
    ),
)
```

3. **Zero Fabrication & Real Compaction Verification (`demo.py`):** `run_caching_and_compaction_demo` executes 3 turns, asserts `len(compaction_events) >= 1` in `session.events`, confirms `cached_tokens == 0` offline, and measures real `cached_content_token_count` + `estimate_usage_cost` savings in live mode.

## Run It

```bash
# Live default on Google Cloud Vertex AI (measures real cached_content_token_count on Turn 2+)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/demo.py

# Deterministic offline CI mode (verifies compaction with 0 fabricated cache tokens)
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/demo.py --offline

# Inspect the context-engineered app in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) demonstrates prefix-invalidation failure: prepending a per-turn timestamp (`Timestamp: 2026-11-25T01:00:01Z` vs. `01:00:09Z`) makes consecutive system prefixes non-identical, dropping Vertex AI cache hits to 0%. Always place static handbooks first in `system_instruction` and pass per-request metadata inside user messages or session state.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` sets `RunConfig(max_llm_calls=20)` (3 user turns + 1 compaction summary call = 4 LLM calls).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.03 live on Vertex AI. Explicit context caches expire automatically after `ttl_seconds=600` (10 min).
- **Cleanup check:** Confirm zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `estimate_context_cache_savings(prompt_tokens, cached_tokens, turns, model)` using `adk_lab.usage.estimate_usage_cost` and `compute_pt_burndown_tokens`. Verify against `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/exercise.py
uv run --directory workshops/google-adk-advanced python m03_context_engineering_and_extensibility/l03_1_context_caching_and_compaction/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l02_4_a2a_client_via_agent_registry`](../../m02_protocols_openapi_mcp_a2a/l02_4_a2a_client_via_agent_registry/README.md) (A2A discovery via Agent Registry).
- **Next lesson:** [`l03_2_plugins_and_bigquery_agent_analytics`](../l03_2_plugins_and_bigquery_agent_analytics/README.md) (global `BasePlugin` hooks, `BigQueryAgentAnalyticsPlugin` -> `agent_events`, and `ToolCallIntegrityPlugin`).
- **Companion Reference Hubs:** [Module 03 Overview](../README.md) | [Lecture 03](../../lectures/03_context_engineering_plugins_sandboxes_and_consumption_tiers.md) | [Architecture 03](../../architectures/03_context_cache_plugins_sandbox_and_paygo_topology.md) | [Cheatsheet 03](../../cheatsheets/03_context_cache_consumption_tiers_and_builtin_plugins.md).

## Official Documentation

- [ADK Context Caching](https://adk.dev/context/caching/)
- [ADK Events Compaction](https://adk.dev/context/compaction/)
- [Vertex AI Context Caching Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/context-cache/context-cache-overview)

## Go Deeper

- [Context Engineering Foundations](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb)
- [Caching Layout and Cost Economics](../../../../learning/12-prompt-and-context-engineering/05_caching_layout_and_cost.ipynb)
- [See Also: ADK Context Caching Demo](../../../../demos/adk-context-caching/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
