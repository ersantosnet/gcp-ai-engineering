# Lesson `l02_2`: Input Schema Validation and Full-Duplex Contracts

> **Estimated time:** 20–25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Validating only the agent's *output* still lets malformed, ambiguous, or out-of-bounds caller inputs burn Vertex AI tokens before failing downstream. For example, if a caller asks for a `999`-day lookback window or a single-character category `"J"`, sending that request to Gemini wastes input and output tokens on an invalid query.

This lesson consolidates legacy `schema_01_input` and `schema_02_input_output` into one full-duplex contract (`input_schema=TheLookQueryRequest` + `output_schema=TheLookQueryBrief` + `output_key="thelook_query_brief"`) and demonstrates **both** ADK 2.15 execution paths for `input_schema`:

1. **Path A — Root Agent Validation:** `LlmAgent._validate_input_data()` validates incoming user JSON before invoking the LLM and raises `pydantic.ValidationError` immediately on plain text or out-of-bounds payloads (`0` tokens billed).
2. **Path B — `AgentTool` Typed Declaration:** Wrapping the same agent in `AgentTool(agent=root_agent, include_plugins=False)` publishes `category`, `lookback_days`, and `include_returns` as typed JSON Schema parameters to any calling coordinator model instead of a single untyped `request` string.

## Learning Objectives

1. Define a full-duplex ADK contract pairing `input_schema=TheLookQueryRequest` with `output_schema=TheLookQueryBrief` and `output_key="thelook_query_brief"`.
2. Prove empirically that ADK 2.15 rejects invalid root inputs via `LlmAgent._validate_input_data()` (`ValidationError`) before any LLM request is sent.
3. Inspect `AgentTool(agent=root_agent, include_plugins=False)._get_declaration()` to verify typed JSON Schema parameter generation for parent coordinators.
4. Re-fetch `session.state["thelook_query_brief"]` via `get_session()` and validate the persisted model contract.

## 🧠 Intuition First

- **What it does:** `input_schema` acts as a Pydantic gatekeeper at the front door of an `LlmAgent`. When invoked directly as a root agent, incoming user text must parse as valid JSON matching the schema; when wrapped as an `AgentTool`, ADK converts the schema into structured function-call arguments for the parent LLM.
- **Why you care:** Rejecting invalid requests at the boundary prevents wasted Vertex AI calls (`0` prompt tokens, `0` output tokens) and eliminates ambiguous free-text parameter parsing between coordinating agents.
- **Knob to turn:** Pydantic `Field(...)` validators (`min_length=2`, `ge=1, le=365`, sensible defaults) define the exact contract boundary—tight enough to stop bad queries early, flexible enough for optional flags like `include_returns: bool = True`.
- **Python intuition:**
  ```python
  # illustrative
  # Rejected inputs fail locally in <1 ms with 0 Vertex AI tokens billed:
  saved_usd_per_1000_bad_calls = 1000 * ((500 * 0.75 + 200 * 3.75) / 1_000_000)
  ```
- **Worked example:** If an upstream UI sends `1,000` malformed requests (`lookback_days=999` or plain text) to a `gemini-3.8-flash` planner (`500` input + `200` output tokens per call at \$0.75/1M and \$3.75/1M), root `input_schema` validation catches all `1,000` locally before `_run_impl`, saving `\$1.125` and eliminating `1,000` unnecessary network round-trips.
- **Go deeper:** Review typed tool schemas in [`learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb).

## Architecture

```mermaid
flowchart LR
    In["Caller Input<br/>(JSON or Plain Text)"] --> Gate["Path A: LlmAgent._validate_input_data()<br/>(TheLookQueryRequest)"]
    Gate -- "Invalid JSON / Bounds" --> Err["Raise ValidationError<br/>(0 LLM Calls Billed)"]
    Gate -- "Valid JSON" --> Agent["LlmAgent: thelook_contract_analyst<br/>(output_schema=TheLookQueryBrief)"]
    Agent --> State["session.state[thelook_query_brief]<br/>(Validated Output)"]
    Agent -. "Path B: AgentTool(include_plugins=False)" .-> Decl["Typed Parameters Schema<br/>(category, lookback_days, include_returns)"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m02_structured_contracts/l02_1_output_schema_and_output_key/agent.py
+++ m02_structured_contracts/l02_2_input_schema_validation/agent.py
@@ -1,3 +1,3 @@
-"""TheLook KPI row extraction combining output_schema, output_key, and a typed tool."""
+"""Full-duplex input_schema and output_schema validation for TheLook analyst requests."""
 
 from __future__ import annotations
@@ -10,41 +10,33 @@
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 
-THELOOK_BENCHMARKS: dict[str, dict[str, float | int | str]] = {
-    "outerwear & coats": {"orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4},
-    "jeans": {"orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 11.2},
-    "sweaters": {"orders": 980, "revenue_usd": 94120.25, "return_rate_pct": 9.1},
-}
+
+class TheLookQueryRequest(BaseModel):
+    """Strict inbound request contract validated before any LLM call executes."""
+
+    category: str = Field(..., min_length=2, description="TheLook product category to analyze.")
+    lookback_days: int = Field(default=30, ge=1, le=365, description="Rolling analysis window in days.")
+    include_returns: bool = Field(default=True, description="Include returned items in risk commentary.")
 
 
-class TheLookCategoryKpiRow(BaseModel):
-    """BigQuery-compatible KPI summary row for a TheLook product category."""
+class TheLookQueryBrief(BaseModel):
+    """Strict outbound brief contract persisted into session state."""
 
-    category: str = Field(..., description="TheLook product category name.")
-    orders: int = Field(..., ge=0, description="Total completed order count.")
-    revenue_usd: float = Field(..., ge=0.0, description="Total net revenue in USD.")
-    return_rate_pct: float = Field(..., ge=0.0, le=100.0, description="Item return rate percentage.")
-    risk_flag: str = Field(..., description="Operational status: HEALTHY or WATCH_RETURNS.")
-
-
-def get_thelook_category_snapshot(category: str) -> dict[str, float | int | str | list[str]]:
-    """Return the latest TheLook KPI snapshot for a product category."""
-    key = category.strip().lower()
-    row = THELOOK_BENCHMARKS.get(key)
-    if row is None:
-        return {"error": f"Unknown category '{category}'", "available": sorted(THELOOK_BENCHMARKS)}
-    return {"category": category, **row}
+    category: str = Field(..., description="Validated TheLook product category.")
+    window_days: int = Field(..., ge=1, le=365, description="Applied rolling window in days.")
+    recommended_metric: str = Field(..., description="Primary KPI to compute for this request.")
+    guardrail_note: str = Field(..., description="Query cost or governance reminder.")
 
 
 root_agent = LlmAgent(
-    name="thelook_kpi_formatter",
+    name="thelook_contract_analyst",
     model=DEFAULT_MODEL,
-    description="Looks up a TheLook category snapshot and emits a BigQuery-ready KPI row.",
+    description="Validates structured TheLookQueryRequest JSON and emits a typed TheLookQueryBrief.",
     instruction=(
-        "You are the TheLook KPI contract agent. Always call `get_thelook_category_snapshot` "
-        "first, then return a strict TheLookCategoryKpiRow JSON object. Set risk_flag to "
-        "'WATCH_RETURNS' if return_rate_pct >= 10.0, otherwise 'HEALTHY'."
+        "You are a typed TheLook analytics planner. Read the validated JSON request "
+        "(category, lookback_days, include_returns) and return a TheLookQueryBrief JSON "
+        "object recommending the primary KPI and a BigQuery maximum_bytes_billed guardrail."
     ),
-    tools=[get_thelook_category_snapshot],
-    output_schema=TheLookCategoryKpiRow,
-    output_key="thelook_kpi_row",
+    input_schema=TheLookQueryRequest,
+    output_schema=TheLookQueryBrief,
+    output_key="thelook_query_brief",
 )
```
<!-- adk-lesson-diff:end -->

- Adds `TheLookQueryRequest` as `input_schema` alongside `TheLookQueryBrief` as `output_schema` and `output_key="thelook_query_brief"`.
- Consolidates legacy `schema_01_input` and `schema_02_input_output` while removing legacy `has_api_key = True` anti-patterns and fake `except` fallbacks.
- Proves both root-agent `ValidationError` pre-LLM rejection (`turn_counter == 0`) and `AgentTool` typed parameter declaration in `demo.py` and `solution.py`.

## Code Walkthrough

### 1. Full-Duplex Request and Brief Schemas (`agent.py`)

Both schemas live cleanly inside `agent.py` (`< 45` logical lines, zero `try`/`except`):

```python
from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field


class TheLookQueryRequest(BaseModel):
    category: str = Field(..., min_length=2, description="TheLook product category to analyze.")
    lookback_days: int = Field(default=30, ge=1, le=365, description="Rolling analysis window in days.")
    include_returns: bool = Field(default=True, description="Include returned items in risk commentary.")


class TheLookQueryBrief(BaseModel):
    category: str = Field(..., description="Validated TheLook product category.")
    window_days: int = Field(..., ge=1, le=365, description="Applied rolling window in days.")
    recommended_metric: str = Field(..., description="Primary KPI to compute for this request.")
    guardrail_note: str = Field(..., description="Query cost or governance reminder.")


root_agent = LlmAgent(
    name="thelook_contract_analyst",
    model=DEFAULT_MODEL,
    description="Validates structured TheLookQueryRequest JSON and emits a typed TheLookQueryBrief.",
    instruction=(
        "You are a typed TheLook analytics planner. Read the validated JSON request "
        "(category, lookback_days, include_returns) and return a TheLookQueryBrief JSON "
        "object recommending the primary KPI and a BigQuery maximum_bytes_billed guardrail."
    ),
    input_schema=TheLookQueryRequest,
    output_schema=TheLookQueryBrief,
    output_key="thelook_query_brief",
)
```

### 2. Inspecting the `AgentTool` Declaration (`demo.py`)

Passing `include_plugins=False` on `AgentTool` avoids ADK 2.15's internal nested-runner deprecation warning while exposing the Pydantic fields directly as tool parameters:

```python
from google.adk.tools import AgentTool


def describe_agent_tool_declaration() -> list[str]:
    tool = AgentTool(agent=lesson_agent.root_agent, include_plugins=False)
    decl = tool._get_declaration()
    if decl is None:
        return []
    if decl.parameters_json_schema and isinstance(decl.parameters_json_schema, dict):
        props = decl.parameters_json_schema.get("properties", {})
        return sorted(props.keys())
    if decl.parameters and decl.parameters.properties:
        return sorted(decl.parameters.properties.keys())
    return []
```

## Run It

```bash
# Live default (sends serialized TheLookQueryRequest JSON to Vertex AI)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/demo.py

# Deterministic offline CI mode (zero cloud calls; verifies both Path A rejection & Path B schema)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/demo.py --offline

# Interactive ADK Web UI (paste JSON matching TheLookQueryRequest into the chat box!)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) runs `InMemoryRunner` against `root_agent` with two malformed inputs:

1. **Plain text (`"Show me Jeans sales for the last 30 days"`):** Fails JSON decoding inside `LlmAgent._validate_input_data()` with `pydantic.ValidationError`.
2. **Out-of-bounds JSON (`{"category": "J", "lookback_days": 999}`):** Fails `min_length=2` and `le=365` with `pydantic.ValidationError`.

In both cases, offline instrumentation confirms `turn_counter == 0`—zero LLM calls were billed—and then prints `AgentTool`'s typed schema `['category', 'include_returns', 'lookback_days']`.

## Cost and Cleanup

- **LLM Call Guardrail:** `RunConfig(max_llm_calls=12)` caps calls; valid requests use `1` call on `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output; estimated \$0.01–\$0.02 live, \$0.00 offline), while invalid inputs incur \$0.00 because they fail before model invocation.
- **Cleanup:** In-memory sessions only; zero cloud resources provisioned. Audit ledger state with `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement:

1. `verify_root_input_rejection(agent, bad_payload) -> str`: run `agent` via `InMemoryRunner`, catch `pydantic.ValidationError`, and return `"ValidationError"`.
2. `inspect_agent_tool_schema(agent) -> list[str]`: wrap `agent` in `AgentTool(agent=agent, include_plugins=False)` and return its sorted parameter names (`["category", "include_returns", "lookback_days"]`).

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l02_1`: Structured Output Contracts (`output_schema` and `output_key`)](../l02_1_output_schema_and_output_key/README.md)
- **Next Lesson:** [Lesson `l03_1`: Typed Function Tools over BigQuery](../../m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/README.md)
- **Module Overview:** [Module 02 — Structured Input and Output Contracts](../README.md)

## Official Documentation

- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)
- [ADK Custom Function Tools](https://adk.dev/tools-custom/function-tools/)
- [ADK Session State](https://adk.dev/sessions/state/)

## Go Deeper

- [Tools and Function Calling (`learning/16`)](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
