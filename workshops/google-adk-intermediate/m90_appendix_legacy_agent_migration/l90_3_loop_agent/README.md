# Lesson l90_3: Legacy `LoopAgent` (`exit_loop`) and Migration to Cyclic `Workflow`

> **Estimated time:** 25 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) | **Status:** Legacy Migration Reference (`DeprecationWarning` allowlisted)

> [!WARNING]
> **Deprecated API Notice:** `LoopAgent` and `SequentialAgent` emit `DeprecationWarning` on instantiation in ADK `2.15.0`. Migrate iterative refinement loops to [`l01_5_loops_and_self_correction`](../../m01_workflow_graphs/l01_5_loops_and_self_correction/README.md).

## Why This Matters

The most frequent bug in legacy ADK 1.x `LoopAgent` pipelines—present in this workshop's original `loop_agent_00_deprecated` lesson—is forgetting to register ADK's built-in `exit_loop` tool (`from google.adk.tools import exit_loop`). Without `exit_loop` (which sets `tool_context.actions.escalate = True`), `LoopAgent` never exits early and wastes tokens burning through every iteration up to `max_iterations`. Even with `exit_loop` fixed, ADK `2.15.0`'s cyclic `Workflow` with deterministic Python critics (`Event(route="revise" | "approved")`) is strictly cleaner, testable, and warning-free.

## Learning Objectives

1. Fix the classic legacy `LoopAgent` runaway bug by registering `from google.adk.tools import exit_loop` on `critic_sql_agent` and setting `output_key="sql_draft"` so refined SQL persists across passes.
2. Observe ADK `2.15.0` caller-line `DeprecationWarning`s from `LoopAgent` and `SequentialAgent`.
3. Verify that `exit_loop` emits `event.actions.escalate = True` and stops iteration early (`< max_iterations=4`).
4. Migrate `LoopAgent` + `exit_loop` to a cyclic `Workflow` driven by deterministic `Event(route=...)` transitions (noting that `Workflow` ignores `escalate=True`).

## 🧠 Intuition First

### `exit_loop` (`escalate=True`) vs. `Event(route=...)`

- **What it does:** Inside a legacy `LoopAgent`, calling `exit_loop` sets `tool_context.actions.escalate = True`, signaling the loop wrapper to break out immediately. Inside an ADK `2.15.0` cyclic `Workflow`, `escalate` is ignored; instead, a deterministic critic node emits `Event(route="approved")` or `Event(route="revise")` into a `RoutingMap`.
- **Why you care:** Keeping the stop condition in a deterministic Python node (such as BigQuery's free dry-run byte check in `l01_5`) guarantees the loop terminates on objective criteria rather than relying on the LLM to remember to call `exit_loop`.
- **Knob to turn:** Always pair `output_key="sql_draft"` on the refiner agent so the next iteration critiques the *updated* SQL instead of re-reading Draft 1 forever.
- **Python intuition:**

```python
# illustrative
# Legacy LoopAgent stop signal: tool_context.actions.escalate = True (via exit_loop)
# Modern Workflow stop signal:  return Event(route="approved" if is_valid else "revise")
```

- **Worked example:** Comparing broken legacy `LoopAgent`, fixed `LoopAgent` (`exit_loop`), and modern cyclic `Workflow`:

| Implementation | Iterations Executed (`max=4`) | Stop Signal | Deterministic Cost Check? | `DeprecationWarning` |
| :--- | :-: | :--- | :-: | :-: |
| Legacy `LoopAgent` without `exit_loop` (Break-It) | 4 (always burns cap) | Exhausts `max_iterations` | No | Yes |
| Fixed `LoopAgent` with `exit_loop` (`l90_3`) | 2 (early exit) | `event.actions.escalate=True` | LLM-only | Yes |
| Cyclic `Workflow` + dry-run critic (`l01_5`) | 2 (deterministic) | `Event(route="approved")` | Yes (BigQuery dry run) | None |

- **Go deeper:** Review [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) and [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb).

## Architecture

```mermaid
flowchart LR
    D["thelook_sql_drafter<br/>output_key = sql_draft"] --> L["LoopAgent (Deprecated)<br/>max_iterations = 4"]
    L --> C["thelook_sql_critic<br/>tools = exit_loop"]
    C -->|"Missing LIMIT"| L
    C -->|"Calls exit_loop<br/>escalate = True"| OUT["Approved SQL Query"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m90_appendix_legacy_agent_migration/l90_2_parallel_agent/agent.py
+++ m90_appendix_legacy_agent_migration/l90_3_loop_agent/agent.py
@@ -1,3 +1,3 @@
-"""Appendix l90_2: Legacy ParallelAgent + SequentialAgent fan-out (deprecated; migrate to Workflow)."""
+"""Appendix l90_3: Legacy LoopAgent with built-in exit_loop tool (deprecated; migrate to Workflow)."""
 
 from __future__ import annotations
@@ -5,43 +5,42 @@
 import os
 
-from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
+from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent
+from google.adk.tools import exit_loop
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 
-revenue_branch = LlmAgent(
-    name="thelook_revenue_branch",
+draft_sql_agent = LlmAgent(
+    name="thelook_sql_drafter",
     model=MODEL_ID,
-    description="Summarizes TheLook top revenue category.",
-    instruction="ROLE:REVENUE_BRANCH Report the top TheLook revenue category in one sentence.",
-    output_key="revenue_summary",
+    description="Drafts an initial BigQuery Standard SQL query for TheLook revenue.",
+    instruction=(
+        "ROLE:SQL_DRAFTER Draft a BigQuery SQL query summarizing TheLook category revenue."
+    ),
+    output_key="sql_draft",
 )
 
-returns_branch = LlmAgent(
-    name="thelook_returns_branch",
+critic_sql_agent = LlmAgent(
+    name="thelook_sql_critic",
     model=MODEL_ID,
-    description="Summarizes TheLook top return-rate category.",
-    instruction="ROLE:RETURNS_BRANCH Report the highest return-rate TheLook category in one sentence.",
-    output_key="returns_summary",
+    description="Reviews sql_draft and calls exit_loop once read-only SELECT + LIMIT are present.",
+    instruction=(
+        "ROLE:SQL_CRITIC Review this SQL draft: {sql_draft}. "
+        "If it is read-only SELECT and contains LIMIT, call exit_loop immediately; "
+        "otherwise return an improved SQL query with LIMIT 5."
+    ),
+    tools=[exit_loop],
+    output_key="sql_draft",
 )
 
-parallel_fanout = ParallelAgent(
-    name="legacy_thelook_parallel_fanout",
-    description="Deprecated ADK 1.x ParallelAgent fan-out for migration reference.",
-    sub_agents=[revenue_branch, returns_branch],
-)
-
-merger_agent = LlmAgent(
-    name="thelook_merger_agent",
-    model=MODEL_ID,
-    description="Merges parallel revenue and return summaries into an executive brief.",
-    instruction=(
-        "ROLE:MERGER Synthesize revenue ({revenue_summary}) and returns ({returns_summary}) "
-        "into a concise two-sentence executive brief."
-    ),
+refinement_loop = LoopAgent(
+    name="legacy_thelook_sql_loop",
+    description="Deprecated ADK 1.x LoopAgent that terminates early via exit_loop.",
+    sub_agents=[critic_sql_agent],
+    max_iterations=4,
 )
 
 root_agent = SequentialAgent(
-    name="legacy_thelook_parallel_pipeline",
-    description="Deprecated ADK 1.x SequentialAgent wrapping ParallelAgent + merger.",
-    sub_agents=[parallel_fanout, merger_agent],
+    name="legacy_thelook_loop_pipeline",
+    description="Deprecated ADK 1.x SequentialAgent wrapping draft + LoopAgent.",
+    sub_agents=[draft_sql_agent, refinement_loop],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` imports ADK's built-in `exit_loop` tool and attaches it to `critic_sql_agent` alongside `output_key="sql_draft"` inside `LoopAgent(max_iterations=4)`:

```python
from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent
from google.adk.tools import exit_loop
```

```python
critic_sql_agent = LlmAgent(
    name="thelook_sql_critic",
    model=MODEL_ID,
    description="Reviews sql_draft and calls exit_loop once read-only SELECT + LIMIT are present.",
    instruction=(
        "ROLE:SQL_CRITIC Review this SQL draft: {sql_draft}. "
        "If it is read-only SELECT and contains LIMIT, call exit_loop immediately; "
        "otherwise return an improved SQL query with LIMIT 5."
    ),
    tools=[exit_loop],
    output_key="sql_draft",
)
```

```python
refinement_loop = LoopAgent(
    name="legacy_thelook_sql_loop",
    description="Deprecated ADK 1.x LoopAgent that terminates early via exit_loop.",
    sub_agents=[critic_sql_agent],
    max_iterations=4,
)

root_agent = SequentialAgent(
    name="legacy_thelook_loop_pipeline",
    description="Deprecated ADK 1.x SequentialAgent wrapping draft + LoopAgent.",
    sub_agents=[draft_sql_agent, refinement_loop],
)
```

Notice how `critic_sql_agent` both reads `{sql_draft}` and writes `output_key="sql_draft"` while exposing `tools=[exit_loop]`. On Pass 1 it adds `LIMIT 5` to `sql_draft`; on Pass 2 it sees the updated `sql_draft` and calls `exit_loop`, setting `event.actions.escalate = True` and terminating early at iteration 2 of `max_iterations=4`.

## Run It

```bash
# Run offline and observe expected LoopAgent + SequentialAgent DeprecationWarnings + early exit_loop
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_3_loop_agent/demo.py --offline

# Live mode on Google Cloud (optional; excluded from live_smoke.txt because deprecated)
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_3_loop_agent/demo.py

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) builds a `LoopAgent(max_iterations=3)` **without** `exit_loop` and proves that it burns all 3 iterations even when the SQL is already valid—reproducing the exact bug fixed from legacy `loop_agent_00_deprecated`.

## Cost and Cleanup

- **Offline-first appendix:** Verified deterministically at \$0.00 cost (excluded from `tests/live_smoke.txt`).
- **Execution guardrail:** `RunConfig(max_llm_calls=12)` caps live calls if run manually.
- **Cleanup check:**

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `migrate_loop_to_cyclic_workflow(name, drafter, critic_fn, refiner, finisher)` returning a warning-free cyclic ADK `2.15.0` `Workflow`. Verify with:

```bash
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_3_loop_agent/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l90_2_parallel_agent`](../l90_2_parallel_agent/README.md) (and modern counterpart [`l01_5_loops_and_self_correction`](../../m01_workflow_graphs/l01_5_loops_and_self_correction/README.md))
- **Next workshop:** [`google-adk-advanced`](../../../google-adk-advanced/README.md)
- **Companion hubs:** [Cheatsheet 06](../../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) · [Lecture 06](../../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md)

## Official Documentation

- [ADK Loop Agents (Legacy)](https://adk.dev/agents/workflow-agents/loop-agents/)
- [ADK Workflow Agents Overview](https://adk.dev/agents/workflow-agents/)
- [ADK 2.0 Migration Guide](https://adk.dev/get-started/migrate/)
- [ADK Graph Routes](https://adk.dev/graphs/routes/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [Tools and Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
