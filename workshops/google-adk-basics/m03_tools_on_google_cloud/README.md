# Module 03 — Tools on Google Cloud (BigQuery, AgentTool, Grounding & Code Execution)

> **Module Scope:** **5 Progressive Lessons (`l03_1`–`l03_5`)** · **Runtime:** Google ADK `2.15.x` + BigQuery + Dataplex Knowledge Catalog + Google Search + Vertex AI Search + `BuiltInCodeExecutor` · **Scenario:** TheLook E-Commerce Analyst (`bigquery-public-data.thelook_ecommerce` + `data/thelook_policies/`)

## Executive Overview

Tools transform a language model from a closed-book narrator into an actionable data engineering system. Module 03 equips the TheLook e-commerce analyst with five Google Cloud tool surfaces—eliminating every third-party weather call and deprecated import from earlier drafts while enforcing production cost, read-only, and isolation guardrails at every layer.

You start with parameterized custom Python function tools over `bigquery-public-data.thelook_ecommerce` (`l03_1`), upgrade to ADK 2.15's first-party `BigQueryToolset` with `WriteMode.BLOCKED`, `maximum_bytes_billed`, and Dataplex `search_catalog` (`l03_2`), compose a cost-tiered Flash-Lite SQL specialist behind `AgentTool(include_plugins=False)` (`l03_3`), combine public `google_search` with enterprise `VertexAiSearchTool` grounding over `data/thelook_policies/` (`l03_4`), and add exact unit-economics arithmetic using `BuiltInCodeExecutor` (`l03_5`).

## Module 03 Google Cloud Tooling Topology

```mermaid
flowchart TB
    Coord["TheLook Analyst Coordinator<br/>(gemini-3.8-flash)"] --> B1["l03_1: Python FunctionTool<br/>(Parameterized SQL + 50 MiB Cap)"]
    Coord --> B2["l03_2: BigQueryToolset<br/>(WriteMode.BLOCKED + search_catalog)"]
    Coord --> B3["l03_3: AgentTool (include_plugins=False)<br/>(Flash-Lite SQL Specialist)"]
    Coord --> B4["l03_4: Grounding Specialists<br/>(google_search + VertexAiSearchTool)"]
    Coord --> B5["l03_5: BuiltInCodeExecutor<br/>(Stateless Gemini Python Sandbox)"]

    B1 --> BQ["BigQuery: bigquery-public-data.thelook_ecommerce<br/>(location=US, >= 10 MiB Floor)"]
    B2 --> BQ
    B2 --> Cat["Dataplex Knowledge Catalog<br/>(Sensitivity & Metadata)"]
    B3 --> BQ
    B4 --> Web["Public Web Benchmarks"]
    B4 --> Policies["TheLook Policy Corpus<br/>(data/thelook_policies/*.md)"]
    B5 --> Math["Exact Unit Economics<br/>(AOV, Net Revenue, Net Gross Profit)"]
```

## Module 03 Lesson Map (`l03_1`–`l03_5`)

Each lesson folder contains a complete 7-file bundle (`__init__.py`, `agent.py`, `demo.py`, `exercise.py`, `solution.py`, `offline_script.json`, and a deep conceptual `README.md`).

| Lesson | Topic & Engineering Focus | Primary ADK `2.15` & Google Cloud APIs | Legacy Origin |
| :--- | :--- | :--- | :--- |
| **[`l03_1`](./l03_1_function_tools_over_bigquery/README.md)** | **Typed Function Tools over BigQuery** | Plain Python `FunctionTool`, `bigquery.QueryJobConfig(maximum_bytes_billed=...)`, `ScalarQueryParameter`, `ALLOWED_TABLES` | `tools_00_functiontool` |
| **[`l03_2`](./l03_2_bigquery_toolset/README.md)** | **First-Party `BigQueryToolset` and Knowledge Catalog** | `google.adk.integrations.bigquery.BigQueryToolset`, `BigQueryToolConfig`, `WriteMode.BLOCKED`, `tool_filter`, `search_catalog` | *(new)* |
| **[`l03_3`](./l03_3_agents_as_tools/README.md)** | **Agents as Tools (`AgentTool`)** | `AgentTool(agent=..., include_plugins=False)`, `input_schema`, `gemini-3.5-flash-lite` specialist routing | `tools_01_agenttool` |
| **[`l03_4`](./l03_4_google_search_and_vertex_ai_search/README.md)** | **Google Search and Vertex AI Search Grounding** | `google_search`, `VertexAiSearchTool`, isolated `AgentTool` specialists over `data/thelook_policies/` | `tools_02_builtin_search` |
| **[`l03_5`](./l03_5_code_execution/README.md)** | **Exact Quantitative Analysis with `BuiltInCodeExecutor`** | `google.adk.code_executors.BuiltInCodeExecutor`, deterministic unit-economics verification | `tools_03_code_execution` |

## Direct Artifact Index by Lesson

| Lesson ID | Guide (`README.md`) | Declarative Agent (`agent.py`) | 6-Stage CLI Demo (`demo.py`) | Starter Stub (`exercise.py`) | Reference Solution (`solution.py`) | Offline Script (`offline_script.json`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`l03_1`** | [`README.md`](./l03_1_function_tools_over_bigquery/README.md) | [`agent.py`](./l03_1_function_tools_over_bigquery/agent.py) | [`demo.py`](./l03_1_function_tools_over_bigquery/demo.py) | [`exercise.py`](./l03_1_function_tools_over_bigquery/exercise.py) | [`solution.py`](./l03_1_function_tools_over_bigquery/solution.py) | [`offline_script.json`](./l03_1_function_tools_over_bigquery/offline_script.json) |
| **`l03_2`** | [`README.md`](./l03_2_bigquery_toolset/README.md) | [`agent.py`](./l03_2_bigquery_toolset/agent.py) | [`demo.py`](./l03_2_bigquery_toolset/demo.py) | [`exercise.py`](./l03_2_bigquery_toolset/exercise.py) | [`solution.py`](./l03_2_bigquery_toolset/solution.py) | [`offline_script.json`](./l03_2_bigquery_toolset/offline_script.json) |
| **`l03_3`** | [`README.md`](./l03_3_agents_as_tools/README.md) | [`agent.py`](./l03_3_agents_as_tools/agent.py) | [`demo.py`](./l03_3_agents_as_tools/demo.py) | [`exercise.py`](./l03_3_agents_as_tools/exercise.py) | [`solution.py`](./l03_3_agents_as_tools/solution.py) | [`offline_script.json`](./l03_3_agents_as_tools/offline_script.json) |
| **`l03_4`** | [`README.md`](./l03_4_google_search_and_vertex_ai_search/README.md) | [`agent.py`](./l03_4_google_search_and_vertex_ai_search/agent.py) | [`demo.py`](./l03_4_google_search_and_vertex_ai_search/demo.py) | [`exercise.py`](./l03_4_google_search_and_vertex_ai_search/exercise.py) | [`solution.py`](./l03_4_google_search_and_vertex_ai_search/solution.py) | [`offline_script.json`](./l03_4_google_search_and_vertex_ai_search/offline_script.json) |
| **`l03_5`** | [`README.md`](./l03_5_code_execution/README.md) | [`agent.py`](./l03_5_code_execution/agent.py) | [`demo.py`](./l03_5_code_execution/demo.py) | [`exercise.py`](./l03_5_code_execution/exercise.py) | [`solution.py`](./l03_5_code_execution/solution.py) | [`offline_script.json`](./l03_5_code_execution/offline_script.json) |

## Key Intuitions and Systems Invariants

1. **Exact 10 MiB BigQuery Minimum Floor (`l03_1`, `l03_2`):** `BigQueryToolConfig` enforces `maximum_bytes_billed >= 10_485_760` (`10 * 1024 * 1024`, not decimal `10_000_000`). Use `50 * 1024 * 1024` (50 MiB) as the standard workshop ceiling and `WriteMode.BLOCKED` for all analyst agents.
2. **Non-Deprecated ADK 2.15 Imports (`l03_2`, `l03_3`, `l03_5`):** Import `BigQueryToolset` from `google.adk.integrations.bigquery` (never `google.adk.tools.bigquery`), pass `include_plugins=False` on `AgentTool` to avoid upstream nested-runner deprecation warnings, and use `BuiltInCodeExecutor` (never deprecated `VertexAiCodeExecutor`).
3. **Built-In Grounding Isolation (`l03_4`):** Keep `google_search` and `VertexAiSearchTool` on dedicated specialist agents composed via `AgentTool(..., include_plugins=False)` so Gemini's built-in grounding single-tool restriction never collides with custom tools.
4. **Stateless Sandbox vs. Agent Sandbox (`l03_5`):** Use `BuiltInCodeExecutor` for fast, zero-infra arithmetic and unit economics; graduate to `AgentEngineSandboxCodeExecutor` / `CloudRunSandboxCodeExecutor` in [`workshops/google-adk-advanced/README.md`](../../google-adk-advanced/README.md) when you need persistent filesystems, VPC connectivity, or custom wheels.

## Module 03 Production Guardrails Checklist

| Guardrail ID | Architectural Invariant | Anti-Pattern to Avoid | Verification Mechanism |
| :--- | :--- | :--- | :--- |
| **`G-03.1`** | Parameterized SQL (`@row_limit`), table allowlist, lazy `bigquery.Client()` | String-formatted SQL, import-time GCP clients, third-party weather endpoints | `l03_1/demo.py` Stage 5 + `NestedAgentLoader` offline load |
| **`G-03.2`** | `google.adk.integrations.bigquery`, `WriteMode.BLOCKED`, `>= 10 MiB` floor | Deprecated `google.adk.tools.bigquery` or sub-10 MiB byte caps | `l03_2/demo.py` Stage 5 + `-W error::DeprecationWarning` |
| **`G-03.3`** | `AgentTool(agent=..., include_plugins=False)` + cost-tiered Flash-Lite specialist | Passing unsupported `name=`/`description=` kwargs or omitting `include_plugins=False` | `l03_3/demo.py` Stage 5 + `solution.py` inner call counter |
| **`G-03.4`** | Isolated `google_search` & `VertexAiSearchTool` specialists, parameterized datastore path | Mixing built-in grounding with custom tools directly or hardcoding 12-digit project numbers | `l03_4/demo.py` Stage 5 + `solution.py` parallel specialist check |
| **`G-03.5`** | `BuiltInCodeExecutor()` for exact Python unit economics | Mental LLM arithmetic or importing deprecated `VertexAiCodeExecutor` | `l03_5/demo.py` Stage 5 + `solution.py` exact math assertions |

## Quickstart and Verification Commands

```bash
# Run live BigQuery lessons (requires ADC + aiplatform + bigquery APIs)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/demo.py
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_2_bigquery_toolset/demo.py

# Run all five Module 03 demos deterministically offline (zero cloud calls, zero warnings)
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_1_function_tools_over_bigquery/demo.py --offline
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_2_bigquery_toolset/demo.py --offline
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_3_agents_as_tools/demo.py --offline
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_4_google_search_and_vertex_ai_search/demo.py --offline
uv run --directory workshops/google-adk-basics python m03_tools_on_google_cloud/l03_5_code_execution/demo.py --offline
```

## Tool Selection Decision Matrix

| Analytical Need | Recommended Tool Surface | Key Cost or Security Guardrail | Lesson |
| :--- | :--- | :--- | :--- |
| Fixed, audited KPI SQL query | Plain Python `FunctionTool` | `ScalarQueryParameter` + `maximum_bytes_billed >= 10 MiB` + table allowlist | [`l03_1`](./l03_1_function_tools_over_bigquery/README.md) |
| Ad-hoc schema discovery, catalog search & read-only SQL | `BigQueryToolset` (`google.adk.integrations.bigquery`) | `WriteMode.BLOCKED`, `max_query_result_rows=20`, `tool_filter` | [`l03_2`](./l03_2_bigquery_toolset/README.md) |
| Cost-tiered specialist delegation with isolated context | `AgentTool(agent=..., include_plugins=False)` | `gemini-3.5-flash-lite` specialist + Pydantic `input_schema` | [`l03_3`](./l03_3_agents_as_tools/README.md) |
| Public web benchmarks vs. private enterprise policy docs | `google_search` + `VertexAiSearchTool` | Isolated `AgentTool` specialists over `data/thelook_policies/` | [`l03_4`](./l03_4_google_search_and_vertex_ai_search/README.md) |
| Exact multi-step arithmetic & unit-economics math | `BuiltInCodeExecutor()` | Stateless Gemini sandbox; zero deprecated `VertexAiCodeExecutor` | [`l03_5`](./l03_5_code_execution/README.md) |

## Companion Reference Hub Files

- **Textbook Lecture:** `lectures/03_tools_and_grounding_on_google_cloud.md`
- **Architecture Blueprint:** `architectures/03_bigquery_grounding_and_code_execution_topology.md`
- **Quick-Reference Cheatsheet:** `cheatsheets/03_tool_type_decision_matrix.md`
- **Marp Slide Deck:** `slides/02_tools_state_sessions_and_artifacts_deck.md`

## Official Documentation

- [ADK Custom Tools Overview](https://adk.dev/tools-custom/)
- [ADK BigQuery Integration (`BigQueryToolset`)](https://adk.dev/integrations/bigquery/)
- [ADK Grounding Overview](https://adk.dev/grounding/)
- [ADK Google Search Integration](https://adk.dev/integrations/google-search/)
- [ADK Vertex AI Search Integration](https://adk.dev/integrations/agent-search/)
- [ADK Code Execution Integration](https://adk.dev/integrations/code-execution/)
- [BigQuery Cost Optimization Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
