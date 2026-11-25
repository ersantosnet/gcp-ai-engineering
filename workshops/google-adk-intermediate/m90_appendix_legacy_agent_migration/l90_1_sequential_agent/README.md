# Lesson l90_1: Legacy `SequentialAgent` and Migration to `Workflow`

> **Estimated time:** 20 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) | **Status:** Legacy Migration Reference (`DeprecationWarning` allowlisted)

> [!WARNING]
> **Deprecated API Notice:** `SequentialAgent` emits a `DeprecationWarning` on instantiation in ADK `2.15.0`. Use this lesson strictly for migrating existing ADK 1.x pipelines to [`l01_1_sequential_workflow`](../../m01_workflow_graphs/l01_1_sequential_workflow/README.md).

## Why This Matters

Many teams still run ADK 1.x `SequentialAgent` pipelines in production that chain `LlmAgent` steps via `output_key` and `{placeholder}` state templating. Knowing how `SequentialAgent` passes state—and how to swap it mechanically for `google.adk.workflow.Workflow(edges=[("START", step1, step2)])` without changing a single prompt or `output_key`—lets you eliminate deprecation warnings and unlock retries, timeouts, and conditional routes.

## Learning Objectives

1. Inspect a minimal legacy `SequentialAgent` (`category_agent -> brief_agent`) sharing state via `output_key="top_category"`.
2. Observe ADK `2.15.0`'s exact caller-line `DeprecationWarning` emitted when `SequentialAgent` is instantiated.
3. Replace `SequentialAgent(sub_agents=[a, b])` with `Workflow(edges=[("START", a, b)])` while keeping `{top_category}` templating intact.
4. Understand the `BaseAgent` vs. `BaseNode` inheritance shift when nesting workflows inside a coordinator (`LlmAgent(tools=[wf])` rather than `sub_agents=[wf]`).

## 🧠 Intuition First

### Drop-In Linear Graph Migration

- **What it does:** `SequentialAgent` runs each agent in `sub_agents` in order, sharing one session `state` dictionary. ADK `2.15.0`'s `Workflow(edges=[("START", a, b)])` executes the exact same linear order while letting you mix plain Python `@node` functions, `RetryConfig`, and `RoutingMap` branches into the same graph.
- **Why you care:** Migrating early keeps your codebase ready for ADK 3.x and lets you replace brittle prompt-only glue steps with deterministic Python BigQuery extractors.
- **Knob to turn:** Swap `SequentialAgent(name=..., sub_agents=[a, b])` for `Workflow(name=..., edges=[("START", a, b)])` and wrap any parent coordinator call in `LlmAgent(tools=[wf])`.
- **Python intuition:**

```python
# illustrative
# Before (ADK 1.x — emits DeprecationWarning)
# root_agent = SequentialAgent(name="pipe", sub_agents=[category_agent, brief_agent])
# After (ADK 2.15 — warning-free)
root_agent = Workflow(name="pipe", edges=[("START", category_agent, brief_agent)])
```

- **Worked example:** Side-by-side comparison of legacy `SequentialAgent` vs. modern `Workflow`:

| Attribute | Legacy `SequentialAgent` (`l90_1`) | Modern `Workflow` (`l01_1`) |
| :--- | :--- | :--- |
| Import path | `from google.adk.agents import SequentialAgent` | `from google.adk.workflow import Workflow` |
| Topology declaration | `sub_agents=[category_agent, brief_agent]` | `edges=[("START", category_agent, brief_agent)]` |
| State passing (`output_key`) | `output_key="top_category"` -> `{top_category}` | Identical + `@node(parameter_binding="state")` |
| `DeprecationWarning` | Emitted on instantiation | None (`0` warnings) |

- **Go deeper:** Review [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) and [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
flowchart LR
    U["User Prompt"] --> LEG["SequentialAgent (Deprecated)<br/>legacy_thelook_sequential_pipeline"]
    LEG --> A1["thelook_category_finder<br/>output_key = top_category"]
    A1 --> A2["thelook_category_brief<br/>reads top_category"]
    A2 --> OUT["Quarterly Sales Brief"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- /dev/null
+++ m90_appendix_legacy_agent_migration/l90_1_sequential_agent/agent.py
@@ -0,0 +1,36 @@
+"""Appendix l90_1: Legacy SequentialAgent pipeline (intentionally deprecated; migrate to Workflow)."""
+
+from __future__ import annotations
+
+import os
+
+from google.adk.agents import LlmAgent, SequentialAgent
+
+MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+
+category_agent = LlmAgent(
+    name="thelook_category_finder",
+    model=MODEL_ID,
+    description="Identifies the top TheLook e-commerce product category.",
+    instruction=(
+        "ROLE:CATEGORY_FINDER Identify the top TheLook revenue category and return ONLY "
+        "the category name."
+    ),
+    output_key="top_category",
+)
+
+brief_agent = LlmAgent(
+    name="thelook_category_brief",
+    model=MODEL_ID,
+    description="Summarizes quarterly sales drivers for the selected TheLook category.",
+    instruction=(
+        "ROLE:CATEGORY_BRIEF Summarize why {top_category} leads TheLook quarterly sales "
+        "in two concise sentences."
+    ),
+)
+
+root_agent = SequentialAgent(
+    name="legacy_thelook_sequential_pipeline",
+    description="Deprecated ADK 1.x SequentialAgent example for migration reference.",
+    sub_agents=[category_agent, brief_agent],
+)
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` intentionally instantiates `SequentialAgent` at module scope so ADK `2.15.0` emits the exact deprecation warning audited by the workshop test suite:

```python
from google.adk.agents import LlmAgent, SequentialAgent
```

```python
category_agent = LlmAgent(
    name="thelook_category_finder",
    model=MODEL_ID,
    description="Identifies the top TheLook e-commerce product category.",
    instruction=(
        "ROLE:CATEGORY_FINDER Identify the top TheLook revenue category and return ONLY "
        "the category name."
    ),
    output_key="top_category",
)
```

```python
root_agent = SequentialAgent(
    name="legacy_thelook_sequential_pipeline",
    description="Deprecated ADK 1.x SequentialAgent example for migration reference.",
    sub_agents=[category_agent, brief_agent],
)
```

## Run It

```bash
# Run offline and observe the expected SequentialAgent DeprecationWarning
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_1_sequential_agent/demo.py --offline

# Live mode on Google Cloud (optional; not on live_smoke.txt because deprecated)
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_1_sequential_agent/demo.py

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) constructs the drop-in ADK `2.15.0` `Workflow(edges=[("START", category_agent, brief_agent)])` replacement and highlights why `SequentialAgent` cannot express conditional routes or dynamic parallel workers without refactoring to `Workflow`.

## Cost and Cleanup

- **Offline-first appendix:** Appendix lessons are excluded from `tests/live_smoke.txt` so CI verifies migration parity at \$0.00 cost.
- **LLM cap:** `RunConfig(max_llm_calls=12)` caps live calls if run manually.
- **Cleanup check:**

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `migrate_sequential_to_workflow(name, steps)` returning a warning-free `Workflow`. Verify with:

```bash
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_1_sequential_agent/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l06_1_daily_kpi_workflow`](../../m06_capstone/l06_1_daily_kpi_workflow/README.md) (and modern counterpart [`l01_1_sequential_workflow`](../../m01_workflow_graphs/l01_1_sequential_workflow/README.md))
- **Next lesson:** [`l90_2_parallel_agent`](../l90_2_parallel_agent/README.md)
- **Companion hubs:** [Cheatsheet 06](../../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) · [Lecture 06](../../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md)

## Official Documentation

- [ADK Sequential Agents (Legacy)](https://adk.dev/agents/workflow-agents/sequential-agents/)
- [ADK Workflow Agents Overview](https://adk.dev/agents/workflow-agents/)
- [ADK 2.0 Migration Guide](https://adk.dev/get-started/migrate/)
- [ADK Graphs Overview](https://adk.dev/graphs/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
