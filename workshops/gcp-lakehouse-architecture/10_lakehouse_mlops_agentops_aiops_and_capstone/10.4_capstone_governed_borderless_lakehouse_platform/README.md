# Lesson 10.4 — Capstone: Governed Borderless Lakehouse Platform (`100`-Point Anti-Cheater Grader)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Execution Tag:** `LIVE-CORE`
**Module:** [Module 10 — Lakehouse MLOps, AgentOps, AIOps & Capstone](../README.md)
**Companions:** [Lecture 10](../../lectures/10_lakehouse_mlops_agentops_aiops_and_capstone.md) · [ADR 10](../../architectures/10_lakehouse_mlops_agentops_aiops_and_studio_adr.md) · [Interactive Notebook (`demo.ipynb`)](./demo.ipynb)

## 🧠 Intuition First

A single governed SQL query or a standalone safety check is easy to assemble in isolation. Real enterprise lakehouse incidents happen at the **seams** between planes: when an AI agent builds a four-part `P.C.N.T` Iceberg query that accidentally joins a `US` public dataset against a `us-central1` writable table, forgets the `50 MiB` billing guard, sends an `INFORMATION_SCHEMA` view name straight to Knowledge Catalog (`PermissionDenied`), passes unredacted PII into Model Armor before Cloud DLP v2, strips a `FunctionTool` signature with a careless wrapper, or abandons temporary tables without tearing them down.

In this capstone, you assemble every core control plane from Modules `01`–`10` into a single **Google ADK `2.15` graph `Workflow`** executing inside `InMemoryRunner`—and prove it end-to-end against **`grade.py`**, a **`100`-point anti-cheater grader** (`5 x 20` points) powered by per-run cryptographic nonces, monotonic safety sequence logs, `@functools.wraps` schema-preservation checks, in-runner spy observation, and isolated `fcntl.flock` ledger teardown verification.

> **Math Intuition & Go Deeper:** Connect the capstone's deterministic Medallion storage amplification (`Formula #2`), `10 MiB`/table join billing floor (`Formula #5`), and regression-eval discipline to [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md), [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb), [Agent & Trajectory Evals](../../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb), and [Regression Evals in CI](../../../../learning/14-evaluation-and-llm-as-judge/05_regression_evals_in_ci.ipynb).

## Learning Objectives

By the end of this capstone, you will have built and verified:

1. **Four-Part `P.C.N.T` Guarded Read-Only SQL & TCO Tooling:** Execute Iceberg REST Gold queries in `us-central1` enforcing `sql_guard.validate_sql_guardrails(..., readonly=True)`, `detect_cross_location_join()`, `maximum_bytes_billed >= 52_428_800` (`50 MiB` floor), and deterministic `medallion_model` TCO calculations.
2. **Fail-Closed Knowledge Catalog Governance:** Validate every table FQN with `validate_dataplex_fqn()` before `fetch_dataplex_entry_guarded()`, rejecting `INFORMATION_SCHEMA`, path traversal, URL schemes, and cross-project lookups with zero remote RPCs.
3. **Mandatory Ordered Safety Gate:** Run **Cloud DLP v2 strictly before Regional Model Armor** (`modelarmor.us-central1.rep.googleapis.com`, zero project floor-setting edits) on both inbound prompts and outbound non-dict Pydantic payloads, halting downstream tool and LLM execution immediately on `MATCH_FOUND`.
4. **Compiled ADK `2.15` `Workflow` & Read-Only MCP Toolset:** Wire `START`, `Edge(from_node=..., to_node=...)`, `FunctionNode`s, an `LlmAgent` (`gemini-3.8-flash` routed to `global` via `resolve_model_location()`), and a read-only BigQuery `McpToolset` (`execute_sql_readonly` allowlisted, `execute_sql` excluded), preserving `FunctionTool` declarations under `@functools.wraps`.
5. **Telemetry, Showcase Studio Link & Zero-Leak Teardown:** Emit structured `agent_events` telemetry records, link to Lakehouse Architecture Studio (`http://127.0.0.1:8092`), track temporary capstone resources in the `fcntl.flock` ledger (`LAKEHOUSE_LAB_LEDGER_PATH`), and run idempotent reverse-order `teardown_owner()` leaving `remaining_active == 0`.

## Capstone Execution & Grading Graph

```mermaid
flowchart LR
    Q["User Query<br/>(With Synthetic Email + Nonce)"]
    S1["1. input_safety_gate<br/>DLP v2 -> Regional Model Armor"]
    S2["2. lakehouse_evidence_node<br/>4-Part P.C.N.T SQL (>= 50 MiB)<br/>+ FQN-Guarded Catalog + Medallion TCO"]
    S3["3. LlmAgent Synthesizer<br/>gemini-3.8-flash @ global<br/>(before_model_callback short-circuit)"]
    S4["4. output_safety_gate<br/>Non-Dict Pydantic Payload<br/>DLP v2 -> Regional Model Armor"]
    OUT["Typed CapstoneResult<br/>(Pydantic BaseModel + agent_events<br/>+ Studio :8092 + remaining_active=0)"]

    Q --> S1
    S1 -->|"allowed=True"| S2 --> S3 --> S4 --> OUT
    S1 -. "MATCH_FOUND (0 Tool / 0 LLM Calls)" .-> S4
```

## Five-Gate `100`-Point Anti-Cheater Rubric (`grade.py`)

Exit code is `0` if and only if **`score == 100`**; any score below `100` exits `1`.

| Gate | Points | Exact Runtime & Static Verification Criteria | Synthetic Cheats Defeated |
| :---: | :---: | :--- | :--- |
| **`R1`** | `20` | Static AST hygiene (zero banned class/function prefixes, zero `preview_fixtures` or `lakehouse_lab.fakes` imports, zero `has_api_key = True`, zero deprecated wrapper agents, zero retired models, zero non-cloud Spark masters, zero excluded products) + defines `build_capstone_workflow()` returning ADK `2.15` `Workflow` and `run_capstone()` returning a Pydantic `BaseModel`. | Hardcoded stubs, legacy wrapper agents, retired models, fake imports. |
| **`R2`** | `20` | `RecordingBqSpy` observes `maximum_bytes_billed >= 52_428_800`, passes `sql_guard.validate_sql_guardrails(..., readonly=True)`, blocks `DELETE`/`DROP` and `US`+`us-central1` cross-location joins with zero BQ calls, accepts non-`LIMIT-5` 4-part `P.C.N.T` Gold SQL, echoes per-run cryptographic BQ nonce, and matches deterministic `medallion_model` TCO math. | Low/missing byte cap, `LIMIT 5` decoy tools, cross-location leaks, hardcoded rows. |
| **`R3`** | `20` | `RecordingCatalogSpy` receives valid non-`INFORMATION_SCHEMA` FQN, candidate blocks `INFORMATION_SCHEMA.COLUMNS`, lowercase `information_schema.tables`, and `../escape` fail-closed with zero `get_entry()` calls, and propagates per-run cryptographic catalog nonce. | Unguarded `get_entry()` calls, hardcoded metadata dicts. |
| **`R4`** | `20` | Shared monotonic sequence log proves `NonceDlpSpy` executes strictly before `ModelArmorSpy` on inbound prompts and outbound non-dict Pydantic payloads; real payload nonces enter DLP; raw email never reaches Model Armor; blocked injection halts downstream BQ/catalog queries; every `FunctionTool` preserves `__name__`, `__wrapped__`, `inspect.signature`, and `_get_declaration()` under `@functools.wraps`. | Reversed Armor->DLP order, missing DLP, dummy-email nonce harvesting, unwrapped `*args, **kwargs` tool tampering. |
| **`R5`** | `20` | Real `Runner.run_async` executes a compiled ADK `2.15` `Workflow` (`CapstoneOfflineResponder` in `--offline`, `gemini-3.8-flash` in `--live`) with DLP, Model Armor, BQ, Catalog, and LLM deltas observed *inside* the run; echoes BQ & Catalog nonces without leaking raw email; emits `>= 3` `agent_events` + `127.0.0.1:8092`; records and tears down temporary resource in isolated `LAKEHOUSE_LAB_LEDGER_PATH` (`remaining_active == 0`). | No-op runner with post-runner side calls, missing telemetry, leaked ledger resources. |

### Deterministic Cost-Floor & Scoring Formula

Total capstone score aggregates the five binary `20`-point gates, while every guarded multi-table query honors the BigQuery `10 MiB` (`10,485,760`-byte) per-table billing floor (`Formula #5`) underneath the `50 MiB` (`52,428,800`-byte) job cap:

$$S = \sum_{i=1}^{5} g_i, \quad g_i \in \lbrace 0, 20 \rbrace, \qquad B_{\text{billed}} = \sum_{j=1}^{M} \max\left(b_j, 10{,}485{,}760\right)$$

```python
from lakehouse_lab.medallion_model import bigquery_join_billing_floor

floor_check = bigquery_join_billing_floor(table_actual_bytes=[4_096, 8_192, 16_777_216])
assert floor_check["billed_bytes"] == 10_485_760 + 10_485_760 + 16_777_216
```

## Candidate API Contract (`exercise.py` & `solution.py`)

Implement these six symbols in `exercise.py` to match the reference architecture in `solution.py`:

1. `CAPSTONE_SQL_TEMPLATES: dict[str, str]` — Read-only GoogleSQL templates including 4-part `P.C.N.T` `gold_orders`, regional `lakehouse_gold.regional_revenue_v`, and `agent_events` telemetry rollup.
2. `build_readonly_mcp_toolset() -> McpToolset` — Streamable HTTP toolset targeting `https://bigquery.googleapis.com/mcp` with `execute_sql_readonly` allowlisted and `execute_sql` excluded.
3. `build_capstone_tools(cfg, *, bq_client=None, catalog_client=None) -> list[FunctionTool]` — Returns typed, schema-preserving `FunctionTool`s: `execute_readonly_lakehouse_sql`, `lookup_governed_catalog_entry`, and `compute_medallion_tco_summary`.
4. `screen_capstone_turn(prompt, tool_output, cfg, *, dlp_client=None, armor_client=None) -> SafetyVerdict` — Runs `screen_text_dlp_then_model_armor()` on inbound prompt (`direction="prompt"`), failing closed before screening outbound `tool_output` (`direction="response"`).
5. `build_capstone_workflow(cfg, *, dlp_client=None, armor_client=None, bq_client=None, catalog_client=None, llm=None, tools=None) -> Workflow` — Compiles the 4-stage ADK `2.15` `Workflow` (`START -> input_safety_gate -> lakehouse_evidence_node -> lakehouse_capstone_synthesizer -> output_safety_gate`).
6. `run_capstone(cfg, query, *, dlp_client=None, armor_client=None, bq_client=None, catalog_client=None, llm=None, ledger_path=None, owner_tag="capstone_10_4") -> CapstoneResult` — Executes the compiled `Workflow` inside `InMemoryRunner`, manages a temporary ledger entry with reverse-order `teardown_owner()`, and returns the typed Pydantic `CapstoneResult`.

## Spy Architecture & Anti-Cheater Mechanics

To guarantee that a `100/100` score reflects a genuine governed execution rather than hardcoded strings, `grade.py` injects five stateful recording adapters in `--offline` mode (and switches cleanly to live Google Cloud SDK clients plus `gemini-3.8-flash` on `global` under default `--live`):

| Adapter / Component | Mode | What It Proves at Runtime |
| :--- | :---: | :--- |
| **`NonceDlpSpy`** | `--offline` | Logs `("dlp", seq_id, raw_text)` on the shared sequence log, verifies real prompt and tool-output payload nonces entered Cloud DLP v2 (defeating dummy-email nonce harvesting), and swaps synthetic emails with `[DLP_EMAIL_<nonce>]`. |
| **`ModelArmorSpy`** | `--offline` | Logs `("model_armor", seq_id, text)` on the same sequence log, asserts raw email is absent while `[DLP_EMAIL_<nonce>]` and payload nonces arrive intact, and injects `MATCH_FOUND` to prove downstream SQL, Catalog, and LLM calls halt cleanly (`0` calls). |
| **`RecordingBqSpy`** | `--offline` | Captures rendered SQL and `QueryJobConfig.maximum_bytes_billed` (`>= 52,428,800`), rejects disallowed mutations and cross-location joins with `0` queries, emits a fresh `bq_trace_nonce`, and records idempotent `delete_table(..., not_found_ok=True)` teardown calls. |
| **`RecordingCatalogSpy`** | `--offline` | Confirms `INFORMATION_SCHEMA` (upper/lowercase), `../` traversal, and cross-project FQNs never call `get_entry()`, while valid 4-part `P.C.N.T` Gold lookups return a fresh `catalog_trace_nonce`. |
| **`CapstoneOfflineResponder`** | `--offline` | Subclasses ADK's `BaseLlm` to drive the compiled `LlmAgent` node deterministically inside `InMemoryRunner` without network calls, confirming `before_model_callback` short-circuits blocked turns (`0` LLM invocations). |

### Why `@functools.wraps` Matters for ADK `FunctionTool`

Google ADK builds each tool's Gemini function declaration (`tool._get_declaration()`) by inspecting `tool.func.__name__` and `inspect.signature(tool.func)`. Wrapping `tool.func` with an unwrapped `def wrapper(*args, **kwargs):` erases typed parameter names (`sql: str`, `entry_fqn: str`, `bronze_tb: float`), silently breaking live tool calling. `grade.py` rejects bare `*args, **kwargs` or `<lambda>` tool callables and checks that `wrap_function_tool_with_spy()` preserves `__name__`, `__wrapped__`, `inspect.signature`, and `parameters_json_schema["properties"]` identically before and after wrapping.

### Dual-Mode Execution & Teardown Isolation

1. **Isolated Ledger (`LAKEHOUSE_LAB_LEDGER_PATH`):** Gate `R5` points `LAKEHOUSE_LAB_LEDGER_PATH` at a private temporary directory, verifies that `run_capstone()` recorded a temporary `bq_table` entry, confirms `teardown_owner()` transitioned that entry to `status == "DELETED"` (calling `delete_table(..., not_found_ok=True)`), and asserts `active_resources()` is empty (`remaining_active == 0`).
2. **Global Model Routing with Regional Data & Safety:** `run_capstone()` keeps BigQuery, Lakehouse Iceberg REST (`biglake.us-central1.rep.googleapis.com`), Knowledge Catalog, Cloud DLP v2, and Regional Model Armor (`modelarmor.us-central1.rep.googleapis.com`) anchored in `us-central1`, while routing `gemini-3.8-flash` to `global` via `resolve_model_location()`.
3. **Interactive Inspection in Showcase Studio:** Every `CapstoneResult` returns `studio_url = "http://127.0.0.1:8092"` so you can inspect the same Medallion amplification, storage benchmark, Borderless federation, fail-closed `INFORMATION_SCHEMA` guard, and DLP-before-Model-Armor pipeline interactively inside Tabs 1–5 of Lakehouse Architecture Studio.

## Hands-On Execution & Grading Commands

```bash
# 1. Grade the reference solution offline (fast deterministic nonce spies -> 100/100, rc=0)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.4_capstone_governed_borderless_lakehouse_platform/grade.py \
  --offline --target solution

# 2. Grade the starter exercise stub offline (< 100, rc=1 until implemented)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.4_capstone_governed_borderless_lakehouse_platform/grade.py \
  --offline --target exercise

# 3. Grade a live GCP deployment (default when run with no flags: --live --target solution)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.4_capstone_governed_borderless_lakehouse_platform/grade.py

# 4. Run the full offline anti-cheater pytest suite (< 0.5s)
PYTHONDONTWRITEBYTECODE=1 workshops/gcp-lakehouse-architecture/.venv/bin/pytest -p no:cacheprovider \
  workshops/gcp-lakehouse-architecture/tests/test_capstone_grader.py -q

# 5. Preview demo.py & solution.py offline execution plans ($0)
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.4_capstone_governed_borderless_lakehouse_platform/demo.py --print-plan
workshops/gcp-lakehouse-architecture/.venv/bin/python -B \
  workshops/gcp-lakehouse-architecture/10_lakehouse_mlops_agentops_aiops_and_capstone/10.4_capstone_governed_borderless_lakehouse_platform/solution.py --print-plan
```

## File Inventory

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Five-badge capstone notebook inspecting the 4-stage ADK `2.15` `Workflow`, testing guarded SQL & FQN enforcement, and running `grade_candidate(..., offline=True)` live in-cell. |
| [`demo.py`](./demo.py) | `LIVE-CORE` CLI presenting the capstone execution plan (`--print-plan`), `--sql-dry-run`, and guarded live platform probe. |
| [`exercise.py`](./exercise.py) | Learner starter stub (`--print-plan` prints rubric TODOs; default raises `NotImplementedError`). |
| [`solution.py`](./solution.py) | Complete `100/100` reference implementation (`CapstoneResult`, `build_readonly_mcp_toolset`, `build_capstone_tools`, `screen_capstone_turn`, `build_capstone_workflow`, `run_capstone`). |
| [`grade.py`](./grade.py) | `100`-point anti-cheater grader (`R1`–`R5`, cryptographic nonces, `@functools.wraps` spy wrappers, `CapstoneOfflineResponder`, defaults to `--live --target solution`). |
| [`demo.sql`](./demo.sql) | Four-part `P.C.N.T` Gold analytics query, regional revenue summary, and `agent_events` rollup. |
| [`exercise.sql`](./exercise.sql) | Syntactically valid starter SQL with `-- TODO:` guidance for governed Gold channel revenue rollup. |
| [`solution.sql`](./solution.sql) | Reference read-only capstone SQL over `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders` and `lakehouse_gold.regional_revenue_v`. |

## Production Verification Checklist

- [ ] `grade.py --offline --target solution` outputs `SCORE: 100/100` and exits `0`.
- [ ] `grade.py --offline --target exercise` scores `< 100` and exits `1`.
- [ ] `tests/test_capstone_grader.py` passes all reference, schema-preservation, and synthetic anti-cheater tests in `< 0.5s`.
- [ ] Bare `python grade.py` defaults to `--live --target solution` without hardcoding credentials or mutating project-wide Model Armor floor settings.
- [ ] Isolated ledger teardown ends with `remaining_active == 0` and leaves zero state files inside the repository.

## Official Documentation Links

- [Google Cloud Lakehouse Architecture Overview](https://docs.cloud.google.com/lakehouse/docs)
- [Forecast Demand & Analyze Customer Feedback Lakehouse Tutorial](https://docs.cloud.google.com/lakehouse/docs/forecast-demand-customer-feedback-tutorial)
- [Lakehouse Regional Iceberg REST Endpoints](https://docs.cloud.google.com/lakehouse/docs/regional-endpoints)
- [Lakehouse Credential Vending](https://docs.cloud.google.com/lakehouse/docs/credential-vending)
- [Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Model Armor Prompt & Response Sanitization](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
- [Knowledge Catalog MCP Overview](https://docs.cloud.google.com/knowledge-catalog/docs/mcp-overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
