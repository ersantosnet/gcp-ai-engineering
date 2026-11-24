# Lesson `l02_1`: Structured Output Contracts (`output_schema` and `output_key`)

> **Estimated time:** 20–25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Downstream BigQuery loaders, dashboards, and multi-agent pipelines cannot safely parse prose replies like *"Outerwear looks healthy at roughly \$184k"*. One missing field, percentage string (`"8.4%"`), or negative count breaks ingestion jobs silently. Worse, outdated examples still warn developers that ADK cannot combine `output_schema` with `tools` on the same `LlmAgent`, forcing awkward two-agent workarounds.

In ADK 2.15, you can attach **both** a lookup tool (`get_thelook_category_snapshot`) and a Pydantic `output_schema` (`TheLookCategoryKpiRow`) to one `LlmAgent`, while `output_key="thelook_kpi_row"` automatically persists the validated dictionary into `session.state` for downstream consumers.

## Learning Objectives

1. Define a BigQuery-compatible Pydantic `BaseModel` (`TheLookCategoryKpiRow`) with range bounds (`ge=0`, `le=100.0`).
2. Combine `tools=[...]`, `output_schema=...`, and `output_key=...` cleanly on a single ADK 2.15 `LlmAgent`.
3. Explain how ADK 2.15 bridges `output_schema` + `tools` on live Gemini by injecting `set_model_response` when `model.capabilities.output_schema_and_tools` is `False`.
4. Re-fetch `session.state["thelook_kpi_row"]` via `await session_service.get_session(...)` and validate it with `model_validate()`.

## 🧠 Intuition First

- **What it does:** `output_schema` guarantees the final reply conforms to a Pydantic schema, and `output_key` commits that validated object directly into `session.state[output_key]` via `EventActions.state_delta` when the turn finishes.
- **Why you care:** Instead of fragile regex extraction or manual JSON retry loops, schema enforcement happens inside ADK's runtime before any downstream tool, workflow step, or BigQuery writer touches the payload.
- **Knob to turn:** Pydantic `Field(...)` constraints (`ge=0`, `le=100.0`) catch impossible business values (`orders=-5`, `return_rate_pct=145.0`) deterministically; `output_key` names the session state slot that downstream agents can read with `{thelook_kpi_row?}` in Module 04.
- **Python intuition:**
  ```python
  # illustrative
  risk_flag = "WATCH_RETURNS" if return_rate_pct >= 10.0 else "HEALTHY"
  ```
- **Worked example:** For `Outerwear & Coats` (`1,420` orders, \$184,250.00 revenue, `8.4%` return rate), the agent invokes `get_thelook_category_snapshot`, classifies `8.4 < 10.0` as `"HEALTHY"`, validates the row against `TheLookCategoryKpiRow`, and writes `session.state["thelook_kpi_row"]`. For `Jeans` (`11.2%` return rate), `risk_flag` flips to `"WATCH_RETURNS"`.
- **Go deeper:** Review tool calling contracts in [`learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb) and state persistence in [`learning/16-agents-and-tool-use/03_memory_and_state.ipynb`](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant Caller as Analyst / Pipeline
    participant Agent as LlmAgent (thelook_kpi_formatter)
    participant Tool as get_thelook_category_snapshot
    participant State as session.state[thelook_kpi_row]

    Caller->>Agent: Produce BigQuery KPI row for Outerwear & Coats
    Agent->>Tool: get_thelook_category_snapshot(category="Outerwear & Coats")
    Tool-->>Agent: {orders: 1420, revenue_usd: 184250.0, return_rate_pct: 8.4}
    Note over Agent: ADK 2.15 bridges tools + output_schema<br/>via injected set_model_response on live Gemini
    Agent->>State: Persist validated TheLookCategoryKpiRow via output_key
    Agent-->>Caller: Final JSON Event (event.is_final_response() == True)
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_agent_foundations/l01_4_app_and_adk_cli/agent.py
+++ m02_structured_contracts/l02_1_output_schema_and_output_key/agent.py
@@ -1,3 +1,3 @@
-"""TheLook analyst packaged as an ADK 2.15 App for CLI, Web UI, and API Server."""
+"""TheLook KPI row extraction combining output_schema, output_key, and a typed tool."""
 
 from __future__ import annotations
@@ -6,27 +6,45 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.apps import App
-from google.genai import types
+from pydantic import BaseModel, Field
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
 
+THELOOK_BENCHMARKS: dict[str, dict[str, float | int | str]] = {
+    "outerwear & coats": {"orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4},
+    "jeans": {"orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 11.2},
+    "sweaters": {"orders": 980, "revenue_usd": 94120.25, "return_rate_pct": 9.1},
+}
+
+
+class TheLookCategoryKpiRow(BaseModel):
+    """BigQuery-compatible KPI summary row for a TheLook product category."""
+
+    category: str = Field(..., description="TheLook product category name.")
+    orders: int = Field(..., ge=0, description="Total completed order count.")
+    revenue_usd: float = Field(..., ge=0.0, description="Total net revenue in USD.")
+    return_rate_pct: float = Field(..., ge=0.0, le=100.0, description="Item return rate percentage.")
+    risk_flag: str = Field(..., description="Operational status: HEALTHY or WATCH_RETURNS.")
+
+
+def get_thelook_category_snapshot(category: str) -> dict[str, float | int | str | list[str]]:
+    """Return the latest TheLook KPI snapshot for a product category."""
+    key = category.strip().lower()
+    row = THELOOK_BENCHMARKS.get(key)
+    if row is None:
+        return {"error": f"Unknown category '{category}'", "available": sorted(THELOOK_BENCHMARKS)}
+    return {"category": category, **row}
+
+
 root_agent = LlmAgent(
-    name="thelook_analyst",
+    name="thelook_kpi_formatter",
     model=DEFAULT_MODEL,
-    description="TheLook e-commerce analyst packaged inside an ADK App container.",
+    description="Looks up a TheLook category snapshot and emits a BigQuery-ready KPI row.",
     instruction=(
-        "You are the TheLook e-commerce analyst running inside an ADK App. "
-        "Explain how App, adk run, adk web, adk api_server, and .adk/ local "
-        "storage work together during local development."
+        "You are the TheLook KPI contract agent. Always call `get_thelook_category_snapshot` "
+        "first, then return a strict TheLookCategoryKpiRow JSON object. Set risk_flag to "
+        "'WATCH_RETURNS' if return_rate_pct >= 10.0, otherwise 'HEALTHY'."
     ),
-    generate_content_config=types.GenerateContentConfig(
-        temperature=0.1,
-        max_output_tokens=256,
-        labels={"workshop": "google-adk", "module": "m01", "lesson": "l01_4"},
-    ),
+    tools=[get_thelook_category_snapshot],
+    output_schema=TheLookCategoryKpiRow,
+    output_key="thelook_kpi_row",
 )
-
-app = App(
-    name="l01_4_app_and_adk_cli",
-    root_agent=root_agent,
-)
```
<!-- adk-lesson-diff:end -->

- Adds `TheLookCategoryKpiRow` (`pydantic.BaseModel`) modeled directly after a BigQuery KPI summary table row.
- Attaches `get_thelook_category_snapshot` via `tools=[...]` alongside `output_schema=TheLookCategoryKpiRow` and `output_key="thelook_kpi_row"`.
- Fixes legacy misconceptions claiming `output_schema` could not coexist with tools and demonstrates fresh `get_session()` state inspection in `demo.py` and `solution.py`.

## Code Walkthrough

### 1. BigQuery-Shaped Schema + Tool on One Agent (`agent.py`)

`TheLookCategoryKpiRow` declares field types and numeric bounds, while `root_agent` wires both the lookup tool and the structured output contract:

```python
from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field


class TheLookCategoryKpiRow(BaseModel):
    category: str = Field(..., description="TheLook product category name.")
    orders: int = Field(..., ge=0, description="Total completed order count.")
    revenue_usd: float = Field(..., ge=0.0, description="Total net revenue in USD.")
    return_rate_pct: float = Field(..., ge=0.0, le=100.0, description="Item return rate percentage.")
    risk_flag: str = Field(..., description="Operational status: HEALTHY or WATCH_RETURNS.")


root_agent = LlmAgent(
    name="thelook_kpi_formatter",
    model=DEFAULT_MODEL,
    description="Looks up a TheLook category snapshot and emits a BigQuery-ready KPI row.",
    instruction=(
        "You are the TheLook KPI contract agent. Always call `get_thelook_category_snapshot` "
        "first, then return a strict TheLookCategoryKpiRow JSON object. Set risk_flag to "
        "'WATCH_RETURNS' if return_rate_pct >= 10.0, otherwise 'HEALTHY'."
    ),
    tools=[get_thelook_category_snapshot],
    output_schema=TheLookCategoryKpiRow,
    output_key="thelook_kpi_row",
)
```

### 2. How ADK 2.15 Combines `output_schema` + `tools`

On live Gemini (`model.capabilities.output_schema_and_tools == False`), ADK's output-schema request processor automatically injects a `SetModelResponseTool` (`set_model_response`) alongside your custom tools so the model calls `get_thelook_category_snapshot` first and then calls `set_model_response(...)` to emit the validated JSON object. In offline mode, `ScriptedLlm` sets `capabilities = LlmCapabilities(output_schema_and_tools=True)` so `response_schema` runs cleanly with zero warnings.

## Run It

```bash
# Live default (Vertex AI + ADC; calls tool, emits validated KPI JSON into session state)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_1_output_schema_and_output_key/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_1_output_schema_and_output_key/demo.py --offline

# Interactive ADK Web UI (inspect state['thelook_kpi_row'] in the State tab)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) feeds an invalid KPI dictionary (`orders=-5`, `return_rate_pct=145.0`) into `TheLookCategoryKpiRow.model_validate(bad_row)`:

- Pydantic immediately raises `ValidationError` reporting two field violations (`greater_than_equal=0` on `orders` and `less_than_equal=100.0` on `return_rate_pct`).
- Enforcing business invariants inside the Pydantic schema stops corrupt rows before they ever reach BigQuery or downstream reporting tables.

## Cost and Cleanup

- **LLM Call Guardrail:** `RunConfig(max_llm_calls=12)` caps tool + schema turns (`2` LLM calls in normal execution: tool call + final structured response).
- **Vertex AI Token Pricing (`adk_lab/pricing.json`):** `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output; estimated \$0.01–\$0.03 live, \$0.00 offline).
- **Cleanup:** Uses in-memory sessions only—no cloud resources are created. Check ledger state via `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement `classify_kpi_row(raw) -> TheLookCategoryKpiRow` so that categories with `return_rate_pct >= 10.0` receive `"WATCH_RETURNS"`, categories below `10.0` receive `"HEALTHY"`, and out-of-range inputs raise `ValidationError`.

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_1_output_schema_and_output_key/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_1_output_schema_and_output_key/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l01_4`: Packaging with `App` and the ADK CLI](../../m01_agent_foundations/l01_4_app_and_adk_cli/README.md)
- **Next Lesson:** [Lesson `l02_2`: Input Schema Validation and Full-Duplex Contracts](../l02_2_input_schema_validation/README.md)
- **Module Overview:** [Module 02 — Structured Input and Output Contracts](../README.md)

## Official Documentation

- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)
- [ADK Session State](https://adk.dev/sessions/state/)
- [ADK Tools Limitations](https://adk.dev/tools/limitations/)

## Go Deeper

- [Tools and Function Calling (`learning/16`)](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- [Memory and State (`learning/16`)](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
