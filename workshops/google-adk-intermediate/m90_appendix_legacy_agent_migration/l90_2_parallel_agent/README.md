# Lesson l90_2: Legacy `ParallelAgent` and Migration to Tuple Fan-Out + `JoinNode`

> **Estimated time:** 20 min | **Level:** Intermediate (L200) | **Measured cost:** \$0.00 (offline) | **Status:** Legacy Migration Reference (`DeprecationWarning` allowlisted)

> [!WARNING]
> **Deprecated API Notice:** Both `ParallelAgent` and `SequentialAgent` emit `DeprecationWarning` on instantiation in ADK `2.15.0`. Migrate production fan-out pipelines to [`l01_3_parallel_fan_out_and_join`](../../m01_workflow_graphs/l01_3_parallel_fan_out_and_join/README.md).

## Why This Matters

In ADK 1.x, running two analysts concurrently and merging their findings required nesting a `ParallelAgent` inside an outer `SequentialAgent` and coordinating via distinct `output_key` strings. That pattern lacked explicit barrier joins, failed under `run_live()` with `NotImplementedError`, and could not enforce concurrency caps. Migrating to ADK `2.15.0`'s tuple fan-out `("START", (branch_a, branch_b), JoinNode(...), merger)` fixes all three limitations cleanly.

## Learning Objectives

1. Inspect a legacy `SequentialAgent([ParallelAgent([revenue_branch, returns_branch]), merger_agent])` pipeline writing distinct `output_key` values.
2. Observe caller-line `DeprecationWarning`s from both `ParallelAgent` and `SequentialAgent` in ADK `2.15.0`.
3. Migrate the fan-out to `Workflow(edges=[("START", (b1, b2), JoinNode(...), merger)])` using a **tuple** (never a Python `list`!).
4. Apply the persistent-join rule: define a Pydantic `output_schema` on LLM predecessors feeding a `JoinNode` so database-backed resumes deserialize cleanly.

## 🧠 Intuition First

### Tuple Fan-Out + Explicit `JoinNode` Barrier

- **What it does:** `ParallelAgent` runs all `sub_agents` concurrently and relies on each branch writing to separate `output_key` fields so an outer `SequentialAgent` can read both later. `Workflow` replaces both wrapper classes with a single edge chain containing a tuple `(branch_a, branch_b)` flowing into a `JoinNode`.
- **Why you care:** `JoinNode` waits explicitly for every predecessor and emits a structured `{predecessor_name: latest_output}` dictionary, while `Workflow(max_concurrency=...)` bounds API concurrency against Vertex AI quotas.
- **Knob to turn:** Add `output_schema=BranchSummary` on each parallel `LlmAgent` whenever the workflow runs with persistent session storage or `ResumabilityConfig`.
- **Python intuition:**

```python
# illustrative
# ADK 2.15 replacement (tuple required — Python list raises WorkflowConfigurationError):
wf = Workflow(name="fanout", edges=[("START", (revenue_branch, returns_branch), JoinNode(name="join"), merger_agent)])
```

- **Worked example:** Comparing legacy `ParallelAgent` vs. modern `Workflow` fan-out:

| Attribute | Legacy `ParallelAgent` (`l90_2`) | Modern `Workflow` + `JoinNode` (`l01_3`) |
| :--- | :--- | :--- |
| Wrapper classes needed | 2 (`ParallelAgent` inside `SequentialAgent`) | 1 (`Workflow` + `JoinNode`) |
| Fan-out syntax | `sub_agents=[a, b]` | Tuple `(a, b)` inside `edges=[...]` |
| Concurrency cap | None | `Workflow(max_concurrency=...)` or `max_parallel_workers` |
| `run_live()` support | Raises `NotImplementedError` | Supported on graph nodes |

- **Go deeper:** Review [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb) and [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
flowchart LR
    S["SequentialAgent (Deprecated)"] --> P["ParallelAgent (Deprecated)"]
    P --> R1["thelook_revenue_branch<br/>output_key = revenue_summary"]
    P --> R2["thelook_returns_branch<br/>output_key = returns_summary"]
    R1 --> M["thelook_merger_agent<br/>reads both keys"]
    R2 --> M
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m90_appendix_legacy_agent_migration/l90_1_sequential_agent/agent.py
+++ m90_appendix_legacy_agent_migration/l90_2_parallel_agent/agent.py
@@ -1,3 +1,3 @@
-"""Appendix l90_1: Legacy SequentialAgent pipeline (intentionally deprecated; migrate to Workflow)."""
+"""Appendix l90_2: Legacy ParallelAgent + SequentialAgent fan-out (deprecated; migrate to Workflow)."""
 
 from __future__ import annotations
@@ -5,32 +5,43 @@
 import os
 
-from google.adk.agents import LlmAgent, SequentialAgent
+from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 
-category_agent = LlmAgent(
-    name="thelook_category_finder",
+revenue_branch = LlmAgent(
+    name="thelook_revenue_branch",
     model=MODEL_ID,
-    description="Identifies the top TheLook e-commerce product category.",
-    instruction=(
-        "ROLE:CATEGORY_FINDER Identify the top TheLook revenue category and return ONLY "
-        "the category name."
-    ),
-    output_key="top_category",
+    description="Summarizes TheLook top revenue category.",
+    instruction="ROLE:REVENUE_BRANCH Report the top TheLook revenue category in one sentence.",
+    output_key="revenue_summary",
 )
 
-brief_agent = LlmAgent(
-    name="thelook_category_brief",
+returns_branch = LlmAgent(
+    name="thelook_returns_branch",
     model=MODEL_ID,
-    description="Summarizes quarterly sales drivers for the selected TheLook category.",
+    description="Summarizes TheLook top return-rate category.",
+    instruction="ROLE:RETURNS_BRANCH Report the highest return-rate TheLook category in one sentence.",
+    output_key="returns_summary",
+)
+
+parallel_fanout = ParallelAgent(
+    name="legacy_thelook_parallel_fanout",
+    description="Deprecated ADK 1.x ParallelAgent fan-out for migration reference.",
+    sub_agents=[revenue_branch, returns_branch],
+)
+
+merger_agent = LlmAgent(
+    name="thelook_merger_agent",
+    model=MODEL_ID,
+    description="Merges parallel revenue and return summaries into an executive brief.",
     instruction=(
-        "ROLE:CATEGORY_BRIEF Summarize why {top_category} leads TheLook quarterly sales "
-        "in two concise sentences."
+        "ROLE:MERGER Synthesize revenue ({revenue_summary}) and returns ({returns_summary}) "
+        "into a concise two-sentence executive brief."
     ),
 )
 
 root_agent = SequentialAgent(
-    name="legacy_thelook_sequential_pipeline",
-    description="Deprecated ADK 1.x SequentialAgent example for migration reference.",
-    sub_agents=[category_agent, brief_agent],
+    name="legacy_thelook_parallel_pipeline",
+    description="Deprecated ADK 1.x SequentialAgent wrapping ParallelAgent + merger.",
+    sub_agents=[parallel_fanout, merger_agent],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` preserves the exact legacy ADK 1.x fan-out pattern using `ParallelAgent` wrapped in `SequentialAgent`:

```python
from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
```

```python
revenue_branch = LlmAgent(
    name="thelook_revenue_branch",
    model=MODEL_ID,
    description="Summarizes TheLook top revenue category.",
    instruction="ROLE:REVENUE_BRANCH Report the top TheLook revenue category in one sentence.",
    output_key="revenue_summary",
)

parallel_fanout = ParallelAgent(
    name="legacy_thelook_parallel_fanout",
    description="Deprecated ADK 1.x ParallelAgent fan-out for migration reference.",
    sub_agents=[revenue_branch, returns_branch],
)
```

```python
root_agent = SequentialAgent(
    name="legacy_thelook_parallel_pipeline",
    description="Deprecated ADK 1.x SequentialAgent wrapping ParallelAgent + merger.",
    sub_agents=[parallel_fanout, merger_agent],
)
```

When migrating these branches into an ADK `2.15.0` `Workflow`, remember two subtle rules verified in `solution.py`:

1. Set `mode="single_turn"` on downstream `LlmAgent` nodes (because `ParallelAgent` and `SequentialAgent` coerce their sub-agents to `mode="chat"`, which `Workflow` rejects after another node).
2. Add a Pydantic `output_schema` (such as `BranchSummary`) on parallel `LlmAgent` predecessors feeding a `JoinNode` so persistent or resumable sessions rehydrate the join dictionary cleanly.

## Run It

```bash
# Run offline and observe expected ParallelAgent + SequentialAgent DeprecationWarnings
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_2_parallel_agent/demo.py --offline

# Live mode on Google Cloud (optional; excluded from live_smoke.txt because deprecated)
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_2_parallel_agent/demo.py

# Interactive ADK web UI (loopback only)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

## Break-It

Stage 5 (`run_break_it` in `demo.py`) inspects `ParallelAgent._run_live_impl` directly to confirm it raises `NotImplementedError`, then constructs the warning-free ADK `2.15.0` `Workflow` with fresh `mode="single_turn"` branch agents, tuple fan-out `(rev_node, ret_node)`, and `JoinNode(name="join_thelook_branches")`.

## Cost and Cleanup

- **Offline-first appendix:** Runs deterministically with `turns_by_agent` at \$0.00 cost (excluded from `tests/live_smoke.txt`).
- **Execution guardrail:** `RunConfig(max_llm_calls=12)` caps live calls if run manually.
- **Cleanup check:**

```bash
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement `migrate_parallel_to_workflow(name, branches, merger)` using tuple fan-out and `JoinNode`. Verify with:

```bash
uv run --directory workshops/google-adk-intermediate python -W default::DeprecationWarning m90_appendix_legacy_agent_migration/l90_2_parallel_agent/solution.py --offline
```

## Builds On and Next

- **Builds on:** [`l90_1_sequential_agent`](../l90_1_sequential_agent/README.md) (and modern counterpart [`l01_3_parallel_fan_out_and_join`](../../m01_workflow_graphs/l01_3_parallel_fan_out_and_join/README.md))
- **Next lesson:** [`l90_3_loop_agent`](../l90_3_loop_agent/README.md)
- **Companion hubs:** [Cheatsheet 06](../../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) · [Lecture 06](../../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md)

## Official Documentation

- [ADK Parallel Agents (Legacy)](https://adk.dev/agents/workflow-agents/parallel-agents/)
- [ADK Workflow Agents Overview](https://adk.dev/agents/workflow-agents/)
- [ADK 2.0 Migration Guide](https://adk.dev/get-started/migrate/)
- [ADK Graphs Data Handling](https://adk.dev/graphs/data-handling/)

## Go Deeper

- [Multi-Agent Patterns](../../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb)
- [Memory and State](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
