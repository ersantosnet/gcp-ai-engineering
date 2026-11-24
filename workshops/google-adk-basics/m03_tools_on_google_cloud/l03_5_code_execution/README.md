# Lesson `l03_5`: Exact Quantitative Analysis with `BuiltInCodeExecutor`

> **Estimated time:** 20–25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live) | **Google Cloud services:** Vertex AI (Gemini Managed Code Execution)

## Why This Matters

Large language models predict tokens probabilistically—they are unreliable calculators for multi-step financial arithmetic, cohort compounding, and margin adjustments. Asking an LLM to compute return-adjusted net gross profit mentally risks silent rounding drift that undermines executive trust in your TheLook KPI analyst.

In ADK 2.15, attaching **`BuiltInCodeExecutor()`** (`from google.adk.code_executors import BuiltInCodeExecutor`) instructs Gemini to generate and execute Python inside Google's managed stateless sandbox and ground its final reply in the exact Python stdout—requiring zero local container setup and zero deprecation warnings. (Note: `VertexAiCodeExecutor` is **deprecated in ADK 2.15.0** and removed from `google-adk[gcp]`; never import it in new code.)

## Learning Objectives

1. Attach `BuiltInCodeExecutor()` to `LlmAgent(code_executor=BuiltInCodeExecutor())` for exact, verifiable unit-economics calculations.
2. Recognize why `VertexAiCodeExecutor` is deprecated in ADK 2.15 and should never be imported in production agents.
3. Understand the stateless sandbox boundary of `BuiltInCodeExecutor` (no VPC sockets, no direct GCS reads, no custom `pip` installs) and when to graduate to `AgentEngineSandboxCodeExecutor` or `CloudRunSandboxCodeExecutor` in [`workshops/google-adk-advanced/README.md`](../../../google-adk-advanced/README.md) (`m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution`).
4. Cross-check LLM-generated financial calculations against deterministic Python unit tests (`compute_thelook_unit_economics`).

## 🧠 Intuition First

- **What it does:** `BuiltInCodeExecutor` enables Gemini's native server-side Python code-execution capability. Instead of guessing `184250 * (1 - 0.084) * (1 - 0.42)`, Gemini emits an executable Python block, runs it inside an isolated Vertex AI sandbox, inspects the exact output, and formats the executive answer.
- **Why you care:** Offloading arithmetic to a real Python interpreter eliminates mental-math hallucinations with one line of configuration and zero extra infrastructure to provision or tear down.
- **Knob to turn:** Combine `code_executor=BuiltInCodeExecutor()` with `temperature=0.1` so the generated Python formulas stay crisp and repeatable; increase `max_output_tokens=512` to leave room for both the code block and formatted executive summary.
- **Python intuition:**
  ```python
  # illustrative
  aov = round(184250.0 / 1420, 2)                    # 129.75
  net_revenue = round(184250.0 * (1 - 0.084), 2)     # 168773.00
  net_gross_profit = round(net_revenue * (1 - 0.42), 2)  # 97888.34
  ```
- **Worked example:** For `Outerwear & Coats` (`1,420` orders, \$184,250.00 gross revenue, `8.4%` return rate, `42%` cost-of-goods ratio), exact Python evaluation yields:
  - **Average Order Value (AOV):** `\$184,250.00 / 1,420 = \$129.75`
  - **Net Revenue after returns:** `\$184,250.00 * 0.916 = \$168,773.00`
  - **Net Gross Profit (`58%` margin):** `\$168,773.00 * 0.58 = \$97,888.34`
- **Go deeper:** Review floating-point accuracy and rounding discipline in [`learning/00-math-for-ai/06_numerics_and_precision.ipynb`](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb) and tool execution mechanics in [`learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb`](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb).

## Architecture

```mermaid
flowchart LR
    Prompt["Analyst Prompt<br/>(Orders, Gross Revenue, Return Rate, COGS)"] --> Agent["LlmAgent: thelook_code_execution_analyst<br/>(code_executor=BuiltInCodeExecutor)"]
    Agent --> Gemini["Vertex AI Gemini<br/>(Writes Python Script)"]
    Gemini --> Sandbox["Gemini Managed Python Sandbox<br/>(Stateless, No VPC/GCS)"]
    Sandbox --> Result["Exact Stdout<br/>(AOV=129.75, NetRev=168773.00, Profit=97888.34)"]
    Result --> Gemini --> Reply["Verified Executive Summary"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/agent.py
+++ m03_tools_on_google_cloud/l03_5_code_execution/agent.py
@@ -1,3 +1,3 @@
-"""Comparing public Google Search grounding and enterprise Vertex AI Search grounding."""
+"""Exact TheLook e-commerce unit-economics calculations via BuiltInCodeExecutor."""
 
 from __future__ import annotations
@@ -6,53 +6,24 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.tools import AgentTool, VertexAiSearchTool, google_search
+from google.adk.code_executors import BuiltInCodeExecutor
+from google.genai import types
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
-PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT") or "my-project-id"
-SEARCH_LOCATION = os.getenv("THELOOK_SEARCH_LOCATION", "global")
-DATA_STORE_NAME = (
-    os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID")
-    or os.getenv("THELOOK_SEARCH_DATA_STORE_ID")
-    or "thelook-policies-ds"
-)
-DATA_STORE_PATH = (
-    f"projects/{PROJECT_ID}/locations/{SEARCH_LOCATION}"
-    f"/collections/default_collection/dataStores/{DATA_STORE_NAME}"
-)
-
-web_search_agent = LlmAgent(
-    name="thelook_web_researcher",
-    model=DEFAULT_MODEL,
-    description="Grounds answers in live public web results using Google Search.",
-    instruction=(
-        "ROLE:WEB_SEARCH. Use Google Search to gather concise public e-commerce "
-        "return-rate benchmarks and cite sources."
-    ),
-    tools=[google_search],
-)
-
-policy_search_agent = LlmAgent(
-    name="thelook_policy_researcher",
-    model=DEFAULT_MODEL,
-    description="Grounds answers in internal TheLook policy documents via Vertex AI Search.",
-    instruction=(
-        "ROLE:POLICY_SEARCH. Use Vertex AI Search over the TheLook policy data store "
-        "to cite exact return-window, supervisor-approval, and SLA rules."
-    ),
-    tools=[VertexAiSearchTool(data_store_id=DATA_STORE_PATH, max_results=5)],
-)
 
 root_agent = LlmAgent(
-    name="thelook_grounding_coordinator",
+    name="thelook_code_execution_analyst",
     model=DEFAULT_MODEL,
-    description="Compares public web benchmarks with internal TheLook policies.",
+    description="Computes exact TheLook revenue, return-adjusted margin, and AOV using Python execution.",
     instruction=(
-        "ROLE:GROUNDING_COORDINATOR. Call `thelook_web_researcher` for public apparel "
-        "benchmarks and `thelook_policy_researcher` for internal TheLook rules, then "
-        "compare both sources clearly."
+        "You are a quantitative TheLook e-commerce analyst. For every arithmetic, "
+        "margin, or cohort calculation, ALWAYS write and execute Python code with "
+        "BuiltInCodeExecutor instead of estimating mentally. Report exact values to "
+        "two decimal places."
     ),
-    tools=[
-        AgentTool(agent=web_search_agent, include_plugins=False),
-        AgentTool(agent=policy_search_agent, include_plugins=False),
-    ],
+    code_executor=BuiltInCodeExecutor(),
+    generate_content_config=types.GenerateContentConfig(
+        temperature=0.1,
+        max_output_tokens=512,
+        labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_5"},
+    ),
 )
```
<!-- adk-lesson-diff:end -->

- Imports `BuiltInCodeExecutor` from `google.adk.code_executors` and attaches `code_executor=BuiltInCodeExecutor()` on `root_agent`.
- Configures `GenerateContentConfig(temperature=0.1, max_output_tokens=512, labels={...})` for repeatable quantitative code generation and billing attribution.
- Explicitly avoids deprecated `VertexAiCodeExecutor` (zero deprecation warnings) and maps the graduation path to Agent Sandbox in `google-adk-advanced`.

## Code Walkthrough

### 1. Declarative `BuiltInCodeExecutor` Agent (`agent.py`)

Attaching `BuiltInCodeExecutor()` takes a single parameter on `LlmAgent`:

```python
from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor
from google.genai import types

root_agent = LlmAgent(
    name="thelook_code_execution_analyst",
    model=DEFAULT_MODEL,
    description="Computes exact TheLook revenue, return-adjusted margin, and AOV using Python execution.",
    instruction=(
        "You are a quantitative TheLook e-commerce analyst. For every arithmetic, "
        "margin, or cohort calculation, ALWAYS write and execute Python code with "
        "BuiltInCodeExecutor instead of estimating mentally. Report exact values to "
        "two decimal places."
    ),
    code_executor=BuiltInCodeExecutor(),
    generate_content_config=types.GenerateContentConfig(
        temperature=0.1,
        max_output_tokens=512,
        labels={"workshop": "google-adk", "module": "m03", "lesson": "l03_5"},
    ),
)
```

In `--offline` mode, `demo.py` passes a deep copy (`lesson_agent.root_agent.model_copy(deep=True)`) so `adk_lab.offline.patch_agent_models()` can safely clear `code_executor=None` on the test copy while leaving the module-level `lesson_agent.root_agent.code_executor` intact for Stage 5 inspection.

## Run It

```bash
# Live default (executes Python inside Vertex AI Gemini's managed sandbox)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_5_code_execution/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_5_code_execution/demo.py --offline

# Interactive ADK Web UI (inspect executable_code and code_execution_result parts in Events)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) asserts `isinstance(lesson_agent.root_agent.code_executor, BuiltInCodeExecutor)` and documents two critical architectural boundaries:

1. **Stateless sandbox limits:** `BuiltInCodeExecutor` cannot access private VPC services, read GCS files directly, persist disk state across sessions, or install arbitrary third-party wheels. When your workload requires persistent filesystems or custom libraries over BigQuery extracts, graduate to `AgentEngineSandboxCodeExecutor` / `CloudRunSandboxCodeExecutor` in [`workshops/google-adk-advanced/README.md`](../../../google-adk-advanced/README.md) (`m03_context_engineering_and_extensibility/l03_4_agent_sandbox_code_execution`).
2. **Zero deprecated imports:** `VertexAiCodeExecutor` is deprecated in ADK 2.15 and trips the zero-deprecation gate (`-W error::DeprecationWarning`).

## Cost and Cleanup

- **LLM & Sandbox Guardrails:** `RunConfig(max_llm_calls=12)` and `max_output_tokens=512` bound token spend on `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output; estimated \$0.01–\$0.03 live, \$0.00 offline). Gemini's built-in sandbox is ephemeral and creates zero billed persistent infrastructure.
- **Cleanup:** Zero cloud resources created. Audit ledger entries anytime via `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement:

1. `compute_thelook_unit_economics(orders, gross_revenue, return_rate_pct, cogs_ratio) -> dict[str, float]`: validate input ranges and return exact `aov`, `net_revenue`, and `net_gross_profit` rounded to 2 decimal places.
2. `build_code_execution_agent(model="gemini-3.8-flash") -> LlmAgent`: attach `BuiltInCodeExecutor()` with `temperature=0.1`.

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_5_code_execution/exercise.py

# Reference solution verification (asserts exact unit economics + BuiltInCodeExecutor + offline turn)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_5_code_execution/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l03_4`: Grounding with Google Search and Vertex AI Search](../l03_4_google_search_and_vertex_ai_search/README.md)
- **Next Lesson:** [Module 04 — State, Sessions, and Artifacts (`l04_1`)](../../m04_state_sessions_artifacts/l04_1_session_state_and_templating/README.md)
- **Module Overview:** [Module 03 — Tools on Google Cloud](../README.md)

## Official Documentation

- [ADK Code Execution Integration](https://adk.dev/integrations/code-execution/)
- [ADK Tools Limitations](https://adk.dev/tools/limitations/)
- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)

## Go Deeper

- [Numerics and Precision (`learning/00-math-for-ai`)](../../../../learning/00-math-for-ai/06_numerics_and_precision.ipynb)
- [Tools and Function Calling (`learning/16`)](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- **See Also:** [Google ADK Advanced Workshop (Agent Sandbox Code Execution)](../../../google-adk-advanced/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
