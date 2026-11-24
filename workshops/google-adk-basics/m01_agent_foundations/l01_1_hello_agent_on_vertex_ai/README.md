# Lesson `l01_1`: Hello Agent on Vertex AI

> **Estimated time:** 20–25 min | **Level:** Beginner (L100) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Teams prototyping their first Vertex AI agent frequently mix prompt engineering, credential loading, HTTP client glue, and retry loops into a single monolithic script. That pattern breaks as soon as you want to inspect execution traces in `adk web`, swap Gemini models cleanly via environment variables, or promote the same agent definition from local development to Vertex AI Agent Runtime.

In this opening lesson of the **TheLook e-commerce analyst** scenario (`bigquery-public-data.thelook_ecommerce`), you separate the declarative agent definition (`agent.py`) from the runtime execution harness (`demo.py`). You also establish three ADK 2.15 production habits right away: keyless Application Default Credentials (ADC), identifier-safe naming for `NestedAgentLoader`, and accurate understanding of `LlmAgent.mode`.

## Learning Objectives

1. Author a minimal, declarative `LlmAgent` in `agent.py` with zero runtime glue, zero `try`/`except` blocks, and zero import-time Google Cloud calls.
2. Configure Vertex AI Gemini model selection (`GEMINI_MODEL=gemini-3.8-flash`) with keyless ADC and warning-free dual enterprise environment variables.
3. Distinguish ADK 2.15 `LlmAgent.mode` delegation literals (`'chat'`, `'task'`, `'single_turn'`) from Pydantic schema validation.
4. Execute the standardized 6-stage `adk_lab.demo` lifecycle in both live Vertex AI mode (default) and deterministic `--offline` CI mode.

## 🧠 Intuition First

- **What it does:** `LlmAgent` packages a model ID, a unique Python-identifier name, a discovery description, and a system instruction into one immutable-style specification object that any ADK runner (`adk web`, `adk run`, `InMemoryRunner`, or Agent Runtime) can load and invoke.
- **Why you care:** Keeping `agent.py` strictly declarative guarantees that loading your agent package never triggers network calls, never leaks offline test fakes into production code, and stays portable across local CLI runs and hosted deployments.
- **Knob to turn:** `DEFAULT_MODEL` (`GEMINI_MODEL`, defaulting to `gemini-3.8-flash`) trades latency and per-million-token cost against reasoning depth; `instruction` constrains domain scope and prevents hallucinated query rows before BigQuery tools are attached in Module 03.
- **Python intuition:**
  ```python
  # illustrative
  turn_cost_usd = (prompt_tokens * 0.75 + output_tokens * 3.75) / 1_000_000
  ```
- **Worked example:** A single TheLook KPI definition turn with `600` input tokens and `180` output tokens on `gemini-3.8-flash` (`\$0.75/1M` input, `\$3.75/1M` output) costs `\$0.001125`—under two-tenths of one cent. Over `1,000` interactive analyst questions of the same shape, total model spend is `\$1.125`.
- **Go deeper:** Explore the underlying agent loop mechanics in [`learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb`](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb) and model cost routing in [`demos/adk-model-routing/README.md`](../../../../demos/adk-model-routing/README.md).

## Architecture

```mermaid
flowchart LR
    U["Analyst Prompt<br/>(TheLook KPI Question)"] --> Demo["6-Stage Runner<br/>(adk_lab.demo / adk web)"]
    Demo --> Agent["LlmAgent: thelook_analyst<br/>(agent.py declarative spec)"]
    Agent --> Vertex["Vertex AI Gemini<br/>(gemini-3.8-flash via ADC)"]
    Vertex --> Events["Event Stream<br/>(Final Text + Usage Metadata)"]
    Events --> U
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- /dev/null
+++ m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/agent.py
@@ -0,0 +1,29 @@
+"""Minimal TheLook e-commerce analyst LlmAgent on Vertex AI."""
+
+from __future__ import annotations
+
+import os
+
+from google.adk.agents import LlmAgent
+
+DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+
+root_agent = LlmAgent(
+    name="thelook_analyst",
+    model=DEFAULT_MODEL,
+    description=(
+        "Foundational TheLook e-commerce analyst that explains KPI concepts, "
+        "dataset tables, and Vertex AI agent fundamentals."
+    ),
+    instruction=(
+        "You are the TheLook e-commerce analyst working over the "
+        "bigquery-public-data.thelook_ecommerce catalog (orders, order_items, "
+        "products, users). Answer questions concisely with clear retail KPI "
+        "definitions, and never fabricate live query results when no database "
+        "tool is attached."
+    ),
+    # Delegation `mode` (default None -> 'chat' for sub-agents, 'single_turn' in workflows):
+    #   'chat'        -> conversational transfer via transfer_to_agent
+    #   'task'        -> multi-turn task completion ending in finish_task
+    #   'single_turn' -> one-shot inline sub-agent invocation without user chat
+)
```
<!-- adk-lesson-diff:end -->

- Introduces the baseline Stage 1 `root_agent` (`thelook_analyst`) targeting `gemini-3.8-flash` via `GEMINI_MODEL`.
- Scopes the analyst instruction explicitly to the four core `bigquery-public-data.thelook_ecommerce` tables (`orders`, `order_items`, `products`, `users`) and prohibits fabricating live database rows.
- Documents accurate ADK 2.15 `LlmAgent.mode` delegation semantics (`'chat'`, `'task'`, `'single_turn'`), replacing legacy misconceptions that `mode` controlled Pydantic schemas.

## Code Walkthrough

### 1. Declarative Agent Definition (`agent.py`)

`agent.py` stays compact and imports only standard library `os` and `LlmAgent`. Because no cloud client is instantiated at import time, `NestedAgentLoader` can discover the lesson immediately:

```python
from google.adk.agents import LlmAgent

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

root_agent = LlmAgent(
    name="thelook_analyst",
    model=DEFAULT_MODEL,
    description=(
        "Foundational TheLook e-commerce analyst that explains KPI concepts, "
        "dataset tables, and Vertex AI agent fundamentals."
    ),
    instruction=(
        "You are the TheLook e-commerce analyst working over the "
        "bigquery-public-data.thelook_ecommerce catalog (orders, order_items, "
        "products, users). Answer questions concisely with clear retail KPI "
        "definitions, and never fabricate live query results when no database "
        "tool is attached."
    ),
)
```

### 2. Six-Stage Demo Runner (`demo.py`)

`demo.py` wraps `lesson_agent.root_agent` inside `run_lesson_demo` so every lesson shares identical Preflight, Build, Run, Inspect, Break-It, and Cleanup stages:

```python
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent
```

In live mode, `adk_lab.preflight` checks your ADC credentials and confirms `aiplatform.googleapis.com` is enabled before sending a single prompt; missing credentials exit cleanly with code `2`. In `--offline` mode, `ScriptedLlm` replays `offline_script.json` with zero network calls and validates the `expect` block automatically.

## Run It

Make sure you completed [`m00_setup/README.md`](../../m00_setup/README.md) first, then run from the repository root:

```bash
# Live default (Vertex AI + ADC; exits code 2 if credentials are missing)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) in `demo.py` triggers two controlled Pydantic validation failures directly on `LlmAgent`:

1. **Invalid digit-leading agent name (`name="01_invalid_agent"`):** ADK requires every `LlmAgent.name` to be a valid Python identifier (and not the reserved `"user"` identifier) so routing tables, tool namespaces, and `NestedAgentLoader` paths remain unambiguous.
2. **Invalid `mode="strict_json"`:** ADK 2.15 restricts `LlmAgent.mode` to `'chat'`, `'task'`, or `'single_turn'` (controlling sub-agent delegation behavior). For strict JSON schemas, use `input_schema` and `output_schema` in Module 02 instead.

## Cost and Cleanup

- **LLM Call Guardrail:** `demo.py` enforces `RunConfig(max_llm_calls=12)` (configurable via `--max-llm-calls`). This single-turn lesson uses `1` LLM call.
- **Vertex AI Token Pricing (`adk_lab/pricing.json`):** `gemini-3.8-flash` is priced at \$0.75/1M input tokens and \$3.75/1M output tokens (`gemini-3.5-flash-lite` is \$0.25/1M input and \$1.50/1M output). Offline runs incur \$0.00.
- **Cleanup & Teardown Ledger:** This lesson creates no persistent cloud resources. Pass `--keep` on later lessons that create cloud artifacts if you want to inspect them before running `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement:

1. `build_thelook_analyst(name: str, model: str) -> LlmAgent`: reject non-identifier or `"user"` names with `ValueError` and return a scoped TheLook `LlmAgent`.
2. `validate_agent_mode(mode: str) -> bool`: return `True` only for `'chat'`, `'task'`, and `'single_turn'`.

Verify your work against the reference solution:

```bash
# Starter stub (expected to raise NotImplementedError until you implement the TODOs)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/solution.py --offline
```

## Builds On and Next

- **Builds On:** [`m00_setup` — Environment Setup and Preflight](../../m00_setup/README.md)
- **Next Lesson:** [Lesson `l01_2`: Runner, Sessions, and Event Streams](../l01_2_runner_sessions_and_events/README.md)
- **Module Overview:** [Module 01 — Agent Foundations on Vertex AI](../README.md)

## Official Documentation

- [Google ADK Documentation](https://adk.dev/)
- [ADK 2.0 Overview](https://adk.dev/2.0/)
- [ADK Agents Overview](https://adk.dev/agents/)
- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)
- [ADK Supported Models](https://adk.dev/agents/models/)
- [Google Gemini Models in ADK](https://adk.dev/agents/models/google-gemini/)
- [ADK on Google Cloud](https://adk.dev/get-started/google-cloud/)
- [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)
- [Gemini 3.8 Flash on Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash)

## Go Deeper

- [Agent Loop From Scratch (`learning/16`)](../../../../learning/16-agents-and-tool-use/01_agent_loop_from_scratch.ipynb)
- [Agents and Tool Use Curriculum (`learning/16`)](../../../../learning/16-agents-and-tool-use/README.md)
- **See Also:** [ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
