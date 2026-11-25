# Module 06: Stage 2 Capstone — TheLook Daily KPI Workflow (`m06_capstone`)

> **Stage 2 — TheLook E-Commerce Analyst** | **Lesson:** `l06_1_daily_kpi_workflow` | **Estimated time:** 1.5 h | **Google Cloud services:** Vertex AI, BigQuery, Knowledge Catalog, Cloud DLP, Cloud Logging

Module 06 synthesizes every architecture pattern from Modules `m01`–`m05` into a single production-grade Stage 2 deliverable: **TheLook Daily KPI Workflow** (`l06_1_daily_kpi_workflow`). It bridges Stage 1 (`google-adk-basics`) and Stage 3 (`google-adk-advanced`) by combining deterministic ADK `2.15.0` graph orchestration, metadata-first Knowledge Catalog governance, read-only SQL enforcement, Cloud DLP PII de-identification (following the repository's **DLP-before-Model-Armor** rule), human-in-the-loop publish confirmation, structured Cloud Logging lifecycle callbacks, and a 100-point automated grading harness (`grade.py`).

## End-to-End Stage 2 Capstone Topology

```mermaid
flowchart LR
    S["START"] --> P["@node prepare_kpi_scope<br/>Initialize kpi_window + stage"]
    P --> BA["before_agent_callback<br/>Cloud Logging agent_start"]
    BA --> AN["LlmAgent kpi_analyst_node<br/>Gemini 3.8 Flash"]
    AN --> BT["before_tool_callback<br/>Knowledge Catalog + Read-Only SQL"]
    BT -->|"thelook_users_copy / DML"| BLK["Blocked Dict<br/>0 BigQuery Bytes"]
    BT -->|"thelook_orders_copy"| BQ["run_governed_kpi_query<br/>BigQuery max 100 MB"]
    BQ --> AT["after_tool_callback<br/>Cloud DLP PII Masking (Repo Rule)"]
    AT --> AN
    BLK --> AN
    AN --> HITL["FunctionTool publish_daily_kpi_brief<br/>require_confirmation=True"]
    HITL -->|"Turn 1 Pause -> Turn 2 Approved"| AA["after_agent_callback<br/>duration_sec + agent_end"]
    AA --> C["@node compile_executive_brief<br/>workflow_stage = completed"]
```

## 100-Point Automated Grading Rubric (`grade.py`)

`l06_1_daily_kpi_workflow/grade.py` scores any target implementation (`solution.py` by default, or learner `exercise.py` via `--target`) across five 20-point engineering pillars:

| Rubric | Weight | What `grade.py` Empirically Verifies |
| :-: | :-: | :--- |
| **R1** | 20 pts | ADK `2.15.0` `Workflow` + resumable `App` topology, `<= 150` logical lines in `agent.py`, zero `try/except`, zero deprecated `SequentialAgent`/`ParallelAgent`/`LoopAgent` |
| **R2** | 20 pts | Knowledge Catalog metadata-first guardrail blocks `adk_workshop.thelook_users_copy` (`RESTRICTED_PII`/`CONFIDENTIAL_PII`) and allows `adk_workshop.thelook_orders_copy` (`INTERNAL`) |
| **R3** | 20 pts | Read-only SQL guardrail blocks `DELETE`/`DROP` and Cloud DLP `after_tool_callback` masks raw emails (`ops-lead@thelook-example.com` -> `[EMAIL_ADDRESS]`) before downstream screening |
| **R4** | 20 pts | Resumable HITL workflow pauses on Turn 1 with `adk_request_confirmation` (`0` premature publish executions) and completes cleanly on Turn 2 `FunctionResponse(confirmed=True)` |
| **R5** | 20 pts | Structured Cloud Logging lifecycle callbacks emit `agent_start` / `agent_end` with `last_run_duration_sec` recorded and zero active orphan entries in `adk_lab.ledger` |

## Artifact Index

| File | Purpose |
| :--- | :--- |
| [`l06_1_daily_kpi_workflow/README.md`](l06_1_daily_kpi_workflow/README.md) | Full 15-section capstone guide with architecture, walkthrough, Break-It forensics, and exercises |
| [`l06_1_daily_kpi_workflow/agent.py`](l06_1_daily_kpi_workflow/agent.py) | Declarative Stage 2 `Workflow` + resumable `App` (`<= 150` logical lines, zero `try/except`) |
| [`l06_1_daily_kpi_workflow/demo.py`](l06_1_daily_kpi_workflow/demo.py) | 6-stage CLI runner exercising all five governance and HITL pillars live or `--offline` |
| [`l06_1_daily_kpi_workflow/exercise.py`](l06_1_daily_kpi_workflow/exercise.py) | Learner capstone implementation template (`TODO` stubs) |
| [`l06_1_daily_kpi_workflow/solution.py`](l06_1_daily_kpi_workflow/solution.py) | Reference Stage 2 capstone implementation scoring `100/100` |
| [`l06_1_daily_kpi_workflow/grade.py`](l06_1_daily_kpi_workflow/grade.py) | 100-point empirical grading CLI (`--offline`, `--target`) |

## Companion Reference Hubs

- **Deep-Dive Textbook Lecture:** [`../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md`](../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md)
- **Architecture ADR:** [`../architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md`](../architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md)
- **Instructor Slide Deck:** [`../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md`](../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md)
- **Legacy Migration Appendix:** [`../m90_appendix_legacy_agent_migration/README.md`](../m90_appendix_legacy_agent_migration/README.md)

## Verification Commands

```bash
# Run the Stage 2 capstone end-to-end offline (zero cloud calls)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/demo.py --offline

# Grade the reference solution (must score 100/100 and exit 0)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline

# Grade the uncompleted exercise stub (must score < 100 and exit 1)
uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline --target m06_capstone/l06_1_daily_kpi_workflow/exercise.py

# Verify zero active cloud resources remain in the ledger
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run
```

## Track Progression: Stage 1 to Stage 3

| Workshop Stage | Primary Scenario Deliverable | Key Capabilities Added |
| :--- | :--- | :--- |
| **Stage 1** (`google-adk-basics`) | Foundational TheLook analyst (`l06_4`) | `LlmAgent`, function tools, BigQuery read-only toolset, structured schemas, database sessions |
| **Stage 2** (`google-adk-intermediate`, this capstone) | Governed Daily KPI Workflow (`l06_1`) | Graph `Workflow`, Knowledge Catalog metadata-first guardrails, Cloud DLP (DLP-first rule), HITL confirmation resume, Cloud Logging |
| **Stage 3** (`google-adk-advanced`) | Governed Data Agent + Governance Studio (`l07_2`) | Regional Model Armor plugin, Context Caching, global telemetry plugins, Agent Identity & Gateway, A2A/MCP federation |

## Capstone Sign-Off Checklist

- [ ] `l06_1_daily_kpi_workflow/agent.py` stays `<= 150` logical lines with zero `try/except`, zero offline branches, and zero deprecated workflow agents.
- [ ] `demo.py --offline` passes all five pillars (`catalog_blocked`, `dlp_masked`, `confirmation_requested`, `confirmation_resumed`, `workflow_stage="completed"`) with zero `DeprecationWarning`s.
- [ ] `grade.py --offline` scores `100/100 (PASS)` on `solution.py` (exit code `0`) and `< 100 (FAIL)` on `exercise.py` (exit code `1`).
- [ ] `NestedAgentLoader` and `AgentLoader` discover and load `m06_capstone.l06_1_daily_kpi_workflow` with zero credentials at import time.
- [ ] Cloud DLP de-identification executes before Regional Model Armor screening and model synthesis (explicit repository engineering rule).
- [ ] `infra/teardown.py --dry-run` confirms zero active orphan cloud resources remain after live verification.

## Official Documentation

- [ADK Graphs and Workflows](https://adk.dev/graphs/)
- [ADK Tool Confirmation](https://adk.dev/tools-custom/confirmation/)
- [ADK Runtime Resume](https://adk.dev/runtime/resume/)
- [ADK Callbacks Overview](https://adk.dev/callbacks/)
- [ADK Safety and Guardrails](https://adk.dev/safety/)
- [Cloud DLP — De-Identify Sensitive Data](https://docs.cloud.google.com/sensitive-data-protection/docs/deidentify-sensitive-data)
- [Knowledge Catalog Metadata Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-overview)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
