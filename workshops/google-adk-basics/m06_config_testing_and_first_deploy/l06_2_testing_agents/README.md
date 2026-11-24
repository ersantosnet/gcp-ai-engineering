# Lesson `l06_2`: Testing Agents (`pytest`, `adk eval`, and `adk test`)

> **Estimated time:** 25 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live `adk eval`) | **Google Cloud services:** Vertex AI

## Why This Matters

Manually chatting with an agent in `adk web` does not catch regressions when a teammate edits an instruction, renames a tool argument, or breaks a state key. Yet calling live Gemini endpoints on every pull request makes CI slow, flaky, and expensive.

This lesson builds a four-tier **ADK 2.15 testing pyramid** around a deterministic TheLook gross-margin analyst (`calculate_gross_margin`), covering fast `pytest` + `InMemoryRunner` + `ScriptedLlm` contracts, schema-validated `adk eval` (`eval_set.json`), native `adk test` JSON replay (`tests/smoke_thelook.json`), and a conceptual guide to `adk conformance test --mode replay`.

## Learning Objectives

1. Write fast deterministic contract tests with `pytest`, `InMemoryRunner`, and `adk_lab.offline.ScriptedLlm` asserting tool calls, `state_delta` mutations, and final responses.
2. Author a schema-valid ADK 2.15 `EvalSet` (`eval_set.json`) validated by `google.adk.evaluation.eval_set.EvalSet` for `adk eval`.
3. Author and execute a deterministic JSON event replay test (`tests/smoke_thelook.json`) natively via `adk test`.
4. Understand where `adk conformance test --mode replay` fits—and why ADK 2.15 CI relies on `ScriptedLlm` + `adk_lab.fakes` while `adk conformance record` remains work-in-progress.

## Intuition First

- **What it does:** Separating deterministic contract tests (`pytest` + `adk test`, \$0.00, `< 4s`) from semantic LLM evaluation (`adk eval`, live Gemini) lets you catch tool-schema and state-mutation bugs immediately on every commit.
- **Why you care:** If a refactor drops `tool_context.state["last_margin_pct"]`, both `pytest` (`evaluate_expectations`) and `adk test` (`stateDelta` diff) fail in under 4 seconds with zero Vertex AI spend.
- **Knob to turn:** Run `pytest` and `adk test` offline on every PR, and schedule `adk eval --print_detailed_results` against live Gemini on release branches or prompt edits.
- **Python intuition:**
  ```python
  # illustrative
  margin_usd = round(revenue_usd - cost_usd, 2)
  margin_pct = round((margin_usd / revenue_usd) * 100.0, 2)
  ```
- **Worked example:** Running 200 PR commits/month through offline `pytest` + `adk test` costs `\$0.00` (vs `~\$4.00–\$12.00/month` and 15x slower CI if every PR ran multi-run live LLM evals), reserving live `adk eval` spend strictly for prompt and model upgrades.
- **Go deeper:** Review evaluation metrics and statistical confidence in [Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb).

## Architecture

```mermaid
flowchart TB
    T1["Tier 1: pytest + InMemoryRunner + ScriptedLlm<br/>(Unit & state contracts — $0.00, <1s)"] --> T2["Tier 2: adk test (tests/smoke_thelook.json)<br/>(Deterministic ADK event & stateDelta replay — $0.00)"]
    T2 --> T3["Tier 3: adk eval (eval_set.json)<br/>(Live tool-trajectory & response rubric checks)"]
    T3 --> T4["Tier 4 (Conceptual): adk conformance test --mode replay<br/>(spec.yaml + generated-recordings.yaml; record WIP in 2.15)"]
```

### Four-Tier Testing Matrix (ADK 2.15.0)

| Tier | Tool & Artifact | Network Required | Primary Assertion | ADK 2.15.0 Status |
| :---: | :--- | :---: | :--- | :--- |
| **1** | `pytest` + `InMemoryRunner` + `ScriptedLlm` | No (`$0.00`) | Tool args, `state_delta`, error branches | **Primary CI** |
| **2** | `adk test` (`tests/smoke_thelook.json`) | No (`$0.00`) | Full normalized event & `stateDelta` replay | **GA (Verified)** |
| **3** | `adk eval` (`eval_set.json`) | Yes (live LLM) | Tool trajectory + semantic response quality | **GA** |
| **4** | `adk conformance test --mode replay` | No (`$0.00`) | `TestSpec` (`spec.yaml`) + `generated-recordings.yaml` | Conceptual (`record` WIP, `--mode live` unimplemented in 2.15.0) |

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents/agent.py
+++ m06_config_testing_and_first_deploy/l06_2_testing_agents/agent.py
@@ -1,20 +1,42 @@
-"""Declarative TheLook analyst loaded from `root_agent.yaml` via ADK `from_config`."""
+"""Deterministic TheLook margin analyst designed for pytest, adk eval, and adk test."""
 
 from __future__ import annotations
 
-import warnings
-from pathlib import Path
+import os
 
-from google.adk.agents import config_agent_utils
+from google.adk.agents import LlmAgent
+from google.adk.tools import ToolContext
 
-CONFIG_PATH = Path(__file__).resolve().parent / "root_agent.yaml"
+DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 
-# ADK 2.15's own config_agent_utils.from_config internally validates YAML via the
-# deprecated LlmAgentConfig schema during reflection; suppress only that upstream noise.
-with warnings.catch_warnings():
-    warnings.filterwarnings(
-        "ignore",
-        message="LlmAgentConfig is deprecated",
-        category=DeprecationWarning,
-    )
-    root_agent = config_agent_utils.from_config(str(CONFIG_PATH))
+
+def calculate_gross_margin(
+    revenue_usd: float,
+    cost_usd: float,
+    tool_context: ToolContext,
+) -> dict[str, float | str]:
+    """Compute exact gross margin USD and percentage and persist `last_margin_pct` in state."""
+    if revenue_usd <= 0:
+        return {"error": "revenue_usd must be positive."}
+    margin_usd = round(revenue_usd - cost_usd, 2)
+    margin_pct = round((margin_usd / revenue_usd) * 100.0, 2)
+    tool_context.state["last_margin_pct"] = margin_pct
+    return {
+        "revenue_usd": revenue_usd,
+        "cost_usd": cost_usd,
+        "margin_usd": margin_usd,
+        "margin_pct": margin_pct,
+    }
+
+
+root_agent = LlmAgent(
+    name="thelook_testable_analyst",
+    model=DEFAULT_MODEL,
+    description="Deterministic TheLook gross-margin analyst testable via pytest, adk eval, and adk test.",
+    instruction=(
+        "You are the TheLook financial analyst.\n"
+        "Always call `calculate_gross_margin` when given revenue and cost figures, "
+        "and report exact USD gross profit and percentage margin."
+    ),
+    tools=[calculate_gross_margin],
+)
```
<!-- adk-lesson-diff:end -->

- Replaces the YAML loader in `l06_1` with a pure deterministic financial tool `calculate_gross_margin` that guards `revenue_usd <= 0` and writes `tool_context.state["last_margin_pct"]`.
- Adds real ADK 2.15 testing fixtures (`eval_set.json` and `tests/smoke_thelook.json`) verified directly by `EvalSet.model_validate()` and `adk test`.

## Code Walkthrough

`agent.py` defines a deterministic tool whose calculation and state delta are easy to assert without flakiness:

```python
def calculate_gross_margin(
    revenue_usd: float,
    cost_usd: float,
    tool_context: ToolContext,
) -> dict[str, float | str]:
    """Compute exact gross margin USD and percentage and persist `last_margin_pct` in state."""
    if revenue_usd <= 0:
        return {"error": "revenue_usd must be positive."}
    margin_usd = round(revenue_usd - cost_usd, 2)
    margin_pct = round((margin_usd / revenue_usd) * 100.0, 2)
    tool_context.state["last_margin_pct"] = margin_pct
    return {
        "revenue_usd": revenue_usd,
        "cost_usd": cost_usd,
        "margin_usd": margin_usd,
        "margin_pct": margin_pct,
    }
```

In `demo.py`, `validate_testing_fixtures()` validates `eval_set.json` against ADK's real `EvalSet` Pydantic model and verifies `tests/smoke_thelook.json` has a valid `events` trace ready for `adk test`. Notice that `tests/` inside this lesson contains **only** `.json` files (zero `.py` files) so `NestedAgentLoader` never treats `tests/` as a nested agent package.

## Run It

```bash
# Live default (Vertex AI + ADC + EvalSet & adk test fixture validation)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_2_testing_agents/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_2_testing_agents/demo.py --offline

# Native ADK 2.15 deterministic JSON replay test (zero cloud calls!)
uv run --directory workshops/google-adk-basics adk test m06_config_testing_and_first_deploy/l06_2_testing_agents

# Live ADK 2.15 evaluation smoke test (requires Vertex AI credentials)
uv run --directory workshops/google-adk-basics adk eval \
  m06_config_testing_and_first_deploy/l06_2_testing_agents \
  m06_config_testing_and_first_deploy/l06_2_testing_agents/eval_set.json \
  --print_detailed_results
```

## Break-It

Stage 5 (`break_it` in `demo.py`) passes a failing expectation contract (`tools_called: ["nonexistent_tool"]`, `state_equals: {"last_margin_pct": 99.9}`) into `adk_lab.demo.evaluate_expectations(...)` and verifies that **both** contract failures are caught and reported—proving CI cannot silently pass broken tests.

## Cost and Cleanup

- **Guardrails:** Offline `demo.py --offline`, `solution.py --offline`, and `adk test` cost `\$0.00`. Live runs cap turns via `RunConfig(max_llm_calls=12)` (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output).
- **Cloud footprint:** Zero persistent cloud resources created.
- **Audit command:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `run_in_memory_contract_test(revenue_usd, cost_usd)` using `InMemoryRunner` and `ScriptedLlm`, asserting both tool execution and `last_margin_pct` via `get_session()`.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_2_testing_agents/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m06_config_testing_and_first_deploy/l06_2_testing_agents/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l06_1`: Declarative YAML Agents](../l06_1_declarative_yaml_agents/README.md)
- **Next:** [Lesson `l06_3`: First Deploy to Vertex AI Agent Runtime](../l06_3_first_deploy_to_agent_runtime/README.md)
- **Module Home:** [Module 06 — Configuration, Testing, and First Deploy](../README.md)

## Official Documentation

- [ADK Evaluation and Agent Testing Guide](https://adk.dev/evaluate/)
- [ADK CLI API Reference](https://adk.dev/api-reference/cli/)
- [ADK Runtime Event Loop](https://adk.dev/runtime/event-loop/)

## Go Deeper

- [Statistics for Evaluation Notebook](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb)
- [Agents and Tool Use Curriculum](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [Google ADK Agentcli Workshop](../../../google-adk-agentcli/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
