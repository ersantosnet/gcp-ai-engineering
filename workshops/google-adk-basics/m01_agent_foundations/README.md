# Module 01 — Agent Foundations on Vertex AI

> **Module Scope:** **4 Progressive Lessons (`l01_1`–`l01_4`)** · **Runtime:** Google ADK `2.15.x` on Vertex AI (`gemini-3.8-flash` via ADC, plus deterministic `--offline` CI mode) · **Scenario:** TheLook E-Commerce Analyst (`bigquery-public-data.thelook_ecommerce`)

## Executive Overview

Module 01 establishes the core runtime architecture and software-engineering habits for building production Google ADK `2.15.x` agents on Vertex AI. Rather than mixing prompt templates, network clients, credentials, and ad-hoc retry loops into throwaway scripts, every lesson separates a clean, declarative `agent.py` (`<= 60` logical lines, zero `try`/`except`, zero offline branching) from the standardized 6-stage `demo.py` lifecycle (`adk_lab.demo`).

Across four focused lessons, you progress from a minimal declarative `LlmAgent` (`l01_1`), through explicit multi-turn `Runner` / `InMemorySessionService` event-stream handling (`l01_2`), into deterministic `GenerateContentConfig` + `ThinkingConfig` + `SafetySetting` + Vertex AI billing `labels` (`l01_3`), and finally into the ADK `App` container and loopback-safe `adk` CLI developer workflow (`l01_4`).

## Module 01 Runtime Architecture

```mermaid
flowchart TB
    subgraph DevPlane["Local Developer & CI Plane (Loopback 127.0.0.1 / --offline)"]
        CLI["adk run / adk web / adk api_server<br/>(or 6-Stage adk_lab.demo Runner)"]
        Loader["NestedAgentLoader<br/>(m01_agent_foundations.l01_*)"]
    end

    subgraph AppPlane["ADK 2.15 Application & Event Loop"]
        AppBox["App Container (l01_4)<br/>(root_agent + future plugins)"]
        Runner["Runner + RunConfig(max_llm_calls=12)<br/>(Event Stream + is_final_response())"]
        Session["InMemorySessionService<br/>(create_session / append_event / get_session)"]
        Agent["LlmAgent: thelook_analyst<br/>(GenerateContentConfig + ThinkingConfig + Labels)"]
    end

    subgraph CloudPlane["Google Cloud Vertex AI Control Plane (Keyless ADC)"]
        Gemini["Vertex AI Gemini<br/>(gemini-3.8-flash / gemini-3.5-flash-lite)"]
        Billing["Cloud Billing Export<br/>(Chargeback via lowercase labels)"]
    end

    CLI --> Loader --> AppBox --> Runner
    Runner <--> Session
    Runner --> Agent --> Gemini
    Gemini --> Billing
```

## Module 01 Lesson Map (`l01_1`–`l01_4`)

Each lesson folder contains a 7-file bundle (`__init__.py`, `agent.py`, `demo.py`, `exercise.py`, `solution.py`, `offline_script.json`, and a deep conceptual `README.md`).

| Lesson | Topic & Engineering Focus | Primary ADK `2.15` & Google Cloud APIs | Legacy Origin |
| :--- | :--- | :--- | :--- |
| **[`l01_1`](./l01_1_hello_agent_on_vertex_ai/README.md)** | **Hello Agent on Vertex AI** | `LlmAgent`, `GEMINI_MODEL`, ADC, `LlmAgent.mode` (`chat`/`task`/`single_turn`) | `simple_agent_00` |
| **[`l01_2`](./l01_2_runner_sessions_and_events/README.md)** | **Runner, Sessions, and Event Streams** | `Runner`, `InMemorySessionService`, `RunConfig`, `event.is_final_response()`, `get_session()` | `simple_agent_01_noweb` |
| **[`l01_3`](./l01_3_generation_config_and_labels/README.md)** | **Generation Config, Thinking, Safety & Labels** | `types.GenerateContentConfig`, `ThinkingConfig`, `SafetySetting`, Vertex AI billing `labels` | `config_00_generation_params` |
| **[`l01_4`](./l01_4_app_and_adk_cli/README.md)** | **Packaging with `App` and the ADK CLI** | `google.adk.apps.App`, `InMemoryRunner(app=app)`, `adk run`/`web`/`api_server`/`telemetry`, `.adk/` | *(new)* |

## Direct Artifact Index by Lesson

| Lesson ID | Guide (`README.md`) | Declarative Agent (`agent.py`) | 6-Stage CLI Demo (`demo.py`) | Starter Stub (`exercise.py`) | Reference Solution (`solution.py`) | Offline Script (`offline_script.json`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`l01_1`** | [`README.md`](./l01_1_hello_agent_on_vertex_ai/README.md) | [`agent.py`](./l01_1_hello_agent_on_vertex_ai/agent.py) | [`demo.py`](./l01_1_hello_agent_on_vertex_ai/demo.py) | [`exercise.py`](./l01_1_hello_agent_on_vertex_ai/exercise.py) | [`solution.py`](./l01_1_hello_agent_on_vertex_ai/solution.py) | [`offline_script.json`](./l01_1_hello_agent_on_vertex_ai/offline_script.json) |
| **`l01_2`** | [`README.md`](./l01_2_runner_sessions_and_events/README.md) | [`agent.py`](./l01_2_runner_sessions_and_events/agent.py) | [`demo.py`](./l01_2_runner_sessions_and_events/demo.py) | [`exercise.py`](./l01_2_runner_sessions_and_events/exercise.py) | [`solution.py`](./l01_2_runner_sessions_and_events/solution.py) | [`offline_script.json`](./l01_2_runner_sessions_and_events/offline_script.json) |
| **`l01_3`** | [`README.md`](./l01_3_generation_config_and_labels/README.md) | [`agent.py`](./l01_3_generation_config_and_labels/agent.py) | [`demo.py`](./l01_3_generation_config_and_labels/demo.py) | [`exercise.py`](./l01_3_generation_config_and_labels/exercise.py) | [`solution.py`](./l01_3_generation_config_and_labels/solution.py) | [`offline_script.json`](./l01_3_generation_config_and_labels/offline_script.json) |
| **`l01_4`** | [`README.md`](./l01_4_app_and_adk_cli/README.md) | [`agent.py`](./l01_4_app_and_adk_cli/agent.py) | [`demo.py`](./l01_4_app_and_adk_cli/demo.py) | [`exercise.py`](./l01_4_app_and_adk_cli/exercise.py) | [`solution.py`](./l01_4_app_and_adk_cli/solution.py) | [`offline_script.json`](./l01_4_app_and_adk_cli/offline_script.json) |

## Key Intuitions and Systems Invariants

1. **Accurate `LlmAgent.mode` Semantics (`l01_1`):** `mode` selects sub-agent delegation behavior (`'chat'`, `'task'`, `'single_turn'`), never JSON schema enforcement. Structured contracts belong to `input_schema` and `output_schema` in Module 02.
2. **Invoke `event.is_final_response()` as a Method (`l01_2`):** Checking the bound method without parentheses always evaluates truthy. Always call `if event.is_final_response():` and re-fetch mutated sessions via `await session_service.get_session(...)`.
3. **Warning-Free Dual Enterprise Environment (`l01_1`–`l01_4`):** Set both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` so Vertex AI routing runs with zero SDK deprecation warnings.
4. **CLI Analytics vs. OpenTelemetry Trace Privacy (`l01_4`):** `adk telemetry status` / `adk telemetry disable` controls anonymous CLI usage reporting only; `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` governs whether prompts and responses enter OpenTelemetry trace spans.

## Module 01 Production Guardrails Checklist

| Guardrail ID | Architectural Invariant | Anti-Pattern to Avoid | Verification Mechanism |
| :--- | :--- | :--- | :--- |
| **`G-01.1`** | Declarative `agent.py` (`<= 60` logical lines, valid identifier name) | Digit-leading names, `try`/`except`, or offline imports inside `agent.py` | `l01_1/demo.py` Stage 5 + `verify_workshop.py` simplicity gate |
| **`G-01.2`** | Explicit `create_session()`, `event.is_final_response()`, `get_session()` | Uncalled `event.is_final_response` or reading stale `create_session()` object | `l01_2/demo.py` & `solution.py` multi-turn event assertions |
| **`G-01.3`** | Bounded `max_output_tokens`, `thinking_budget`, lowercase GCP `labels` | Putting `system_instruction`/`tools` inside `GenerateContentConfig` or uppercase label keys | `l01_3/demo.py` Stage 5 + `solution.py` label validator |
| **`G-01.4`** | `App` container, `mNN_slug/lNN_M_slug` identifiers, loopback `127.0.0.1` | Deprecated `Runner(plugins=...)`, committing `.adk/`, non-loopback local bind | `l01_4/demo.py` Stage 5 + `NestedAgentLoader` check |

## Quickstart and Verification Commands

Complete [`m00_setup/README.md`](../m00_setup/README.md) first, then run any Module 01 lesson live (default) or offline:

```bash
# Run Lesson l01_1 live on Vertex AI (exits code 2 if ADC/project are not configured)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py

# Run all four Module 01 demos deterministically offline (zero cloud calls)
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_1_hello_agent_on_vertex_ai/demo.py --offline
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_2_runner_sessions_and_events/demo.py --offline
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_3_generation_config_and_labels/demo.py --offline
uv run --directory workshops/google-adk-basics python m01_agent_foundations/l01_4_app_and_adk_cli/demo.py --offline

# Launch interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Companion Reference Hub Files

- **Textbook Lecture:** `lectures/01_agent_foundations_on_vertex_ai.md`
- **Workshop & Module Architectures:** `architectures/00_adk_basics_workshop_blueprint.md` and `architectures/01_agent_foundations_and_event_loop_topology.md`
- **Quick-Reference Cheatsheets:** `cheatsheets/01_llm_agent_and_generate_content_config.md` and `cheatsheets/02_runner_session_and_event_api.md`
- **Marp Slide Deck:** `slides/01_foundations_and_structured_contracts_deck.md`

## Official Documentation

- [Google ADK Documentation](https://adk.dev/)
- [ADK 2.0 Overview](https://adk.dev/2.0/)
- [ADK LLM Agents](https://adk.dev/agents/llm-agents/)
- [ADK Apps](https://adk.dev/apps/)
- [ADK Runtime Overview](https://adk.dev/runtime/)
- [ADK Events](https://adk.dev/events/)
- [ADK RunConfig](https://adk.dev/runtime/runconfig/)
- [ADK CLI Reference](https://adk.dev/api-reference/cli/)
- [Gemini 3.8 Flash on Vertex AI](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/3-8-flash)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
