# Instructor Delivery Guide — Google ADK Intermediate (`google-adk-intermediate`)

Operational runbook, provisioning checklist, dual pacing schedules, live-delivery troubleshooting matrix, module facilitation checkpoints, and zero-orphan teardown sign-off for **Stage 2: TheLook Analyst Multi-Agent Orchestration and Governed Workflows** (`google-adk==2.15.0`).

- **Workshop home:** [`./README.md`](./README.md)
- **Prerequisite track:** [`../google-adk-basics/README.md`](../google-adk-basics/README.md)
- **Infrastructure runbook:** [`./infra/README.md`](./infra/README.md)
- **Reference hubs:** [`lectures/`](./lectures/README.md) | [`architectures/`](./architectures/README.md) | [`cheatsheets/`](./cheatsheets/README.md) | [`slides/`](./slides/README.md) | [`references/`](./references/README.md)

## 1. Pre-Class Bootstrap and Provisioning Checklist

Complete these steps at least 30 minutes before cohort kickoff (or run `--offline` if teaching in an air-gapped environment). Never commit `.env`, `uv.lock`, `.adk/`, `*.db`, or `.adk_lab_state.json*`.

### Environment Sync and Dry-Run Preview

```bash
# 1. Sync isolated Python 3.12 virtualenv with google-adk 2.15.0 + adk-lab
uv sync --directory workshops/google-adk-intermediate

# 2. Verify Vertex AI ADC, enabled APIs, and active GA model IDs (masked project output)
uv run --directory workshops/google-adk-intermediate python -m adk_lab.preflight

# 3. Preview Terraform and bootstrap actions with zero cloud calls
python3 workshops/google-adk-intermediate/infra/bootstrap.py --dry-run

# 4. Provision Google Cloud resources, copy two 500-row TheLook tables, and attach Knowledge Catalog aspects
uv run --directory workshops/google-adk-intermediate python infra/bootstrap.py --apply
```

### Why `infra/bootstrap.py --apply` Copies Two Small TheLook Tables

BigQuery public tables under `bigquery-public-data.thelook_ecommerce` are externally owned read-only assets and cannot store project-owned **Knowledge Catalog** aspects. Running `infra/bootstrap.py --apply` copies two 500-row slices into `<project>.adk_workshop` with automatic 7-day table expiration (`adk_workshop.thelook_orders_copy` tagged `INTERNAL`, and `adk_workshop.thelook_users_copy` tagged `RESTRICTED_PII`), enabling real live metadata-first governance in `l04_5` and Capstone `l06_1`.

### Mandatory Google Cloud APIs, Resources, and Least-Privilege IAM (`infra/main.tf`)

Every API and IAM binding below matches `workshops/google-adk-intermediate/infra/main.tf` and `../../google-adk-shared/infra/modules/base` verbatim. The runtime service account `adk-intermediate-rt` is **keyless** (zero static JSON keys exported).

| Google Cloud API | Least-Privilege Role (`infra/main.tf`) | Provisioned Workshop Resource / Purpose |
| :--- | :--- | :--- |
| `aiplatform.googleapis.com` | `roles/aiplatform.user` | Vertex AI Gemini inference (`gemini-3.8-flash`, `gemini-3.5-flash-lite`) |
| `bigquery.googleapis.com` | `roles/bigquery.jobUser`, `roles/bigquery.dataEditor` | `bigquery-public-data.thelook_ecommerce` reads/dry-runs + 7-day expiring `adk_workshop` & `agent_analytics` datasets |
| `storage.googleapis.com` | `roles/storage.objectAdmin` | UBLA + PAP enforced GCS bucket `<project>-adk-intermediate` (7-day lifecycle) |
| `serviceusage.googleapis.com` | `roles/serviceusage.serviceUsageConsumer` | API quota attribution and pre-flight verification |
| `artifactregistry.googleapis.com` | `roles/artifactregistry.writer` | Shared base Artifact Registry repository for Stage 2–4 continuity |
| `dlp.googleapis.com` | `roles/dlp.user` | Sensitive Data Protection de-identify template `adk-thelook-pii-deid` (`replace_with_info_type_config = true`) |
| `dataplex.googleapis.com` | `roles/dataplex.metadataReader` (+ `roles/dataplex.catalogEditor` at bootstrap) | Knowledge Catalog aspect type `adk-data-sensitivity` (`location = "global"`) |
| `pubsub.googleapis.com` | `roles/pubsub.subscriber`, `roles/pubsub.publisher` | Topic `adk-thelook-pipeline-alerts` & subscription `adk-thelook-pipeline-alerts-sub` (24h retention, 30s ack) |
| `eventarc.googleapis.com` | `roles/eventarc.publisher` | Regional Eventarc message bus `adk-thelook-triage-bus` |
| `logging.googleapis.com` | `roles/logging.logWriter` | Structured JSON audit stream `adk_thelook_lifecycle` (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`) |

## 2. Complete Reference Hub Matrix

Distribute links to these companion artifacts before each module so learners have theory, ADRs, copy-paste syntax, slides, and curated references in one place:

| Hub Directory | Files Included | Recommended Teaching Role |
| :--- | :--- | :--- |
| [`lectures/`](./lectures/README.md) | [`01`](./lectures/01_workflow_graphs_and_stateful_dag_execution.md), [`02`](./lectures/02_dynamic_resilient_and_human_interruptible_graphs.md), [`03`](./lectures/03_multi_agent_delegation_and_hybrid_coordination.md), [`04`](./lectures/04_callbacks_guardrails_dlp_and_knowledge_catalog.md), [`05`](./lectures/05_hitl_confirmation_async_lro_and_event_tools.md), [`06`](./lectures/06_stage2_capstone_architecture_and_legacy_workflow_migration.md) | Deep textbook pre-read and post-class reference with embedded dual-panel PNG charts |
| [`architectures/`](./architectures/README.md) | [`00`](./architectures/00_intermediate_track_blueprint.md), [`01`](./architectures/01_workflow_graphs_and_state_flow_topology.md), [`02`](./architectures/02_dynamic_resilient_and_resumable_graph_topology.md), [`03`](./architectures/03_multi_agent_delegation_and_node_tool_topology.md), [`04`](./architectures/04_callbacks_dlp_and_knowledge_catalog_guardrail_topology.md), [`05`](./architectures/05_hitl_resume_lro_and_pubsub_eventarc_topology.md), [`06`](./architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md) | System topology diagrams, IAM boundaries, and architectural trade-off reviews |
| [`cheatsheets/`](./cheatsheets/README.md) | [`01`](./cheatsheets/01_workflow_edges_routes_and_node_types.md), [`02`](./cheatsheets/02_workflow_data_passing_and_state_matrix.md), [`03`](./cheatsheets/03_callbacks_return_semantics_and_guardrails.md), [`04`](./cheatsheets/04_hitl_lro_resume_and_event_tools.md), [`05`](./cheatsheets/05_multi_agent_delegation_decision_matrix.md), [`06`](./cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) | Open alongside the editor during `exercise.py` coding labs |
| [`slides/`](./slides/README.md) | [`Deck 01`](./slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md), [`Deck 02`](./slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md), [`Deck 03`](./slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md) | Projected instructor decks (`12` slides each, Marp HTML/PDF ready) |
| [`references/`](./references/README.md) | [`references/README.md`](./references/README.md) | Complete module-grouped official ADK `2.15.0` and Google Cloud reference index |

## 3. Dual Pacing Schedules

### Option A — 2-Day Standard Schedule (`11–13 Hours`, Full 25-Lesson Cohort)

| Session Block | Duration | Deck & Modules | Hands-On Labs Executed | Checkpoint Gate |
| :--- | :---: | :--- | :--- | :--- |
| **Day 1 AM — Kickoff & M01** | `3.0 h` | Setup + Deck 01 (`M01`) | `preflight`, `bootstrap`, `l01_1`–`l01_5` | Cyclic SQL critic approves Draft 2 in `2` attempts (`l01_5`) |
| **Day 1 Mid — M02** | `2.0 h` | Deck 01 (`M02`) | `l02_1`–`l02_4` | `peak_parallel_workers <= 2`, `RequestInput` Turn 2 resumes (`l02_3`) |
| **Day 1 PM — M03** | `1.5 h` | Deck 02 (`M03`) | `l03_1`–`l03_3` | `mode="task"` (`finish_task`) and `NodeTool` run with `0` warnings |
| **Day 2 AM — M04** | `2.5 h` | Deck 02 (`M04`) | `l04_1`–`l04_5` | `thelook_users_copy` blocked via Knowledge Catalog; DLP masks email |
| **Day 2 Mid — M05** | `2.0 h` | Deck 03 (`M05`) | `l05_1`–`l05_4` | `250 MB` query pauses/resumes; Pub/Sub ack + Eventarc CloudEvent |
| **Day 2 PM — M06, `m90_` & Teardown** | `2.0 h` | Deck 03 (`M06`, `m90_`) | `l06_1` + `grade.py`, optional `l90_1`–`l90_3`, `teardown.py` | `grade.py --offline --target solution.py` scores `100/100`; `active_entries == 0` |

### Option B — 1-Day Express Schedule (`7.5–8.0 Hours`, Core Live Labs)

Run core live demos in class and assign remaining lessons as self-paced `exercise.py` homework:

1. **09:00–10:45 (`1.75 h`) — Preflight & M01 Core:** `preflight`, `l01_1`, `l01_3` (tuple fan-out + `JoinNode`), `l01_5` (cyclic dry-run critic). Assign `l01_2` and `l01_4` self-paced.
2. **11:00–12:30 (`1.50 h`) — M02 Core:** `l02_1` (`ctx.run_node` + `max_parallel_workers`), `l02_2` (`RetryConfig` + `ReflectAndRetryToolPlugin`), `l02_3` (`RequestInput`). Assign `l02_4` self-paced.
3. **13:30–14:45 (`1.25 h`) — M03 Core:** `l03_1`, `l03_2` (`mode="task"` + `finish_task`), `l03_3` (`NodeTool` + `AgentTool`).
4. **14:45–16:00 (`1.25 h`) — M04 Core:** `l04_2` (SQL allowlist + Cloud DLP-first rule) and `l04_5` (Knowledge Catalog sensitivity aspects). Assign `l04_1`, `l04_3`, `l04_4` self-paced.
5. **16:15–17:45 (`1.50 h`) — M05, Capstone & Teardown:** `l05_1`, `l05_2`, `l05_4`, Capstone `l06_1` + `grade.py`, and mandatory `infra/teardown.py --dry-run` sign-off.

## 4. Troubleshooting Matrix (Live-Delivery Failure Modes)

Keep this nine-row diagnostic reference open during lab time to resolve the exact ADK `2.15.0` and Google Cloud issues learners encounter most often:

| # | Observed Error / Warning in Class | Root Cause | Immediate Instructor Fix |
| :-: | :--- | :--- | :--- |
| **1** | `DeprecationWarning` on Vertex AI startup | `.env` set `GOOGLE_GENAI_USE_VERTEXAI=TRUE` without `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` | Set **both** `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` (or call `cfg.apply_warning_free_env()`). |
| **2** | `DeprecationWarning` importing `BigQueryToolset` | Learner imported legacy `google.adk.tools.bigquery` | Switch import to `google.adk.integrations.bigquery` and `google.adk.integrations.bigquery.config`. |
| **3** | `DeprecationWarning: plugins argument in Runner` | Attached `ReflectAndRetryToolPlugin` to `Runner(plugins=...)` or omitted `include_plugins=False` on `AgentTool` | Move plugins onto `App(plugins=[...])` and pass `AgentTool(agent=..., include_plugins=False)`. |
| **4** | Pydantic `ValidationError` adding `Workflow` to `sub_agents` | `Workflow` subclasses `BaseNode`, not `BaseAgent` | Move the workflow into `LlmAgent(tools=[workflow])` so ADK wraps it automatically as `NodeTool`. |
| **5** | `RequestInput` pause never triggers or hangs | Learner wrapped `await ctx.run_node(...)` in `except BaseException:` | Replace with `except Exception:` because `NodeInterruptedError` inherits from `BaseException`. |
| **6** | `ScriptedLlm` turn mismatch on `LongRunningFunctionTool` (`l05_2`) | Pending-dict LRO consumes `3` LLM calls whereas `return None` consumes `2` | Match `offline_script.json` turns (`3` for pending dict, `2` for `return None`). |
| **7** | Knowledge Catalog rejects aspect attachment on public table | Learner targeted `bigquery-public-data.thelook_ecommerce.users` directly or used regional aspect type | Run `infra/bootstrap.py --apply` to copy slices into `adk_workshop` and verify `adk-data-sensitivity` has `location = "global"`. |
| **8** | `PubSubToolset` exposes zero tools to the model (`l05_4`) | Learner passed `tool_filter=[]` | Pass `tool_filter=["pull_messages", "acknowledge_messages"]` or `None` for all three tools. |
| **9** | `adk web` unreachable in VS Code Remote SSH on Cloudtop | Bound wrong host or conflicting port | Launch strictly on loopback: `adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate`. |

## 5. Module-by-Module Facilitation Notes and Checkpoint Criteria

1. **Module 01 (`m01_workflow_graphs`, `l01_1`–`l01_5`):**
   - *Key teaching emphasis:* Contrast prompt-only chains against compiled `Workflow` edges; highlight the five fixed legacy cheatsheet bugs (`google.adk.workflow`, no `END`, tuple fan-out, `RoutingMap`, `NodeTool`).
   - *Checkpoint:* All learners verify `l01_3` `JoinNode` emits a 3-key dict and `l01_5` converges `"revise"` -> `"approved"` in `2` attempts (`output_key="current_sql"` on `sql_refiner`).
2. **Module 02 (`m02_dynamic_and_resilient_graphs`, `l02_1`–`l02_4`):**
   - *Key teaching emphasis:* Explain why `@node(rerun_on_resume=True)` is mandatory for `ctx.run_node()`, why `NodeTimeoutError` (`Exception`) is retryable while `NodeInterruptedError` (`BaseException`) unwinds interrupts, and the Phase 0 N02 decision (`pytest` + `ScriptedLlm` v2 primary vs. `adk conformance test --mode replay` conceptual).
   - *Checkpoint:* Learners observe `1 <= peak_parallel_workers <= 2` (`l02_1`), dual node/tool retry recovery (`l02_2`), and Turn 1 pause -> Turn 2 `BackfillApproval` resume (`l02_3`).
3. **Module 03 (`m03_multi_agent_delegation`, `l03_1`–`l03_3`):**
   - *Key teaching emphasis:* Walk through the per-1,000-run token cost table (`\$2.40` Workflow -> `\$4.43` `NodeTool` -> `\$6.08` `mode="task"` -> `\$8.59` `transfer_to_agent`) and emphasize that `_TaskAgentTool` uses `worker.name` directly (with zero custom task prefix) while the worker finishes with `finish_task`.
   - *Checkpoint:* Learners verify `SingleFlow` leaf isolation in `l03_2` and zero deprecation warnings on `l03_3`.
4. **Module 04 (`m04_callbacks_and_guardrails`, `l04_1`–`l04_5`):**
   - *Key teaching emphasis:* Explicitly state the **Repository Architecture Rule**: running **Cloud DLP PII de-identification BEFORE Model Armor screening or LLM synthesis** is a repository engineering standard (not a vendor Model Armor API requirement). Distinguish local `before_model_callback` caching (`l04_3`) from Vertex AI Context Caching (Advanced `l03_1`).
   - *Checkpoint:* Learners see `adk_workshop.thelook_users_copy` blocked in `~12 ms` (`l04_5`), `DELETE` blocked and email masked to `[EMAIL_ADDRESS]` (`l04_2`), and `skip_summarization=True` halting after 1 LLM turn (`l04_4`).
5. **Module 05 (`m05_hitl_and_async_tools`, `l05_1`–`l05_4`):**
   - *Key teaching emphasis:* Contrast pre-execution confirmation (`FunctionTool(require_confirmation=...)`) against post-submission async jobs (`LongRunningFunctionTool`) and show why `asyncio.to_thread(...)` unlocks `~2.1x` concurrent speedup in `l05_3`.
   - *Checkpoint:* Learners verify cheap (`10.4 MB`) vs. expensive (`250 MB`) confirmation behavior (`l05_1`), `3`-vs-`2` LRO call counts (`l05_2`), and full Pub/Sub pull/ack -> Eventarc `TriageDecision` publish (`l05_4`).
6. **Module 06 (`m06_capstone`, `l06_1` + `grade.py`) and Appendix `m90_` (`l90_1`–`l90_3`):**
   - *Key teaching emphasis:* Have learners run `grade.py --offline --target exercise.py` first (confirming `< 100`, `exit 1`), complete the five pillars (`R1`–`R5`), then verify `100/100` (`exit 0`). In `m90_`, demonstrate why `GOLD_INTERMEDIATE_DEPR_PATHS` allows deprecation warnings ONLY inside `l90_1`–`l90_3` while enforcing `0` warnings across all 22 core lessons (`m01`–`m06`).
   - *Checkpoint:* `pytest workshops/google-adk-intermediate/tests -q` passes 100%, including `test_agent_loader.py` (all 25 lessons) and `test_deprecations_and_stubs.py`.

### Complete 25-Lesson Instructor Checkpoint Matrix

Use the checklist below to keep cohorts synchronized across all seven modules (`m01`–`m06` + `m90_`):

| Lesson ID | Suggested Time | Live Smoke? | Expected Key Output / Verification Signal |
| :--- | :---: | :---: | :--- |
| `l01_1_sequential_workflow` | `25 min` | Yes | `state["kpi_brief"]` populated; Stage 5 proves `<lambda>` fails `WorkflowConfigurationError` |
| `l01_2_data_passing_and_state` | `20 min` | Optional | `state["target_region"] == "US"`, `state["metric_window"] == "7d"`, `final_contains=["[US \| 7d]"]` |
| `l01_3_parallel_fan_out_and_join` | `30 min` | Yes | `JoinNode` emits exact 3-key dict; Stage 5 proves list `[a, b]` fan-out fails validation |
| `l01_4_conditional_routing` | `25 min` | Optional | `event.actions.route == "critical"`; Stage 5 confirms unmapped `"normal"` hits `DEFAULT_ROUTE` |
| `l01_5_loops_and_self_correction` | `35 min` | Yes | `loop_attempts == 2`, `"revise"` -> `"approved"` (`14.5 MB <= 50 MB`, `\$0.00` dry-run) |
| `l02_1_dynamic_nodes_and_parallel_workers` | `30 min` | Optional | `1 <= peak_parallel_workers <= 2` across 4 categories; Stage 5 confirms `rerun_on_resume=True` rule |
| `l02_2_retries_timeouts_and_errors` | `30 min` | Optional | `extract_attempts == 2`, `tool_attempts == 2`, `0` deprecation warnings; Stage 5 proves `NodeTimeoutError` |
| `l02_3_human_input_with_request_input` | `30 min` | Optional | Turn 1 emits `adk_request_input`; Turn 2 sets `backfill_status="executed"`; Stage 5 rejects cleanly |
| `l02_4_testing_workflows` | `25 min` | Offline | Both `"alert"` and `DEFAULT_ROUTE` pass in isolated sessions; N02 conformance replay explained |
| `l03_1_llm_routing_with_transfer` | `30 min` | Yes | Transfers to `bigquery_kpi_specialist` (`query_thelook_revenue`); Stage 5 tests policy specialist |
| `l03_2_task_mode_delegation` | `30 min` | Optional | Calls `sql_audit_worker` (exact `worker.name`) and `finish_task`; `SingleFlow` leaf verified |
| `l03_3_workflows_as_tools_and_decision_matrix` | `30 min` | Optional | Runs `NodeTool` (`thelook_kpi_workflow`) + `AgentTool(..., include_plugins=False)` with `0` warnings |
| `l04_1_agent_lifecycle_callbacks` | `25 min` | Yes | Emits `agent_start`/`agent_end` to Cloud Logging; Stage 5 `maintenance_mode=True` -> `0` LLM calls |
| `l04_2_tool_guardrails` | `35 min` | Yes | `DELETE` blocked in `before_tool`; email masked -> `[EMAIL_ADDRESS]` in `after_tool` (repo DLP-first rule) |
| `l04_3_model_callbacks_and_response_cache` | `25 min` | Optional | Turn 1 `"thelook sla"` cache HIT (`0` tokens); Turn 2 miss records `last_token_metrics` (`cached=0` offline) |
| `l04_4_event_actions_and_state_deltas` | `25 min` | Optional | `skip_summarization=True` halts in 1 LLM turn; atomic `state_delta` committed; Stage 5 tests `escalate=True` |
| `l04_5_metadata_first_guardrails_with_knowledge_catalog` | `35 min` | Yes | `adk_workshop.thelook_users_copy` blocked pre-SQL (`~12 ms`); `thelook_orders_copy` executes cleanly |
| `l05_1_tool_confirmation_with_resume` | `35 min` | Yes | `10.4 MB` query runs immediately; `250 MB` query pauses (`adk_request_confirmation`) and resumes on Turn 2 |
| `l05_2_long_running_bigquery_jobs` | `30 min` | Optional | Emits `long_running_tool_ids` and resumes via `FunctionResponse`; contrasts `3`-call vs. `2`-call split |
| `l05_3_parallel_tool_calling` | `25 min` | Optional | All 3 async tools execute concurrently in one turn (`elapsed_sec < 0.32s` vs. `0.36s` serial) |
| `l05_4_event_tools_pubsub_and_eventarc` | `35 min` | Yes | `pull_messages` -> `acknowledge_messages` (`pubsub_acked=True`) -> `publish_triage_decision` CloudEvent |
| `l06_1_daily_kpi_workflow` (+ `grade.py`) | `60 min` | Yes | Unites all 5 pillars; `grade.py --offline --target solution.py` = `100/100` (`exit 0`); `exercise.py` `< 100` |
| `l90_1_sequential_agent` | `15 min` | Offline | Allowlisted `SequentialAgent` `DeprecationWarning`; side-by-side diff vs. `l01_1` |
| `l90_2_parallel_agent` | `15 min` | Offline | Allowlisted `ParallelAgent` `DeprecationWarning`; highlights `run_live()` `NotImplementedError` |
| `l90_3_loop_agent` | `20 min` | Offline | Allowlisted `LoopAgent` `DeprecationWarning`; verifies `exit_loop` terminates at turn `2 < 4` |

### Live-Delivery Contingency and Cloudtop Staging Playbook

1. **Network or Quota Disruption Fallback:** If venue Wi-Fi drops or a shared training project hits Vertex AI QPM limits during live coding, instruct learners to append `--offline` to any `demo.py` or `solution.py` command. Every lesson produces deterministic `[offline]` outputs through `ScriptedLlm` v2 and `adk_lab.fakes` with zero cloud calls while exercising the exact same ADK `2.15.0` graph, callback, and resume engine.
2. **Cloudtop + VS Code Port Forwarding Check:** When demonstrating `adk web`, always run `uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate`. Print and click `http://127.0.0.1:8000` so VS Code Remote SSH auto-forwards the loopback port cleanly; never bind `0.0.0.0`.
3. **Pre-Class Dry-Run Smoke Check (Zero Cloud Spend):** Run these three local verification commands before learners arrive to confirm the workstation checkout is spotless:

```bash
# 1. Confirm all 25 lessons load via NestedAgentLoader and all offline behaviors pass
workshops/google-adk-intermediate/.venv/bin/pytest workshops/google-adk-intermediate/tests -q

# 2. Confirm all offline scripts pass with 0 FAIL and 0 TIMEOUT (warnings strictly in m90_)
python3 tools/run_workshop_scripts.py --workshop google-adk-intermediate

# 3. Confirm all 6 workshop verification gates pass strictly
python3 tools/verify_workshop.py google-adk-intermediate --strict-docs
```

## 6. Cost Bounds, Deterministic Teardown, and Verification Sign-Off

### Cohort Budget Guardrails

- **Offline delivery:** `\$0.00` (deterministic `ScriptedLlm` v2 + `adk_lab.fakes` refusing live mode).
- **Full live Google Cloud run per learner:** `<\$1.50` across all 10 live-smoke demos (`tests/live_smoke.txt`), protected by `RunConfig(max_llm_calls=12)`, BigQuery `maximum_bytes_billed >= 10_485_760` (`100 MB` default), `\$0.00` dry-run checks, 7-day GCS/BQ expiration, and `adk_lab/pricing.json` 90-day staleness checks.
- **Reference model rates (`adk_lab/pricing.json`):** `gemini-3.8-flash` (`\$0.75/\$3.75` per 1M input/output tokens), `gemini-3.5-flash-lite` (`\$0.25/\$1.50` per 1M), and Agent Compute (`\$0.085/vCPU-hr`).

### Mandatory End-of-Workshop Teardown Sign-Off

Every live cohort MUST finish with deterministic ledger teardown and confirm zero active entries before closing the room:

```bash
# 1. Tear down all ephemeral resources recorded in .adk_lab_state.json
uv run --directory workshops/google-adk-intermediate python infra/teardown.py

# 2. Verify ledger reports "active_entries": 0 with zero cloud calls
python3 workshops/google-adk-intermediate/infra/teardown.py --dry-run

# 3. Optional full Terraform teardown for temporary sandbox projects
terraform -chdir=workshops/google-adk-intermediate/infra destroy
```

### Cohort Sign-Off Checklist (Instructor Verification)

- [ ] `adk_lab.preflight` passed with masked project output and zero missing APIs before kickoff.
- [ ] `infra/bootstrap.py --apply` created `adk_workshop.thelook_orders_copy` (`INTERNAL`) and `adk_workshop.thelook_users_copy` (`RESTRICTED_PII`) with global `adk-data-sensitivity` aspects.
- [ ] Learners verified `l06_1_daily_kpi_workflow/grade.py --offline --target solution.py` (`100/100`, `exit 0`).
- [ ] `infra/teardown.py --dry-run` returned `"active_entries": 0` for every learner workstation.
- [ ] Zero `.env`, `uv.lock`, `.adk/`, `*.db`, or `.adk_lab_state.json*` files staged in git.

### Curated Live-GCP Smoke Suite (`tests/live_smoke.txt`) and Multi-Cohort Reset

When delivering live against a Google Cloud project (supplied strictly via runtime environment variables or git-ignored `.env`, never hardcoded in repository files), run the serialized 10-lesson live smoke suite before cohort day to validate end-to-end Vertex AI, BigQuery, Knowledge Catalog, Cloud DLP, Cloud Logging, Pub/Sub, and Eventarc health:

```bash
# Run all 10 curated live-GCP smoke demos serially (zero deprecated m90_ lessons)
python3 tools/verify_workshop.py google-adk-intermediate --live-gcp
```

| Live Smoke Target (`tests/live_smoke.txt`) | Live Google Cloud Service Verified | Key Guardrail Confirmed |
| :--- | :--- | :--- |
| `m01_workflow_graphs/l01_1_sequential_workflow/demo.py` | Vertex AI + BigQuery (`thelook_ecommerce`) | `maximum_bytes_billed=100_000_000` |
| `m01_workflow_graphs/l01_3_parallel_fan_out_and_join/demo.py` | Vertex AI + BigQuery (3 parallel slices) | `JoinNode` + `output_schema` |
| `m01_workflow_graphs/l01_5_loops_and_self_correction/demo.py` | Vertex AI + BigQuery `dry_run=True` | `\$0.00` dry-run byte guard + `output_key` |
| `m03_multi_agent_delegation/l03_1_llm_routing_with_transfer/demo.py` | Vertex AI + BigQuery (`transfer_to_agent`) | No mandatory cross-workshop Search datastore |
| `m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/demo.py` | Vertex AI + Cloud Logging (`log_struct`) | `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |
| `m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py` | BigQuery + Cloud DLP (`adk-thelook-pii-deid`) | SQL allowlist + DLP-before-Model-Armor repo rule |
| `m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py` | Knowledge Catalog (`adk-data-sensitivity`) + BigQuery | Blocks `thelook_users_copy`, allows `thelook_orders_copy` |
| `m05_hitl_and_async_tools/l05_1_tool_confirmation_with_resume/demo.py` | BigQuery dry-run + resumable `App` | `adk_request_confirmation` pause/resume |
| `m05_hitl_and_async_tools/l05_4_event_tools_pubsub_and_eventarc/demo.py` | Cloud Pub/Sub + Eventarc (`adk-thelook-triage-bus`) | Pull/ack + locked `TriageDecision` CloudEvent |
| `m06_capstone/l06_1_daily_kpi_workflow/demo.py` | All Stage 2 services united | Full 5-pillar Daily KPI Workflow |

Between cohorts, refresh the two copied 500-row TheLook tables in `adk_workshop` without re-running Terraform by invoking `uv run --directory workshops/google-adk-intermediate python infra/bootstrap.py --apply --skip-terraform`, and confirm zero leftover alerts on `adk-thelook-pipeline-alerts-sub`.

### Exporting Instructor Marp Slide Decks

```bash
npx @marp-team/marp-cli@latest workshops/google-adk-intermediate/slides/01_workflow_graphs_dynamic_and_resilient_execution_deck.md --pdf -o /tmp/adk_inter_deck01.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-intermediate/slides/02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md --pdf -o /tmp/adk_inter_deck02.pdf
npx @marp-team/marp-cli@latest workshops/google-adk-intermediate/slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md --pdf -o /tmp/adk_inter_deck03.pdf
```

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
