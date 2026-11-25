---
marp: true
theme: default
paginate: true
---

# Google ADK Intermediate — Deck 03
## HITL Confirmation, Async LRO, Event Tools, Capstone, and Legacy Migration

- **Modules:** M05 (`l05_1`–`l05_4`), M06 Capstone (`l06_1` + `grade.py`), and Appendix `m90_` (`l90_1`–`l90_3`)
- **Running Scenario:** **TheLook Analyst Stage 2** (`bigquery-public-data.thelook_ecommerce` + `adk_workshop`)
- **Runtime:** Python `3.12`, `uv`, `google-adk==2.15.0` on Vertex AI
- **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) (`Apache-2.0`)
- **Companion Guides:** [Cheatsheet 04](../cheatsheets/04_hitl_lro_resume_and_event_tools.md) | [Cheatsheet 06](../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) | [Architectures 05–06](../architectures/README.md)

---

## High-Impact Tool Confirmation: Static & Dynamic Callable (`l05_1`)

Gate irreversible or costly actions using `FunctionTool(require_confirmation=...)` inside a resumable `App`:

- **Static gate:** `FunctionTool(func=publish_kpi_snapshot, require_confirmation=True)` pauses unconditionally before publishing executive briefs.
- **Dynamic gate:** `FunctionTool(func=run_cost_guarded_query, require_confirmation=exceeds_byte_threshold)` runs a `\$0.00` BigQuery dry run first:
  - Cheap query (`10.4 MB <= 50 MB`) executes immediately with `0` friction.
  - Expensive query (`250 MB > 50 MB`) pauses BEFORE execution and waits for human approval.
- **Legacy bug removed:** Never check a non-existent top-level confirmation attribute on `Event` — read `FunctionCall(name="adk_request_confirmation")` and `event.actions.requested_tool_confirmations`.

---

## Two-Turn Confirmation Resume Protocol (`l05_1`)

```mermaid
sequenceDiagram
    participant Op as Operator / demo.py
    participant Runner as InMemoryRunner(Resumable App)
    participant Tool as run_cost_guarded_query

    Op->>Runner: Turn 1: Execute 250 MB CROSS JOIN query
    Runner-->>Op: FunctionCall(name='adk_request_confirmation', id=confirm_id)
    Note over Op: Tool has NOT run yet while awaiting operator decision
    Op->>Runner: Turn 2: FunctionResponse(id=confirm_id, response={'confirmed': True})
    Runner->>Tool: Execute approved query
    Tool-->>Runner: Verified KPI rows
    Runner-->>Op: Final summary
```

- **Rejection safety (`confirmed=False`):** Tool never runs; ADK returns `{"error": "This tool call is rejected."}` so the model reports the cancellation cleanly.

---

## Async `LongRunningFunctionTool`: 2-Call vs. 3-Call LLM Split (`l05_2`)

Submit non-blocking BigQuery jobs (`bigquery.Client().query(sql)` without calling `.result()` inside the tool) and resume once the job completes:

| Tool Return Value | Turn 1 LLM Calls | Turn 2 LLM Calls | Total LLM Calls |
| :--- | :---: | :---: | :---: |
| **`{"status": "PENDING", "job_id": "..."}`** | `2` (tool call + pending user ack) | `1` (final rows summary) | **3** |
| **`None`** | `1` (pauses immediately after tool call) | `1` (final rows summary) | **2** |

- **Critical CI tip:** Always match your `ScriptedLlm` turn count to whether the LRO returns a pending dict (`3` turns) or `None` (`2` turns) to avoid off-by-one test failures.
- **Resume payload:** Deliver `FunctionResponse(id=lro_call_id, name="start_bigquery_kpi_job", response={"status": "DONE", "rows": [...]})`.

---

## Parallel Async Tool Calling Across Three GCP Services (`l05_3`)

When a Gemini turn emits multiple `FunctionCall` parts simultaneously, ADK executes `async def` tools concurrently:

- **Three TheLook sources in one turn:**
  1. `fetch_bq_category_revenue` (`BigQuery`, `~420 ms`)
  2. `fetch_gcs_analytics_sla` (`Cloud Storage`, `~210 ms`)
  3. `fetch_monitoring_bq_latency` (`Cloud Monitoring REST`, `~310 ms`)
- **Speedup:** Wall-clock time drops from `940 ms` sequential sum to `445 ms` concurrent gather (`2.11x` faster).
- **Event-loop rule:** Always offload synchronous SDK clients via `await asyncio.to_thread(...)`; blocking `time.sleep` or sync `.result()` collapses concurrency back to `sum(t_i)`.

---

## Event-Driven Alert Triage: Pub/Sub and Eventarc (`l05_4`)

Bridge operational pipeline alerts into typed downstream decisions without custom polling glue:

- **`PubSubToolset` (`google.adk.tools.pubsub`, `STABLE`):**
  - Exposes `pull_messages` and `acknowledge_messages` over `adk-thelook-pipeline-alerts-sub`.
  - **Gotcha:** Passing `tool_filter=[]` selects **zero** tools; omit `tool_filter` for all three or list exact tool names.
  - **Redelivery safety:** Never acknowledge before triage succeeds; unacked alerts remain queued for retry.
- **`EventarcToolset` (`google.adk.integrations.eventarc`, `@experimental` `UserWarning` only):**
  - Use `create_publish_tool(..., bus=..., ce_attributes_binding=..., payload_schema=TriageDecision)` to lock destination bus, CloudEvent `type`/`source`, and Pydantic schema.

---

## Stage 2 Capstone Architecture: TheLook Daily KPI Workflow (`l06_1`)

```mermaid
flowchart LR
    S["START"] --> P["prepare_kpi_scope<br/>@node"]
    P --> A["kpi_analyst_node<br/>Cloud Logging Callbacks"]
    A -->|"before_tool"| G["Knowledge Catalog + SQL Gate<br/>Blocks thelook_users_copy"]
    G --> BQ["BigQuery<br/>thelook_orders_copy"]
    BQ -->|"after_tool (Repo DLP-First)"| DLP["Cloud DLP<br/>[EMAIL_ADDRESS]"]
    DLP --> A
    A -->|"require_confirmation=True"| H["HITL Pause / Resume"]
    H --> C["compile_executive_brief<br/>workflow_stage='completed'"]
```

- Single cohesive `agent.py` (`<= 150` logical lines, `0` `try/except`, `0` offline imports, `0` deprecated workflow agents).

---

## Automated Capstone Grading (`grade.py`) — 100-Point Rubric

Run `uv run --directory workshops/google-adk-intermediate python m06_capstone/l06_1_daily_kpi_workflow/grade.py --offline --target solution.py`:

| Pillar | Points | Automated Verification |
| :--- | :---: | :--- |
| **R1: Graph & Budget** | `20` | `Workflow` + resumable `App` + `<= 150` lines + `0` legacy agents |
| **R2: Knowledge Catalog** | `20` | Blocks `thelook_users_copy` (`RESTRICTED_PII`); allows `thelook_orders_copy` |
| **R3: SQL + Cloud DLP** | `20` | Blocks `DELETE`; masks email -> `[EMAIL_ADDRESS]` (repo DLP-first rule) |
| **R4: HITL Pause/Resume** | `20` | Turn 1 pauses cleanly; Turn 2 `confirmed=True` publishes brief |
| **R5: Logging & Cleanup** | `20` | Structured `agent_start`/`agent_end` + `active_entries == 0` in ledger |

- Reference `solution.py` scores **`100/100`** (`exit 0`); uncompleted `exercise.py` scores `< 100` (`exit 1`).

---

## Migrating Legacy `1.x` Workflow Agents (`m90_` Appendix)

Why are `SequentialAgent`, `ParallelAgent`, and `LoopAgent` deprecated in ADK `2.15.0`?

- **No dynamic routing or mid-graph `RequestInput`:** Control flow is locked to static `sub_agents` lists.
- **`run_live()` incompatibility:** `ParallelAgent` and `LoopAgent` raise `NotImplementedError` under live audio streaming.
- **Hidden `LoopAgent` failure (`l90_3`):** Omitting `tools=[exit_loop]` prevents `actions.escalate = True`, burning all `max_iterations` every run.
- **Workshop Gate 6 isolation:** All 22 core lessons (`m01`–`m06`) MUST emit **0** `DeprecationWarning`s; deprecated classes are strictly allowlisted and verified inside `m90_appendix_legacy_agent_migration/l90_{1,2,3}_*`.

---

## Side-by-Side `1.x` -> ADK `2.15.0` Migration Patterns

| Legacy Appendix Lesson | Legacy `1.x` Pattern | ADK `2.15.0` Replacement |
| :--- | :--- | :--- |
| `l90_1_sequential_agent` | `SequentialAgent(sub_agents=[a, b])` | `Workflow(name=..., edges=[(START, a, b)])` (`l01_1`) |
| `l90_2_parallel_agent` | `ParallelAgent(sub_agents=[a, b])` + wrapper | `Workflow(edges=[(START, (a, b), JoinNode(...), merge)])` + `output_schema` (`l01_3`) |
| `l90_3_loop_agent` | `LoopAgent(sub_agents=[critic], max_iterations=4)` + `exit_loop` | Cyclic `Workflow` with `Event(route="revise"/"approved")` + `output_key` (`l01_5`) |
| Nested in `LlmAgent.sub_agents` | `LlmAgent(sub_agents=[legacy_seq])` | `LlmAgent(tools=[modern_wf])` (`NodeTool`, `l03_3`) |

---

## FinOps, `pricing.json` Guardrails, and Zero-Orphan Teardown

Keep live cohort spend predictable (`<\$1.50` per learner across the full track; `\$0.00` offline):

- **Reference pricing (`adk_lab/pricing.json`, 90-day staleness warning):** `gemini-3.8-flash` (`\$0.75/\$3.75` per 1M input/output tokens), `gemini-3.5-flash-lite` (`\$0.25/\$1.50`), Agent Compute (`\$0.085/vCPU-hr`).
- **Auto-expiring Terraform guardrails:** 7-day GCS lifecycle (`<project>-adk-intermediate`), 7-day BigQuery dataset/table expiration (`adk_workshop`, `thelook_*_copy`), keyless SA `adk-intermediate-rt`.
- **Mandatory teardown sign-off:**

```bash
uv run --directory workshops/google-adk-intermediate python infra/teardown.py
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run  # confirm active_entries == 0
```

---

## Track Progression: Stage 2 -> Stage 3 (`google-adk-advanced`)

You now have a deterministic, governed, resumable **Stage 2 Daily KPI Workflow**. Next in [`workshops/google-adk-advanced/`](../../google-adk-advanced/README.md):

1. Promote per-agent callbacks into reusable **`BasePlugin`** hooks and BigQuery Agent Analytics (`agent_events`).
2. Layer **Regional Model Armor (`ModelArmorPlugin`)** *after* Cloud DLP redaction (continuing the repository DLP-first architecture rule).
3. Add **Vertex AI Context Caching**, **MCP / OpenAPI / A2A** protocols, **Agent Identity**, **Gemini Live**, and the **Governance Studio** (`127.0.0.1:8086`).
4. **Deep reading:** [Lecture 05](../lectures/05_hitl_confirmation_async_lro_and_event_tools.md) | [Lecture 06](../lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md) | [References](../references/README.md)
