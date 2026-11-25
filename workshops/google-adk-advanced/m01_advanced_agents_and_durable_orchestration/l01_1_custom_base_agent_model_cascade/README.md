# Lesson l01_1: Custom `BaseAgent` 3-Tier Model Cascade

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Routing every TheLook analytics request straight to a flagship reasoning model (`gemini-4-argon` at \$4.00/1M input and \$20.00/1M output tokens) burns budget on routine SKU lookups and category checks that `gemini-3.5-flash-lite` (\$0.25/1M input, \$1.50/1M output) handles in a fraction of a second. Conversely, relying on an LLM router prompt adds an extra round-trip and can silently misroute complex cohort attribution queries.

Subclassing ADK `2.15`'s **`BaseAgent`** lets you own the exact Python async control loop in `_run_async_impl(self, ctx: InvocationContext)`. You run `gemini-3.5-flash-lite` first, buffer its events, inspect an explicit escalation sentinel (`ESCALATE_FLASH` / `ESCALATE_PRO`), commit the winning tier and escalation trace to session state via `EventActions(state_delta=...)`, and escalate to `gemini-3.8-flash` or `gemini-4-argon` only when required.

## Learning Objectives

1. Subclass `google.adk.agents.BaseAgent` with typed Pydantic child fields (`lite_agent`, `flash_agent`, `pro_agent`) and register all children in `sub_agents=[...]`.
2. Buffer child agent events inside `_run_async_impl` so intermediate escalation markers are suppressed while the winning tier's final response streams cleanly.
3. Persist custom orchestration metadata (`selected_tier`, `cascade_trace`) via `Event(author=self.name, actions=EventActions(state_delta=...))` rather than mutating `ctx.session.state` directly.
4. Size blended multi-tier cascade economics against all-Pro serving using `adk_lab/pricing.json` rates.

## 🧠 Intuition First

### Cost-Bounded Model Cascades

- **What it does:** Attempts the cheapest capable model first (`gemini-3.5-flash-lite`), escalates to `gemini-3.8-flash` on `ESCALATE_FLASH`, and escalates to `gemini-4-argon` only on `ESCALATE_PRO`.
- **Why you care:** Across realistic enterprise analytics traffic where 75% of questions are straightforward lookups, 20% need standard synthesis, and 5% require deep multi-quarter attribution, a 3-tier cascade cuts blended token spend by more than 85% while keeping flagship quality on hard turns.
- **Knob to turn:** Tighten or loosen each tier's escalation criteria and enforce a hard `max_tier` cap for budget-constrained tenants.
- **Python intuition:**

```python
# illustrative
rates_per_1m = {"lite": (0.25, 1.50), "flash": (0.75, 3.75), "pro": (4.00, 20.00)}
mix = {"lite": 0.75, "flash": 0.20, "pro": 0.05}
blended_10k = sum(
    10_000 * share * ((2000 * pin + 500 * pout) / 1_000_000)
    for tier, share in mix.items()
    for pin, pout in [rates_per_1m[tier]]
)
all_pro_10k = 10_000 * ((2000 * 4.00 + 500 * 20.00) / 1_000_000)
print(f"blended=${blended_10k:.2f} vs all_pro=${all_pro_10k:.2f} ({1 - blended_10k / all_pro_10k:.1%} saved)")
```

- **Worked example:** 10,000 TheLook analyst queries (2,000 input tokens / 500 output tokens each, using dated rates from `adk_lab/pricing.json`):

| Routing Strategy | Lite Share | Flash Share | Pro Share | 10,000-Query Cost | Savings vs. All-Pro |
| :--- | :---: | :---: | :---: | :---: | :---: |
| All `gemini-4-argon` | 0% | 0% | 100% | \$180.00 | 0.0% |
| 2-tier Flash -> Argon | 0% | 90% | 10% | \$48.38 | 73.1% |
| 3-tier Cascade (`l01_1`) | 75% | 20% | 5% | \$25.13 | 86.0% |

- **Go deeper:** Review multi-agent coordination patterns in [`04_multi_agent_patterns.ipynb`](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) and model routing experiments in [`demos/adk-model-routing`](../../../../demos/adk-model-routing/README.md).

## Architecture

```mermaid
flowchart LR
    U["TheLook Analyst Query"] --> C["TheLookCascadeAgent<br/>Custom BaseAgent"]
    C --> L["thelook_lite_analyst<br/>gemini-3.5-flash-lite"]
    L -->|"Direct answer"| OUT["Emit state_delta + Final Response"]
    L -->|"ESCALATE_FLASH"| F["thelook_flash_analyst<br/>gemini-3.8-flash"]
    F -->|"Direct answer"| OUT
    F -->|"ESCALATE_PRO"| P["thelook_pro_analyst<br/>gemini-4-argon"]
    P -->|"Executive cohort LTV report"| OUT
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- /dev/null
+++ m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/agent.py
@@ -0,0 +1,90 @@
+"""Lesson l01_1: Custom BaseAgent implementing a 3-tier Vertex AI model cascade."""
+
+from __future__ import annotations
+
+import os
+from collections.abc import AsyncGenerator
+
+from google.adk.agents import BaseAgent, InvocationContext, LlmAgent
+from google.adk.events import Event, EventActions
+
+LITE_MODEL = os.getenv("GEMINI_LITE_MODEL", "").strip() or "gemini-3.5-flash-lite"
+FLASH_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "").strip() or "gemini-4-argon"
+
+lite_analyst = LlmAgent(
+    name="thelook_lite_analyst",
+    model=LITE_MODEL,
+    instruction=(
+        "[TIER:LITE] Answer simple TheLook catalog lookups concisely. "
+        "If the request asks for multi-step KPI reasoning or cohort elasticity, reply strictly with ESCALATE_FLASH."
+    ),
+)
+
+flash_analyst = LlmAgent(
+    name="thelook_flash_analyst",
+    model=FLASH_MODEL,
+    instruction=(
+        "[TIER:FLASH] Answer standard TheLook SQL and category KPI synthesis queries. "
+        "If the request asks for multi-quarter cohort LTV elasticity or executive anomaly attribution, reply strictly with ESCALATE_PRO."
+    ),
+)
+
+pro_analyst = LlmAgent(
+    name="thelook_pro_analyst",
+    model=PRO_MODEL,
+    instruction=(
+        "[TIER:PRO] Provide a rigorous executive TheLook cohort LTV elasticity breakdown "
+        "comparing Outerwear & Coats versus Jeans with concrete actionable recommendations."
+    ),
+)
+
+
+class TheLookCascadeAgent(BaseAgent):
+    """Deterministic 3-tier model cascade (Flash-Lite -> Flash -> Argon) with persisted state_delta."""
+
+    lite_agent: LlmAgent
+    flash_agent: LlmAgent
+    pro_agent: LlmAgent
+
+    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
+        trace: list[str] = []
+        tiers = (
+            ("lite", self.lite_agent, "ESCALATE_FLASH"),
+            ("flash", self.flash_agent, "ESCALATE_PRO"),
+        )
+        for stage, tier_agent, marker in tiers:
+            trace.append(stage)
+            buffered = [ev async for ev in tier_agent.run_async(ctx)]
+            text = "".join(
+                part.text
+                for ev in buffered
+                if ev.content and ev.content.parts
+                for part in ev.content.parts
+                if getattr(part, "text", None)
+            )
+            if marker not in text:
+                yield Event(
+                    author=self.name,
+                    actions=EventActions(state_delta={"selected_tier": stage, "cascade_trace": list(trace)}),
+                )
+                for ev in buffered:
+                    yield ev
+                return
+        trace.append("pro")
+        yield Event(
+            author=self.name,
+            actions=EventActions(state_delta={"selected_tier": "pro", "cascade_trace": list(trace)}),
+        )
+        async for ev in self.pro_agent.run_async(ctx):
+            yield ev
+
+
+root_agent = TheLookCascadeAgent(
+    name="thelook_model_cascade",
+    description="Deterministic 3-tier Vertex AI model cascade for TheLook Stage 3 analytics.",
+    lite_agent=lite_analyst,
+    flash_agent=flash_analyst,
+    pro_agent=pro_analyst,
+    sub_agents=[lite_analyst, flash_analyst, pro_analyst],
+)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

1. **Three Distinct Vertex AI Model Tiers (`agent.py`):** Each tier declares its own model constant (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-4-argon`) and a deterministic instruction tag (`[TIER:LITE]`, `[TIER:FLASH]`, `[TIER:PRO]`).

```python
from google.adk.agents import BaseAgent, InvocationContext, LlmAgent
from google.adk.events import Event, EventActions

LITE_MODEL = os.getenv("GEMINI_LITE_MODEL", "gemini-3.5-flash-lite")
FLASH_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "gemini-4-argon")
```

2. **Buffered Escalation with Persisted `state_delta` (`agent.py`):** `TheLookCascadeAgent` buffers each candidate tier's events, checks for the escalation marker, and emits an explicit `EventActions(state_delta=...)` before yielding the winning response.

```python
class TheLookCascadeAgent(BaseAgent):
    lite_agent: LlmAgent
    flash_agent: LlmAgent
    pro_agent: LlmAgent

    async def _run_async_impl(self, ctx: InvocationContext):
        trace: list[str] = []
        tiers = (
            ("lite", self.lite_agent, "ESCALATE_FLASH"),
            ("flash", self.flash_agent, "ESCALATE_PRO"),
        )
        for stage, tier_agent, marker in tiers:
            trace.append(stage)
            buffered = [ev async for ev in tier_agent.run_async(ctx)]
            text = "".join(
                part.text
                for ev in buffered
                if ev.content and ev.content.parts
                for part in ev.content.parts
                if getattr(part, "text", None)
            )
            if marker not in text:
                yield Event(
                    author=self.name,
                    actions=EventActions(state_delta={"selected_tier": stage, "cascade_trace": list(trace)}),
                )
                for ev in buffered:
                    yield ev
                return
```

3. **Explicit `sub_agents` Registration (`agent.py`):** Registering `sub_agents=[lite_analyst, flash_analyst, pro_analyst]` ensures `adk web`, live Vertex AI `global` endpoint binding, and `adk_lab.offline.patch_agent_models` discover all three child agents.

```python
root_agent = TheLookCascadeAgent(
    name="thelook_model_cascade",
    description="Deterministic 3-tier Vertex AI model cascade for TheLook Stage 3 analytics.",
    lite_agent=lite_analyst,
    flash_agent=flash_analyst,
    pro_agent=pro_analyst,
    sub_agents=[lite_analyst, flash_analyst, pro_analyst],
)
```

## Run It

```bash
# Live default on Google Cloud Vertex AI (requires GOOGLE_CLOUD_PROJECT + ADC)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/demo.py --offline

# Inspect the custom BaseAgent tree in ADK Web UI (loopback only)
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000 workshops/google-adk-advanced
```

## Break-It

Stage 5 (`run_break_it`) constructs a `_DirectStateMutatingAgent` that assigns `ctx.session.state["selected_tier"] = "lite_lost_on_persist"` directly inside `_run_async_impl` without emitting `EventActions(state_delta=...)`. Re-fetching the session with `session_service.get_session()` confirms the key is missing from persisted storage—proving why every custom `BaseAgent` must commit state deltas through yielded `Event` actions.

## Cost and Cleanup

- **LLM guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=20)` (the full 3-tier escalation path uses 3 LLM calls plus 1 lightweight Stage 5 probe).
- **Measured cost:** \$0.00 offline; \$0.01–\$0.03 live on Vertex AI (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, and `gemini-4-argon` automatically routed to Vertex AI `global`).
- **Cleanup check:** No persistent cloud resources are created; verify zero active ledger entries with:

```bash
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `build_budget_aware_cascade(max_tier: str = "pro")` so that setting `max_tier="flash"` stops escalation after the Flash tier and records `state_delta={"selected_tier": "flash", "capped": True}` without calling `gemini-4-argon`. Verify your implementation and compare with `solution.py`:

```bash
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/exercise.py
uv run --directory workshops/google-adk-advanced python m01_advanced_agents_and_durable_orchestration/l01_1_custom_base_agent_model_cascade/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`google-adk-intermediate` Stage 2 Capstone](../../../google-adk-intermediate/m06_capstone/l06_1_daily_kpi_workflow/README.md) (guarded daily KPI workflow).
- **Next lesson:** [`l01_2_durable_resumable_graphs`](../l01_2_durable_resumable_graphs/README.md) (checkpointing suspended `Workflow` graphs across process restarts).
- **Companion Reference Hubs:** [Module 01 Overview](../README.md) | [Lecture 01](../../lectures/01_custom_base_agents_durable_resumability_and_hitl.md) | [Architecture 01](../../architectures/01_custom_base_agent_and_durable_resumability_topology.md) | [Cheatsheet 01](../../cheatsheets/01_app_runconfig_resumability_and_base_agent.md).

## Official Documentation

- [ADK Custom Agents (`BaseAgent`)](https://adk.dev/agents/custom-agents/)
- [ADK Model Routing](https://adk.dev/agents/models/routing/)
- [Gemini 4 Argon Model Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-argon)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [See Also: ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
