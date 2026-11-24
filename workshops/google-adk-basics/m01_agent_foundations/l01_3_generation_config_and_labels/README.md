# Lesson `l01_3`: Generation Config, Thinking, Safety, and Billing Labels

> **Estimated time:** 20–25 min | **Level:** Beginner (L100–L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Default model sampling settings are designed for open-ended brainstorming rather than repeatable financial reporting. When an executive asks TheLook's analyst for a two-sentence KPI briefing twice in a row, unconstrained sampling produces inconsistent wording, verbose token tails that inflate latency and cost, and unlabeled Vertex AI requests that finance teams cannot attribute to a product or workshop in Cloud Billing exports.

This lesson attaches an explicit `types.GenerateContentConfig` to `LlmAgent` combining four production levers: low-variance decoding (`temperature`, `top_p`, `max_output_tokens`), explicit `ThinkingConfig` budget control, explicit `SafetySetting` thresholds, and lowercase GCP `labels` for per-agent Vertex AI chargeback.

## Learning Objectives

1. Tune decoding determinism and output token ceilings with `types.GenerateContentConfig(temperature, top_p, max_output_tokens)`.
2. Control reasoning latency and token spend using `types.ThinkingConfig(thinking_budget=...)`.
3. Configure explicit `types.SafetySetting` thresholds alongside Vertex AI billing attribution `labels` (and understand per-invocation `RunConfig(labels=...)` merging).
4. Avoid ADK's forbidden `GenerateContentConfig` field trap (`system_instruction`, `tools`, `response_schema`) and GCP label-syntax errors.

## 🧠 Intuition First

- **What it does:** `GenerateContentConfig` shapes how Vertex AI samples the next token at every step—scaling token logits by `temperature`, truncating the probability tail at cumulative mass `top_p`, capping output length at `max_output_tokens`, budgeting hidden reasoning tokens with `ThinkingConfig`, and tagging the billing record with `labels`.
- **Why you care:** Output tokens cost **5x** more than input tokens on `gemini-3.8-flash` (\$3.75/1M vs \$0.75/1M). Setting `max_output_tokens=256` and `thinking_budget=0` for straightforward summaries eliminates surprise latency spikes and caps worst-case cost per turn.
- **Knob to turn:** Lower `temperature` (`0.0–0.2`) for KPI reporting and SQL planning; raise `thinking_budget` (or omit `0`) only for multi-step root-cause analysis where reasoning depth justifies extra thinking tokens.
- **Python intuition:**
  ```python
  # illustrative
  max_output_cost_per_turn = (256 * 3.75) / 1_000_000  # <= $0.00096 cap per reply
  ```
- **Worked example:** Consider `1,000` executive summary turns of `1,200` input tokens each on `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output). Capping replies at `256` output tokens (`\$0.00096` output/turn) instead of letting verbose answers run to `1,200` output tokens (`\$0.0045` output/turn) cuts output spend from `\$4.50` to `\$0.96`—a **78.7%** output cost reduction. Routing simple classifiers to `gemini-3.5-flash-lite` (\$0.25/1M input, \$1.50/1M output) trims spend even further.
- **Go deeper:** Review softmax temperature and entropy mechanics in [`learning/00-math-for-ai/03_probability_and_information.ipynb`](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) and Vertex AI cost options in [`demos/vertex-consumption-options/README.md`](../../../../demos/vertex-consumption-options/README.md).

## Architecture

```mermaid
flowchart LR
    Agent["LlmAgent: thelook_analyst"] --> GenCfg["GenerateContentConfig<br/>(temp=0.1, top_p=0.9, max=256)"]
    GenCfg --> Think["ThinkingConfig<br/>(thinking_budget=0)"]
    GenCfg --> Safe["SafetySetting<br/>(BLOCK_MEDIUM_AND_ABOVE)"]
    GenCfg --> Labels["Vertex Billing Labels<br/>(workshop, module, lesson, scenario)"]
    Think --> Vertex["Vertex AI Gemini<br/>(gemini-3.8-flash)"]
    Safe --> Vertex
    Labels --> Billing["Cloud Billing Export<br/>(Chargeback by Label)"]
    Vertex --> Reply["Deterministic 2-Sentence Brief"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m01_agent_foundations/l01_2_runner_sessions_and_events/agent.py
+++ m01_agent_foundations/l01_3_generation_config_and_labels/agent.py
@@ -1,3 +1,3 @@
-"""Multi-turn TheLook analyst demonstrating Runner sessions and event streams."""
+"""TheLook analyst configured with deterministic GenerateContentConfig and billing labels."""
 
 from __future__ import annotations
@@ -6,6 +6,26 @@
 
 from google.adk.agents import LlmAgent
+from google.genai import types
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+
+ANALYST_GEN_CONFIG = types.GenerateContentConfig(
+    temperature=0.1,
+    top_p=0.9,
+    max_output_tokens=256,
+    thinking_config=types.ThinkingConfig(thinking_budget=0),
+    safety_settings=[
+        types.SafetySetting(
+            category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
+            threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
+        ),
+    ],
+    labels={
+        "workshop": "google-adk",
+        "module": "m01",
+        "lesson": "l01_3",
+        "scenario": "thelook_analyst",
+    },
+)
 
 root_agent = LlmAgent(
@@ -13,13 +33,11 @@
     model=DEFAULT_MODEL,
     description=(
-        "Multi-turn TheLook e-commerce analyst that tracks active category, "
-        "quarter, and region context across turns in a single ADK session."
+        "Deterministic TheLook e-commerce analyst configured with low-temperature "
+        "sampling, thinking budget controls, safety settings, and Vertex AI billing labels."
     ),
     instruction=(
-        "You are the TheLook e-commerce analyst working over "
-        "bigquery-public-data.thelook_ecommerce (orders, order_items, products, "
-        "users). Remember the analyst's active product category, reporting "
-        "quarter, and country across turns within the same session, reference "
-        "that scope in follow-up answers, and never fabricate live database rows."
+        "You are the TheLook e-commerce analyst. Give concise, factual executive "
+        "answers in at most two sentences with deterministic terminology."
     ),
+    generate_content_config=ANALYST_GEN_CONFIG,
 )
```
<!-- adk-lesson-diff:end -->

- Imports `google.genai.types` and defines a reusable `ANALYST_GEN_CONFIG` (`types.GenerateContentConfig`) passed into `LlmAgent(generate_content_config=ANALYST_GEN_CONFIG)`.
- Sets `temperature=0.1`, `top_p=0.9`, `max_output_tokens=256`, and `thinking_config=types.ThinkingConfig(thinking_budget=0)` for fast, repeatable executive answers.
- Attaches explicit `SafetySetting` thresholds and lowercase Vertex AI billing `labels` (`workshop`, `module`, `lesson`, `scenario`) for FinOps attribution.

## Code Walkthrough

### 1. Deterministic `GenerateContentConfig` (`agent.py`)

`ANALYST_GEN_CONFIG` keeps all sampling, thinking, safety, and billing metadata declarative inside `agent.py`:

```python
from google.adk.agents import LlmAgent
from google.genai import types

ANALYST_GEN_CONFIG = types.GenerateContentConfig(
    temperature=0.1,
    top_p=0.9,
    max_output_tokens=256,
    thinking_config=types.ThinkingConfig(thinking_budget=0),
    safety_settings=[
        types.SafetySetting(
            category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
            threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
        ),
    ],
    labels={
        "workshop": "google-adk",
        "module": "m01",
        "lesson": "l01_3",
        "scenario": "thelook_analyst",
    },
)
```

If an individual request needs extra per-invocation tags (such as a tenant or request tier), ADK 2.15 merges `RunConfig(labels=...)` cleanly onto the agent-level `GenerateContentConfig.labels` at call time.

### 2. Label Validation Helper (`demo.py`)

`demo.py` includes `validate_vertex_billing_labels` to enforce Google Cloud's lowercase label constraint (`^[a-z][a-z0-9_-]{0,62}$`) before a request ever leaves the client:

```python
def validate_vertex_billing_labels(labels: Mapping[str, str]) -> None:
    for key, val in labels.items():
        if not GCP_LABEL_RE.match(key):
            raise ValueError(
                f"Invalid Vertex AI billing label key {key!r}: must match {GCP_LABEL_RE.pattern}."
            )
```

## Run It

```bash
# Live default (Vertex AI + ADC with billing labels attached)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_3_generation_config_and_labels/demo.py

# Deterministic offline CI mode (zero cloud calls)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_3_generation_config_and_labels/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it`) proves two real configuration guardrails:

1. **Forbidden `GenerateContentConfig` field (`system_instruction=...`):** ADK validates `generate_content_config` when constructing `LlmAgent` and rejects fields owned by ADK itself (`system_instruction`, `tools`, `response_schema`). Always configure those via `LlmAgent(instruction=..., tools=..., output_schema=...)`.
2. **Uppercase Vertex AI billing label (`{"CostCenter": "RetailOps"}`):** Google Cloud rejects uppercase label keys/values at request time; catching `ValueError` locally prevents avoidable HTTP `400` failures in production.

## Cost and Cleanup

- **LLM Call & Token Guardrails:** `RunConfig(max_llm_calls=12)` plus `max_output_tokens=256` and `thinking_budget=0` bound both call count and per-turn token output.
- **Vertex AI Pricing (`adk_lab/pricing.json`):** `gemini-3.8-flash` (\$0.75/1M input, \$3.75/1M output) and `gemini-3.5-flash-lite` (\$0.25/1M input, \$1.50/1M output). Offline runs incur \$0.00.
- **Cleanup:** No persistent cloud resources are provisioned. Verify ledger state anytime with `uv run --directory workshops/google-adk-basics python infra/teardown.py --dry-run`.

## Exercise

Open [`exercise.py`](./exercise.py) and implement `build_analyst_generation_config(temperature, max_output_tokens, thinking_budget, labels) -> types.GenerateContentConfig` with full bounds validation (`0.0 <= temperature <= 2.0`, `max_output_tokens >= 16`, `thinking_budget >= 0`, and lowercase GCP label regex validation).

```bash
# Starter stub (raises NotImplementedError until implemented)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_3_generation_config_and_labels/exercise.py

# Reference solution verification (deterministic offline check)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_3_generation_config_and_labels/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l01_2`: Runner, Sessions, and Event Streams](../l01_2_runner_sessions_and_events/README.md)
- **Next Lesson:** [Lesson `l01_4`: Packaging with `App` and the ADK CLI](../l01_4_app_and_adk_cli/README.md)
- **Module Overview:** [Module 01 — Agent Foundations on Vertex AI](../README.md)

## Official Documentation

- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)
- [Google Gemini Models in ADK](https://adk.dev/agents/models/google-gemini/)
- [ADK RunConfig](https://adk.dev/runtime/runconfig/)
- [Gemini 3.8 Flash on Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash)
- [Gemini 3.5 Flash-Lite on Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-5-flash-lite)

## Go Deeper

- [Probability and Information (`learning/00-math-for-ai`)](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb)
- **See Also:** [Vertex AI Consumption Options Demo](../../../../demos/vertex-consumption-options/README.md)
- **See Also:** [ADK Model Routing Demo](../../../../demos/adk-model-routing/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
