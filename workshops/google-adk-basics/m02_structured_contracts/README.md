# Module 02 — Structured Input and Output Contracts

> **Module Scope:** **2 Progressive Lessons (`l02_1`–`l02_2`)** · **Runtime:** Google ADK `2.15.x` + Pydantic v2 (`BaseModel`, `Field`, `ValidationError`) · **Scenario:** BigQuery-Compatible TheLook KPI Rows and Typed Analytics Requests

## Executive Overview

Unstructured markdown paragraphs are easy for humans to skim and fragile for production data pipelines to parse. When an analyst agent emits *"Outerwear looks healthy at roughly \$184k"*, any downstream BigQuery loader, Looker table, or orchestrator breaks silently on missing keys, stringified percentages, or out-of-range metrics. Module 02 transforms the TheLook analyst from a free-text responder into a strongly typed software component backed by Pydantic v2 contracts on **both** the outbound (`output_schema` + `output_key`) and inbound (`input_schema`) boundaries.

This module also corrects three pervasive misconceptions from earlier workshop drafts:

1. **Combining `output_schema` with `tools`:** ADK 2.15 supports attaching tools and `output_schema` on the same `LlmAgent` (injecting `set_model_response` on live Gemini automatically when `model.capabilities.output_schema_and_tools` is `False`).
2. **Dual `input_schema` semantics:** Root-agent invocation validates inbound JSON inside `LlmAgent._validate_input_data()` before calling Vertex AI (raising `ValidationError` with `0` tokens billed), while wrapping the same agent in `AgentTool(include_plugins=False)` publishes its Pydantic fields as typed tool parameters for calling coordinators.
3. **Consolidated contract curriculum:** Legacy `schema_01_input` and `schema_02_input_output` are consolidated cleanly into `l02_2_input_schema_validation`, removing obsolete `has_api_key = True` and fake fallback patterns.

## Module 02 Contract Pipeline Architecture

```mermaid
flowchart LR
    Caller["Inbound Caller<br/>(JSON Payload or Coordinator)"] --> InGate["LlmAgent._validate_input_data()<br/>(input_schema=TheLookQueryRequest)"]
    InGate -- "Malformed / Out of Bounds" --> FailFast["ValidationError<br/>(0 LLM Calls Billed)"]
    InGate -- "Validated Input" --> Agent["LlmAgent + Lookup Tool<br/>(set_model_response / response_schema)"]
    Agent --> OutGate["Pydantic Output Validation<br/>(output_schema=TheLookCategoryKpiRow / Brief)"]
    OutGate --> State["session.state[output_key]<br/>(Re-Fetched via get_session())"]
    State --> Sink["Downstream BigQuery Loader /<br/>Coordinator Agent"]
```

## Module 02 Lesson Map (`l02_1`–`l02_2`)

Each lesson folder contains a complete 7-file bundle (`__init__.py`, `agent.py`, `demo.py`, `exercise.py`, `solution.py`, `offline_script.json`, and a deep conceptual `README.md`).

| Lesson | Topic & Engineering Focus | Primary ADK `2.15` & Pydantic APIs | Legacy Origin |
| :--- | :--- | :--- | :--- |
| **[`l02_1`](./l02_1_output_schema_and_output_key/README.md)** | **Structured Output Contracts (`output_schema` and `output_key`)** | `output_schema`, `output_key`, `tools=[...]` + `set_model_response`, `get_session()`, `BaseModel` | `schema_00_output` |
| **[`l02_2`](./l02_2_input_schema_validation/README.md)** | **Input Schema Validation and Full-Duplex Contracts** | `input_schema`, `LlmAgent._validate_input_data()`, `ValidationError`, `AgentTool(include_plugins=False)._get_declaration()` | `schema_01_input` + `schema_02_input_output` *(merged)* |

## Direct Artifact Index by Lesson

| Lesson ID | Guide (`README.md`) | Declarative Agent (`agent.py`) | 6-Stage CLI Demo (`demo.py`) | Starter Stub (`exercise.py`) | Reference Solution (`solution.py`) | Offline Script (`offline_script.json`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`l02_1`** | [`README.md`](./l02_1_output_schema_and_output_key/README.md) | [`agent.py`](./l02_1_output_schema_and_output_key/agent.py) | [`demo.py`](./l02_1_output_schema_and_output_key/demo.py) | [`exercise.py`](./l02_1_output_schema_and_output_key/exercise.py) | [`solution.py`](./l02_1_output_schema_and_output_key/solution.py) | [`offline_script.json`](./l02_1_output_schema_and_output_key/offline_script.json) |
| **`l02_2`** | [`README.md`](./l02_2_input_schema_validation/README.md) | [`agent.py`](./l02_2_input_schema_validation/agent.py) | [`demo.py`](./l02_2_input_schema_validation/demo.py) | [`exercise.py`](./l02_2_input_schema_validation/exercise.py) | [`solution.py`](./l02_2_input_schema_validation/solution.py) | [`offline_script.json`](./l02_2_input_schema_validation/offline_script.json) |

## Key Intuitions and Systems Invariants

1. **Tools + `output_schema` Coexist Cleanly (`l02_1`):** On live Gemini (`output_schema_and_tools == False`), ADK injects `set_model_response` alongside custom tools so one agent can both query data and emit a validated Pydantic row; `ScriptedLlm` sets `output_schema_and_tools=True` for deterministic offline CI without deprecation warnings.
2. **Always Re-Fetch State via `get_session()` (`l02_1`, `l02_2`):** `output_key` commits validated dictionaries to `session.state` during `append_event()`. Read updated values from `await session_service.get_session(...)`, never from the stale return value of `create_session()`.
3. **Zero-Token Pre-LLM Rejection (`l02_2`):** Setting `input_schema` on a root `LlmAgent` enforces Pydantic validation inside `BaseNode` / `LlmAgent._validate_input_data()` before invoking Vertex AI, saving tokens and catching malformed API inputs deterministically (`turn_counter == 0`).
4. **Typed Tool Parameters via `AgentTool` (`l02_2`):** Wrapping an `input_schema`-configured specialist inside `AgentTool(agent=..., include_plugins=False)` publishes individual Pydantic fields (`category`, `lookback_days`, `include_returns`) in the parent coordinator's tool schema rather than a single untyped `request` string.

## Schema Design Decision Matrix

| Boundary Requirement | Recommended ADK Contract | Behavior on Invalid Payload |
| :--- | :--- | :--- |
| Downstream BigQuery table / API expects exact columns | `output_schema=MyRowModel` + `output_key="row"` | Retries / rejects schema mismatch; persists validated dict to `session.state` |
| Agent must call tools *and* emit strict JSON | `tools=[...]` + `output_schema=MyRowModel` | ADK injects `set_model_response` on live Gemini automatically |
| Reject malformed caller JSON before spending tokens | `input_schema=MyRequestModel` on root `LlmAgent` | Raises `pydantic.ValidationError` inside `_validate_input_data()` (`0` LLM calls) |
| Expose typed arguments to a parent coordinator | `AgentTool(agent=specialist, include_plugins=False)` | Publishes `MyRequestModel` properties directly in `FunctionDeclaration` |

## Module 02 Production Guardrails Checklist

| Guardrail ID | Architectural Invariant | Anti-Pattern to Avoid | Verification Mechanism |
| :--- | :--- | :--- | :--- |
| **`G-02.1`** | Bounded BigQuery-aligned `output_schema` + `output_key` + `get_session()` | Freeform prose regex parsing or unvalidated negative counts/rates | `l02_1/demo.py` Stage 5 + `solution.py` `ValidationError` & state assertions |
| **`G-02.2`** | Pre-LLM `input_schema` rejection (`0` LLM calls) + typed `AgentTool` schema | Sending unvalidated plain text to Gemini or omitting `include_plugins=False` | `l02_2/demo.py` Stage 5 (`turn_counter == 0`) + `solution.py` declaration check |

## Quickstart and Verification Commands

Complete [Module 01](../m01_agent_foundations/README.md) first, then run both Module 02 lessons live (default) or deterministically offline:

```bash
# Run Lesson l02_1 live on Vertex AI (tool + output_schema + output_key)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_1_output_schema_and_output_key/demo.py

# Run Lesson l02_2 live on Vertex AI (full-duplex input_schema + output_schema)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/demo.py

# Run both Module 02 demos and reference solutions offline (zero cloud calls)
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_1_output_schema_and_output_key/demo.py --offline
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/demo.py --offline
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_1_output_schema_and_output_key/solution.py --offline
uv run --directory workshops/google-adk-basics python m02_structured_contracts/l02_2_input_schema_validation/solution.py --offline
```

## Worked Contract Progression

The two lessons progress from outbound validation to full-duplex request-and-response enforcement:

1. **In `l02_1`**, `thelook_kpi_formatter` calls `get_thelook_category_snapshot("Outerwear & Coats")`, validates `{category, orders, revenue_usd, return_rate_pct, risk_flag}` against `TheLookCategoryKpiRow`, and commits the row into `session.state["thelook_kpi_row"]`. Out-of-range metrics (`orders=-5`, `return_rate_pct=145.0`) raise `ValidationError` before ingestion.
2. **In `l02_2`**, `thelook_contract_analyst` guards the front door with `input_schema=TheLookQueryRequest`, rejecting plain text or `lookback_days=999` inside `LlmAgent._validate_input_data()` (`0` LLM calls billed) while exposing `['category', 'include_returns', 'lookback_days']` when wrapped in `AgentTool(include_plugins=False)`.

## Companion Reference Hub Files

- **Textbook Lecture:** `lectures/02_structured_contracts_and_validation.md`
- **Architecture Blueprint:** `architectures/02_structured_contracts_and_schema_validation_topology.md`
- **Quick-Reference Cheatsheet:** `cheatsheets/01_llm_agent_and_generate_content_config.md`
- **Marp Slide Deck:** `slides/01_foundations_and_structured_contracts_deck.md`

## Official Documentation

- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)
- [ADK Session State](https://adk.dev/sessions/state/)
- [ADK Tools Limitations](https://adk.dev/tools/limitations/)
- [ADK Custom Function Tools](https://adk.dev/tools-custom/function-tools/)
- [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
