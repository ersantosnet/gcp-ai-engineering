# Architecture 06: Stage 2 Daily KPI Capstone and Legacy Migration (`m06_capstone` + `m90_`)

Architecture Decision Record (ADR) for the Stage 2 capstone (`m06_capstone/l06_1_daily_kpi_workflow` + `grade.py`) and the isolated legacy workflow-agent migration appendix (`m90_appendix_legacy_agent_migration/l90_1`–`l90_3`).

- **Modules covered:** `m06_capstone/` (`l06_1`) and `m90_appendix_legacy_agent_migration/` (`l90_1`–`l90_3`)
- **Companion material:** [Lecture 06](../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md) | [Cheatsheet 06](../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) | [Architectures Index](./README.md)

## 1. Context and Scope

Stage 2 culminates in a single production-grade **TheLook Daily KPI Workflow** (`l06_1_daily_kpi_workflow`) that composes every architectural layer introduced in Modules 01–05 into one resumable, automatically graded (`grade.py`, 100-point rubric) ADK `2.15.0` application—while Appendix `m90_` preserves the three deprecated ADK 1.x workflow agents (`SequentialAgent`, `ParallelAgent`, `LoopAgent` with `exit_loop`) inside a controlled deprecation boundary so engineers migrating existing codebases can verify exact behavioral deltas.

The Stage 2 capstone enforces five mandatory architectural pillars (`R1`–`R5`):

1. **R1 — ADK `2.15.0` Resumable `Workflow` Graph:** `prepare_kpi_scope` -> `kpi_analyst_node` -> `compile_executive_brief` wrapped in `App(resumability_config=ResumabilityConfig(is_resumable=True))` within the `<= 150` logical-line capstone budget (`0` `try/except`, `0` deprecated workflow classes).
2. **R2 — Metadata-First Knowledge Catalog Guardrail:** Blocks `adk_workshop.thelook_users_copy` (`RESTRICTED_PII`) and permits `adk_workshop.thelook_orders_copy` (`INTERNAL`) in `before_tool_callback`.
3. **R3 — Read-Only SQL & Cloud DLP De-Identification:** Rejects mutating SQL verbs in `before_tool_callback` and redacts PII infoTypes in `after_tool_callback` before synthesis (**repository DLP-before-Model-Armor architecture rule**).
4. **R4 — Human-in-the-Loop Publish Gate:** `FunctionTool(publish_daily_kpi_brief, require_confirmation=True)` pauses on Turn 1 and publishes only after Turn 2 `FunctionResponse(name="adk_request_confirmation", response={"confirmed": True})`.
5. **R5 — Structured Cloud Logging & Zero-Orphan Cleanup:** Emits masked `agent_start` / `agent_end` JSON logs with duration telemetry and leaves zero active entries in `adk_lab.ledger`.

## 2. System Topology (Stage 2 Capstone & Side-by-Side 1.x Migration)

```mermaid
flowchart TB
    subgraph CAPSTONE["Stage 2 Capstone: l06_1_daily_kpi_workflow (ADK 2.15.0)"]
        START_C["START"] --> PREP["prepare_kpi_scope<br/>@node sets kpi_window='last_7_days'"]
        PREP --> ANALYST["kpi_analyst_node (LlmAgent)<br/>before/after_agent -> Cloud Logging"]
        ANALYST -->|"before_tool"| GATE["Knowledge Catalog + Read-Only SQL<br/>Blocks thelook_users_copy & DDL/DML"]
        GATE -->|"Allowed: thelook_orders_copy"| BQ_C["BigQuery Query"]
        BQ_C -->|"after_tool (Repo DLP-First Rule)"| DLP_C["Cloud DLP Masking<br/>[EMAIL_ADDRESS]"]
        DLP_C --> ANALYST
        ANALYST -->|"publish_daily_kpi_brief<br/>require_confirmation=True"| HITL_C["Resumable Pause<br/>adk_request_confirmation"]
        HITL_C -->|"Turn 2 confirmed=True"| COMP["compile_executive_brief<br/>workflow_stage='completed'"]
    end

    subgraph MIGRATION["Appendix m90_ -> Modern M01 Graph Replacement"]
        L1["l90_1 SequentialAgent<br/>(Deprecated)"] -.->|"Replace with"| M1["l01_1 Workflow<br/>(START, a, b)"]
        L2["l90_2 ParallelAgent<br/>(Deprecated; no run_live)"] -.->|"Replace with"| M2["l01_3 Workflow<br/>(START, (a, b), JoinNode)"]
        L3["l90_3 LoopAgent + exit_loop<br/>(Deprecated)"] -.->|"Replace with"| M3["l01_5 Cyclic Workflow<br/>Event(route='revise'/'approved')"]
    end
```

## 3. Runtime Sequence (Capstone Turn 1 Guardrails -> Turn 2 HITL Publish)

```mermaid
sequenceDiagram
    participant Op as Operator / grade.py
    participant App as Resumable Capstone App
    participant KC as Knowledge Catalog
    participant BQ as BigQuery
    participant DLP as Cloud DLP
    participant Log as Cloud Logging

    Op->>App: Turn 1: Produce and publish daily TheLook KPI brief
    App->>Log: before_agent: log_struct(event='agent_start')
    App->>KC: before_tool: check adk_workshop.thelook_users_copy
    KC-->>App: RESTRICTED_PII -> blocked (catalog_blocked=True)
    App->>KC: before_tool: check adk_workshop.thelook_orders_copy
    KC-->>App: INTERNAL -> allowed
    App->>BQ: run_governed_kpi_query(thelook_orders_copy)
    BQ-->>App: revenue rows + synthetic contact email
    App->>DLP: after_tool: deidentify_content (Repo DLP-First Rule)
    DLP-->>App: rows with [EMAIL_ADDRESS] (dlp_masked=True)
    App-->>Op: PAUSE FunctionCall(name='adk_request_confirmation', id=confirm_id)
    Note over Op: publish_daily_kpi_brief has NOT executed yet
    Op->>App: Turn 2: FunctionResponse(id=confirm_id, response={'confirmed': True})
    App->>App: publish_daily_kpi_brief() -> compile_executive_brief()
    App->>Log: after_agent: log_struct(event='agent_end', duration_sec=...)
    App-->>Op: Final KPI brief (workflow_stage='completed', zero raw PII)
```

## 4. Automated Grading (`grade.py`) and Deprecation Isolation Matrix

| Rubric / Gate | Target | Pass Threshold | Automated Verification Mechanism |
| :--- | :--- | :---: | :--- |
| **R1: Graph & Budget** | `l06_1/agent.py` | `20 / 20` pts | `isinstance(root_agent, Workflow)`, `ResumabilityConfig(is_resumable=True)`, `<= 150` logical lines, `0` deprecated workflow agents |
| **R2: Knowledge Catalog** | `l06_1` `before_tool_callback` | `20 / 20` pts | Blocks `thelook_users_copy` (`RESTRICTED_PII`); permits `thelook_orders_copy` (`INTERNAL`) |
| **R3: SQL + Cloud DLP** | `l06_1` tool callbacks | `20 / 20` pts | Blocks `DELETE FROM adk_workshop.thelook_orders_copy`; masks email to `[EMAIL_ADDRESS]` |
| **R4: HITL Pause/Resume** | `l06_1` `App` | `20 / 20` pts | Turn 1 pauses without publishing; Turn 2 `confirmed=True` executes publish |
| **R5: Logging & Cleanup** | `l06_1` lifecycle + ledger | `20 / 20` pts | Emits `agent_start`/`agent_end`, writes `last_run_duration_sec`, `active_entries == 0` in `adk_lab.ledger` |
| **Gate 6 Deprecation Exclusivity** | `m01`–`m06` vs. `m90_` | Strict parity | `0` `DeprecationWarning`s across `m01`–`m06`; required `DeprecationWarning`s inside `m90_/l90_{1,2,3}` (`GOLD_INTERMEDIATE_DEPR_PATHS`) |

## 5. Architectural Trade-Offs and Anti-Patterns

| Decision | Chosen Pattern (ADK `2.15.0`) | Rejected Anti-Pattern | Rationale |
| :--- | :--- | :--- | :--- |
| **Capstone code organization** | Single cohesive `Workflow` (`<= 150` logical lines) with injectable `_CLIENTS` | Monolithic 400-line script mixing `try/except` mocks and live code | Keeps `agent.py` readable for learners and immediately loadable by `NestedAgentLoader` with zero credentials. |
| **Legacy `LoopAgent` fix in `l90_3`** | Attach built-in `from google.adk.tools import exit_loop` on `thelook_sql_critic` | Omitting `exit_loop` (original legacy bug) | Without `exit_loop`, `LoopAgent` never receives `actions.escalate = True` and burns all `max_iterations`. |
| **Migration bridge to Stage 3** | Capstone runs regional Cloud DLP + Knowledge Catalog + local callbacks; Stage 3 adds regional Model Armor, Agent Identity, A2A, and Governance Studio | Mixing Stage 3 enterprise platform services prematurely into Stage 2 | Preserves a progressive learning curve from `google-adk-basics` -> `google-adk-intermediate` -> `google-adk-advanced`. |

## 6. Verification and Break-It Contract

1. **`l06_1/demo.py --offline`:** Asserts all five pillars (`catalog_blocked=True`, `dlp_masked=True`, `confirmation_requested=True`, `confirmation_resumed=True`, `workflow_stage="completed"`). Stage 5 proves HITL rejection (`confirmed=False`) and `DROP TABLE` SQL are blocked.
2. **`l06_1/grade.py --offline --target solution.py`:** Scores `100 / 100` (`exit 0`); running `--target exercise.py` fails `< 100` (`exit 1`).
3. **`m90_/l90_{1,2,3}`:** `tests/test_deprecations_and_stubs.py` confirms all three emit `DeprecationWarning` referencing `m90_appendix_legacy_agent_migration/l90_*/agent.py`, `l90_3` exits early via `exit_loop` (`critic_turns == 2 < 4`), and all 22 core lessons emit `0` `DeprecationWarning`s.

## 7. Capstone Stage Latency, Cost Share, and Stepwise `1.x` Migration Protocol

In the Stage 2 capstone reference profile (`l06_1_daily_kpi_workflow` on `gemini-3.8-flash` using `adk_lab/pricing.json`), deterministic guardrails account for less than `5%` of end-to-end latency and cost while preventing high-impact data incidents:

| Capstone Stage | Median Latency (ms) | Share of Run Cost (%) | Primary Security / Correctness Value |
| :--- | :---: | :---: | :--- |
| **BigQuery dry-run check** | `95 ms` | `0.0%` | Rejects scans exceeding byte cap before billing occurs |
| **Knowledge Catalog aspect check** | `14 ms` | `0.2%` | Blocks `adk_workshop.thelook_users_copy` (`RESTRICTED_PII`) pre-SQL |
| **KPI fan-out + synthesis** | `1,480 ms` | `74.5%` | Produces verified daily category revenue and return metrics |
| **Cloud DLP de-identification** | `72 ms` | `4.3%` | Redacts PII infoTypes prior to synthesis or downstream Model Armor (repo rule) |
| **HITL confirmation resume** | `160 ms` | `20.5%` | Prevents unapproved executive publishing via `adk_request_confirmation` |
| **Cloud Logging audit sink** | `24 ms` | `0.5%` | Emits masked `agent_start` / `agent_end` JSON telemetry |

### Stepwise Legacy `1.x` -> ADK `2.15.0` Migration Protocol (`m90_`)

1. **Inventory deprecated imports:** Run pytest with `-W default::DeprecationWarning` to locate every `SequentialAgent`, `ParallelAgent`, `LoopAgent`, `google.adk.tools.bigquery`, `Runner(plugins=...)`, and `AgentTool(include_plugins=True)` site.
2. **Replace sequential chains (`l90_1` -> `l01_1`):** Convert `SequentialAgent(sub_agents=[a, b])` to `Workflow(name=..., edges=[(START, a, b)])` with explicit `output_key` or `Event(state=...)` handoffs.
3. **Replace parallel fan-out (`l90_2` -> `l01_3`):** Convert `ParallelAgent` to tuple fan-out `(START, (a, b), JoinNode(...))`, add Pydantic `output_schema` to LLM branches for persistent rehydration, and confirm `run_live()` compatibility.
4. **Replace loops (`l90_3` -> `l01_5`):** Replace `LoopAgent` + `exit_loop` (`actions.escalate = True`) with a cyclic `Workflow` routing on `Event(route="revise")` / `Event(route="approved")`, verify `output_key` overwrite on the refiner, and enforce a `max_attempts` cap in `ctx.state`.
5. **Re-wrap nested workflows (`l03_3`):** Move any workflow formerly nested in `LlmAgent(sub_agents=[...])` into `LlmAgent(tools=[workflow])` (`NodeTool`) with an explicit `input_schema`.
6. **Lock CI regression guard:** Flip `-W error::DeprecationWarning` on all migrated modules while isolating educational references exclusively inside `m90_appendix_legacy_agent_migration/`.

## 8. Verification Commands and Bridge to Stage 3 (`google-adk-advanced`)

Run the capstone demo, automated 100-point grader (positive and negative targets), and `m90_` legacy deprecation exclusivity checks from the repository root:

```bash
# 1. Run Stage 2 Capstone offline and grade reference solution (expect 100/100, exit 0)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline --target solution.py

# 2. Confirm uncompleted exercise fails grading cleanly (expect < 100, exit 1)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline --target exercise.py

# 3. Verify m90_ legacy appendix deprecation exclusivity and all 15 moved-to stubs
workshops/google-adk-intermediate/.venv/bin/pytest workshops/google-adk-intermediate/tests/test_deprecations_and_stubs.py -q
```

### Architectural Handoff to Stage 3 (`google-adk-advanced`)

Completing `l06_1_daily_kpi_workflow` establishes the exact foundation that [`google-adk-advanced`](../../google-adk-advanced/README.md) extends in Stage 3:

- **Guardrail promotion:** Callback-level Cloud DLP + Knowledge Catalog checks evolve into composable `BasePlugin` layers paired with Regional Model Armor (`ModelArmorPlugin`, running **after** Cloud DLP per the repository architecture rule).
- **Distributed protocols:** In-process `Workflow` and `NodeTool` orchestration expands to MCP, OpenAPI, A2A remote agents, and Agent Identity / API Gateway governance.
- **Enterprise telemetry:** Structured Cloud Logging expands to BigQuery Agent Analytics (`agent_events`), OpenTelemetry tracing, and the Governance Studio web interface (`127.0.0.1:8086`).

## Official Documentation

- [ADK 1.x to 2.x Migration Guide](https://adk.dev/get-started/migrate/)
- [Legacy Workflow Agents Overview](https://adk.dev/agents/workflow-agents/)
- [Legacy SequentialAgent Reference](https://adk.dev/agents/workflow-agents/sequential-agents/)
- [Legacy ParallelAgent Reference](https://adk.dev/agents/workflow-agents/parallel-agents/)
- [Legacy LoopAgent Reference](https://adk.dev/agents/workflow-agents/loop-agents/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
