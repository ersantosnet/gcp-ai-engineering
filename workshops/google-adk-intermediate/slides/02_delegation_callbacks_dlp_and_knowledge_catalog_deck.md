---
marp: true
theme: default
paginate: true
---

# Google ADK Intermediate — Deck 02
## Multi-Agent Delegation, Callbacks, Cloud DLP, and Knowledge Catalog

- **Modules:** M03 (`l03_1`–`l03_3`) and M04 (`l04_1`–`l04_5`)
- **Running Scenario:** **TheLook Analyst Stage 2** (`bigquery-public-data.thelook_ecommerce` + `adk_workshop` copies)
- **Runtime:** Python `3.12`, `uv`, `google-adk==2.15.0` on Vertex AI
- **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) (`Apache-2.0`)
- **Companion Guides:** [Cheatsheet 03](../cheatsheets/03_callbacks_return_semantics_and_guardrails.md) | [Cheatsheet 05](../cheatsheets/05_multi_agent_delegation_decision_matrix.md) | [Architectures 03–04](../architectures/README.md)

---

## Autonomous Delegation: `transfer_to_agent` (`l03_1`)

When front-door analyst requests span distinct domains (quantitative BigQuery KPIs vs. return/SLA policy docs), a coordinator delegates conversational ownership via `sub_agents=[...]`:

```mermaid
flowchart LR
    U["Analyst Question"] --> COORD["thelook_triage_coordinator"]
    COORD -->|"transfer_to_agent"| BQ["bigquery_kpi_specialist<br/>BigQuery Revenue Tool"]
    COORD -->|"transfer_to_agent"| POL["policy_search_specialist<br/>Policy Lookup / Vertex AI Search"]
```

- **Routing signal:** Mutually exclusive `description` strings determine which specialist takes over.
- **Boundary knobs:** `disallow_transfer_to_peers=True` prevents lateral specialist ping-pong; `"user"` is a reserved name; every agent instance has at most one parent.

---

## Scoped Sub-Tasks: `mode="task"` and `finish_task` (`l03_2`)

Use `mode="task"` when an isolated leaf worker must inspect a payload and return a strict Pydantic verdict (`SqlAuditReport`) back to the parent coordinator:

- **Parent tool name:** ADK `2.15.0` synthesizes `_TaskAgentTool` named **`sql_audit_worker`** (matching `worker.name` directly — with zero added task prefix!).
- **Worker completion tool:** ADK injects `FinishTaskTool` named **`finish_task`**, validating the worker's structured output against `output_schema=SqlAuditReport`.
- **Leaf-agent invariant:** Set `sub_agents=[]`, `disallow_transfer_to_parent=True`, and `disallow_transfer_to_peers=True` so ADK runs `SingleFlow` with zero transfer targets.

---

## Workflows as Tools: `NodeTool` vs. `AgentTool` (`l03_3`)

A `Workflow` subclasses `BaseNode`, **not** `BaseAgent`, so placing it in `LlmAgent(sub_agents=[wf])` raises Pydantic `ValidationError`.

```python
root_agent = LlmAgent(
    name="thelook_hybrid_orchestrator",
    model="gemini-3.8-flash",
    tools=[
        kpi_workflow,  # Auto-wrapped by ADK 2.15 into NodeTool!
        AgentTool(agent=glossary_agent, include_plugins=False),  # Zero DeprecationWarning
    ],
)
```

- **`NodeTool`:** Exposes `kpi_workflow.input_schema` (`KpiWorkflowInput`) as a typed tool while executing deterministic graph nodes internally.
- **`AgentTool(..., include_plugins=False)`:** Invokes a `BaseAgent` specialist as a stateless tool without triggering ADK `2.15.0`'s internal `Runner(plugins=...)` deprecation warning.

---

## Five-Pattern Coordination Decision Matrix

| Pattern | Control Owner | History Scope | Est. USD / 1K (`gemini-3.8-flash`) | Best Fit |
| :--- | :--- | :--- | :---: | :--- |
| **`Workflow` DAG** | Python edges | Explicit `ctx.state` | `\$2.40` | Fixed KPI pipelines & dry-run loops |
| **`NodeTool`** (`tools=[wf]`) | LLM calls graph | Scoped `input_schema` | `\$4.43` | Analyst invoking fixed workflow on demand |
| **`AgentTool`** | Parent LLM | Isolated child call | `~\$5.10` | Stateless specialist lookup (glossary) |
| **`mode="task"`** | Parent LLM (`finish_task`) | `SingleFlow` leaf | `\$6.08` | Audited SQL verdict with strict JSON schema |
| **`transfer_to_agent`** | Specialist owns turn | Full shared history | `\$8.59` | Front-door conversational domain triage |

---

## The Eight `LlmAgent` Callbacks and Short-Circuit Semantics (`l04_1`)

Callbacks enforce deterministic code policies before and after agent turns, model requests, and tool executions:

| Hook Pair | Return `None` | Return Non-`None` (Short-Circuit) |
| :--- | :--- | :--- |
| `before_agent` / `after_agent` | Proceed normally | Return `types.Content` to skip or override agent output |
| `before_model` / `after_model` | Call / keep Gemini response | Return `LlmResponse` to bypass LLM (local cache / prompt cap) |
| `before_tool` / `after_tool` | Execute / keep tool result | Return `dict` to block tool call or replace with DLP-masked payload |
| `on_model_error` / `on_tool_error` | Propagate exception | Return fallback `LlmResponse` or structured error `dict` |

- Lists of callbacks execute left to right and stop at the first non-`None` short-circuit return.

---

## Structured Audit Trails in Cloud Logging & Trace Privacy (`l04_1`)

- **Lifecycle hooks:** `on_before_agent` checks `state["maintenance_mode"]` (short-circuiting with `0` LLM calls when enabled) and stores `turn_start_time`; `on_after_agent` records `last_run_duration_sec` and increments `lifecycle_log_count`.
- **Cloud Logging sink:** Emits sanitized structured JSON via `logging.Client().logger("adk_thelook_lifecycle").log_struct(payload, severity=...)`.
- **Trace privacy rule:** Keep `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.env` so raw prompts and BigQuery rows never enter Cloud Trace spans by default.
- **Least privilege:** Runtime service account `adk-intermediate-rt` holds `roles/logging.logWriter` with zero exported JSON keys.

---

## Tool Guardrails: SQL Allowlist and Cloud DLP (`l04_2`)

Prompt rules cannot enforce security. Layer deterministic `before_tool_callback` and `after_tool_callback` guards around BigQuery execution:

1. **`before_tool_callback` (`~3 ms`):** Rejects forbidden verbs (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `TRUNCATE`, `MERGE`, `ALTER`, `CREATE`) and non-allowlisted datasets before BigQuery runs.
2. **`after_tool_callback` (`~75 ms`):** Invokes Cloud DLP template `adk-thelook-pii-deid` (`replace_with_info_type_config = true`) to redact `ops-lead@thelook-example.com` -> `[EMAIL_ADDRESS]` before LLM synthesis.
3. **Repository Architecture Rule (DLP-Before-Model-Armor):** This repository mandates running **Cloud DLP de-identification BEFORE Model Armor screening or LLM synthesis** so raw PII never reaches downstream safety classifiers or logs. This ordering is a repository engineering standard, not a Model Armor API requirement.

---

## Model Callbacks & Local Response Cache vs. Vertex Context Caching (`l04_3`)

`before_model_callback` intercepts requests before any Vertex AI token is billed:

- **Prompt cap:** Blocks inputs exceeding `MAX_PROMPT_CHARS = 2000` locally (`prompt_blocked = True`).
- **Local response cache:** Exact matches (`"thelook sla"`, `"health check"`) return `LlmResponse` with `0` billed tokens (`local_cache_hits += 1`). At a `60%` hit rate, spend drops from `\$3.90` to `\$1.56` per 1,000 requests.
- **Do not confuse the two caches:**
  - **Local `before_model_callback` cache (`l04_3`):** Client-side full-answer short-circuit (`0` tokens) for deterministic FAQs.
  - **Vertex AI Context Caching (Advanced `l03_1`):** Server-side KV-cache prefix reuse (`90%` input token discount) for large shared prompts and catalogs.

---

## `EventActions`: `skip_summarization`, `state_delta`, and `escalate` (`l04_4`)

Tools steer runtime transitions atomically via `tool_context.actions`:

- **`skip_summarization = True`:** Terminates the turn immediately after `FunctionResponse` (1 LLM turn total), returning raw JSON KPI snapshots without paying for a second synthesis call.
  - *Testing catch:* `extract_final_text()` returns `""` on a skipped turn because no final model text event was produced; assert `event.actions.skip_summarization is True` and `state_delta`.
- **`state_delta`:** Mutating `tool_context.state[k] = v` writes atomic `event.actions.state_delta` deltas committed by `SessionService`.
- **`escalate = True`:** Exits legacy `LoopAgent` (`exit_loop`), but is **ignored inside ADK `2.15.0` `Workflow` graphs** (always use `Event(route=...)` in graphs).

---

## Metadata-First Guardrails with Knowledge Catalog (`l04_5`)

Why do we copy two small TheLook tables into `adk_workshop` during `infra/bootstrap.py`? Public datasets (`bigquery-public-data.thelook_ecommerce`) cannot hold project-owned Knowledge Catalog aspects.

```mermaid
sequenceDiagram
    participant Agent as before_tool_callback
    participant KC as Knowledge Catalog (global aspect)
    participant BQ as BigQuery (adk_workshop)

    Agent->>KC: get_entry(adk_workshop.thelook_users_copy, view=ALL)
    KC-->>Agent: adk-data-sensitivity: RESTRICTED_PII
    Note over Agent: Blocked in ~12 ms with 0 BigQuery bytes scanned
    Agent->>KC: get_entry(adk_workshop.thelook_orders_copy, view=ALL)
    KC-->>Agent: adk-data-sensitivity: INTERNAL
    Agent->>BQ: SELECT * FROM adk_workshop.thelook_orders_copy LIMIT 5
```

- **Global aspect type:** Provision `adk-data-sensitivity` at `location = "global"` so it attaches cleanly to multi-region `US` BigQuery entries.

---

## Break-It Forensics, IAM Least Privilege, and Checkpoints

| Service (`infra/main.tf`) | Least-Privilege Runtime Role | Break-It Proof |
| :--- | :--- | :--- |
| Cloud Logging | `roles/logging.logWriter` | `maintenance_mode=True` short-circuits with `0` LLM calls (`l04_1`) |
| Cloud DLP (`adk-thelook-pii-deid`) | `roles/dlp.user` | `DROP TABLE` blocked; email masked to `[EMAIL_ADDRESS]` (`l04_2`) |
| Knowledge Catalog (`adk-data-sensitivity`) | `roles/dataplex.metadataReader` | `thelook_users_copy` blocked pre-SQL; `thelook_orders_copy` allowed (`l04_5`) |

```bash
uv run --directory workshops/google-adk-intermediate python m03_multi_agent_delegation/l03_2_task_mode_delegation/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_2_tool_guardrails/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m04_callbacks_and_guardrails/l04_5_metadata_first_guardrails_with_knowledge_catalog/demo.py --offline
```

- **Next deck:** [`03_hitl_async_events_capstone_and_legacy_migration_deck.md`](./03_hitl_async_events_capstone_and_legacy_migration_deck.md)
