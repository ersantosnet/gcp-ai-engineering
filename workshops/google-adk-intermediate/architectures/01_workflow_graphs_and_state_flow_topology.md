# Architecture 01: Workflow Graphs and Stateful DAG Execution (`m01_workflow_graphs`)

Architecture Decision Record (ADR) for Module 01 (`l01_1`–`l01_5`), covering ADK `2.15.0` static DAG compilation, `START` to inferred terminal nodes, multi-channel state passing, tuple fan-out into `JoinNode`, conditional `RoutingMap` branching, and cyclic BigQuery dry-run SQL self-correction.

- **Module covered:** `m01_workflow_graphs/` (`l01_1`–`l01_5`)
- **Companion material:** [Lecture 01](../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Cheatsheet 01](../cheatsheets/01_workflow_edges_routes_and_node_types.md) | [Cheatsheet 02](../cheatsheets/02_workflow_data_passing_and_state_matrix.md) | [Architectures Index](./README.md)

## 1. Context and Scope

Prompt-only chains rely on an LLM to remember step ordering, parallel fan-out coordination, and exit criteria. In Stage 2 of the **TheLook analyst** scenario, an unguarded prompt chain can skip BigQuery dry-run checks, execute unbounded `CROSS JOIN` scans exceeding `250 MB`, or stall in an infinite rewrite loop.

Module 01 replaces prompt-driven control flow with `google.adk.workflow.Workflow`:

- **Deterministic structure:** Python edge declarations compile into an immutable `Graph` validated at construction time (`Graph.validate_graph()`).
- **Explicit data boundaries:** Nodes exchange data through `node_input`, `ctx.state` (`@node(parameter_binding="state")`), `LlmAgent(output_key=...)`, and `JoinNode` dictionaries.
- **Cost-bounded loops:** Cyclic SQL refinement routes on deterministic BigQuery `dry_run=True` byte estimates (`\$0.00` billed) with a hard iteration cap in session state.

## 2. System Topology

The flowchart below shows the four Module 01 graph topologies executing inside `Workflow` over `bigquery-public-data.thelook_ecommerce`.

```mermaid
flowchart LR
    START_N["START Entry<br/>User Prompt"] --> NORM["normalize_request<br/>(node_input -> ctx.state)"]

    subgraph FANOUT["Static Tuple Fan-Out (max_concurrency=3)"]
        REV["revenue_branch<br/>output_schema=BranchKpiMetric"]
        RET["returns_branch<br/>output_schema=BranchKpiMetric"]
        CHAN["channel_branch<br/>output_schema=BranchKpiMetric"]
    end

    NORM --> REV
    NORM --> RET
    NORM --> CHAN
    REV --> JOIN["JoinNode Barrier<br/>join_kpi_branches"]
    RET --> JOIN
    CHAN --> JOIN
    JOIN --> ROUTE["classify_kpi_anomaly<br/>Event(route=severity)"]

    ROUTE -->|"route='critical'"| CRIT["critical_pager_agent"]
    ROUTE -->|"route='warning'"| WARN["warning_digest_agent"]
    ROUTE -->|"DEFAULT_ROUTE"| STEADY["steady_state_agent"]

    subgraph CYCLE["Cyclic SQL Critic (l01_5)"]
        DRAFT["sql_drafter<br/>output_key='current_sql'"] --> DRY["dry_run_critic<br/>BigQuery dry_run=True"]
        DRY -->|"route='revise'"| REF["sql_refiner<br/>output_key='current_sql'"]
        REF --> DRY
        DRY -->|"route='approved'"| PUB["publish_approved_sql"]
    end
```

## 3. Runtime Sequence (Cyclic BigQuery Dry-Run Refinement)

The sequence diagram traces `l01_5_loops_and_self_correction` across a two-iteration loop where Draft 1 (`CROSS JOIN`, `250 MB`) routes `"revise"` and Draft 2 (`JOIN` + `LIMIT`, `14.5 MB`) routes `"approved"`.

```mermaid
sequenceDiagram
    participant Runner as InMemoryRunner
    participant Graph as Workflow Engine
    participant Draft as sql_drafter
    participant Critic as dry_run_critic
    participant BQ as BigQuery Dry-Run API
    participant Ref as sql_refiner
    participant Pub as publish_approved_sql

    Runner->>Graph: run_async(prompt)
    Graph->>Draft: execute START -> sql_drafter
    Draft-->>Graph: state['current_sql'] = CROSS JOIN draft
    Graph->>Critic: inspect state['current_sql'] (attempt 1)
    Critic->>BQ: query(sql, dry_run=True)
    BQ-->>Critic: total_bytes_processed = 250 MB ($0.00 billed)
    Critic-->>Graph: Event(route='revise', state={'critic_feedback': 'exceeds 50 MB'})
    Graph->>Ref: execute route='revise'
    Ref-->>Graph: state['current_sql'] = explicit JOIN + LIMIT
    Graph->>Critic: inspect updated state['current_sql'] (attempt 2)
    Critic->>BQ: query(sql, dry_run=True)
    BQ-->>Critic: total_bytes_processed = 14.5 MB ($0.00 billed)
    Critic-->>Graph: Event(route='approved', state={'critic_feedback': 'PASS'})
    Graph->>Pub: execute terminal node
    Pub-->>Runner: final Event(output=approved_sql)
```

## 4. Control-Plane, Data-Plane, and IAM Mapping

| Layer | Component | Responsibility | Minimum IAM Role (`infra/main.tf`) |
| :--- | :--- | :--- | :--- |
| **Control Plane** | `Graph.validate_graph()` & `NodeRunner` | Validates Python-identifier node names, infers terminal nodes (no `END`), enforces tuple fan-out and `RoutingMap` edge rules | Local Python runtime (no IAM) |
| **Control Plane** | `SessionService` (`ctx.state`) | Persists `target_region`, `current_sql`, `loop_attempts`, and branch `output_key` values across node hops | Local in-memory or DB session store |
| **Data Plane** | Vertex AI Gemini (`gemini-3.8-flash`) | Synthesizes KPI summaries (`l01_1`, `l01_3`), drafts/refines SQL (`l01_5`), formats severity briefings (`l01_4`) | `roles/aiplatform.user` |
| **Data Plane** | BigQuery (`bigquery-public-data.thelook_ecommerce`) | Executes read-only analytical queries (`maximum_bytes_billed=100_000_000`) and zero-cost `dry_run=True` byte checks | `roles/bigquery.jobUser` |

## 5. Architectural Trade-Offs and Anti-Patterns

| Decision | Chosen Pattern (ADK `2.15.0`) | Rejected Anti-Pattern | Rationale |
| :--- | :--- | :--- | :--- |
| **Static parallel fan-out** | Tuple syntax `(START, (a, b, c), join_node)` with `max_concurrency=3` | Python list `(START, [a, b, c])` or deprecated `ParallelAgent` | `ChainElement` enforces tuples at graph parse time; `JoinNode` gives explicit predecessor-keyed barrier aggregation. |
| **Persistent fan-in joins** | Define Pydantic `output_schema` on every LLM predecessor feeding `JoinNode` | Unstructured prose outputs feeding a database-backed join | `_rehydration_utils` requires `output_schema` to deserialize structured JSON cleanly on resume. |
| **Loop state mutation** | Both `sql_drafter` and `sql_refiner` write `output_key="current_sql"` | Omitting `output_key` on `sql_refiner` | Omitting `output_key` leaves Draft 1 frozen in state so the critic repeats the same failure until `max_attempts`. |
| **Conditional routing** | `RoutingMap` dict with `DEFAULT_ROUTE` and `Event(route=...)` | 3-tuple `(critic, refiner, predicate)` or bare `event.route` read | 3-tuples parse as sequential chains, and `Event` stores route on `event.actions.route`. |

## 6. Verification and Break-It Contract

Each Module 01 lesson verifies both happy paths and structural guardrails via `demo.py --offline` (using `ScriptedLlm` v2 `turns_by_agent` and `FakeBigQueryClient`) and `tests/test_offline_behaviors.py`:

1. **`l01_1`:** Stage 5 confirms non-identifier `<lambda>` nodes raise `WorkflowConfigurationError` / `ValueError` and `END` does not exist on `google.adk.workflow`.
2. **`l01_2`:** Stage 5 confirms `@node(parameter_binding="state")` fails loudly on missing required state keys, contrasting with `{key?}` optional prompt placeholders.
3. **`l01_3`:** Verifies `JoinNode` emits a 3-key dict (`{"revenue_branch", "returns_branch", "channel_branch"}`) and Stage 5 confirms list fan-out fails validation.
4. **`l01_4`:** Verifies explicit `"critical"` routing plus unmapped `"normal"` fallback to `DEFAULT_ROUTE`, and Stage 5 proves mixing `DEFAULT_ROUTE` in a route list fails `GraphValidationError`.
5. **`l01_5`:** Verifies `"revise"` -> `"approved"` in 2 attempts (`loop_attempts == 2`), and Stage 5 demonstrates the legacy missing-`output_key` stall hitting `max_attempts == 3`.

## 7. State Schema Contract and Performance Sizing Boundaries

Module 01 separates transient edge payloads (`node_input`) from durable session keys (`ctx.state`) so each lesson remains inspectable via `session_service.get_session()` after execution completes.

| Lesson | Primary State Keys Written | Concurrency / Loop Cap | Latency & Cost Characteristics |
| :--- | :--- | :--- | :--- |
| `l01_1_sequential_workflow` | `top_categories_rows`, `kpi_extract`, `kpi_brief` | Sequential (`1` branch) | `1` BigQuery read (`<= 100 MB` cap) + `1` `gemini-3.8-flash` call (`<\$0.005`) |
| `l01_2_data_passing_and_state` | `target_region`, `metric_window`, `kpi_draft`, `final_brief` | Sequential (`3` nodes) | Zero extra queries; proves `node_input`, `output_key`, and `parameter_binding="state"` |
| `l01_3_parallel_fan_out_and_join` | `revenue_metric`, `returns_metric`, `channel_metric` | `Workflow(max_concurrency=3)` | Wall-clock time scales as `max(t_i) + t_join + t_synth` (`~2.4x` faster than serial) |
| `l01_4_conditional_routing` | `anomaly_severity`, routed specialist response | Single selected branch | Avoids running non-selected specialist prompts (`0` wasted LLM tokens on untaken paths) |
| `l01_5_loops_and_self_correction` | `current_sql`, `estimated_bytes`, `loop_attempts`, `critic_feedback` | `max_attempts = 3` hard cap | Dry-run critic bills `\$0.00` per check; blocks `250 MB` cross-joins before execution |

### Production Scaling Considerations

- **Bounded fan-out width:** Static tuple fan-out is best kept between `2` and `6` heterogeneous domain branches (`revenue`, `returns`, `channels`). When branch cardinality varies with input data or exceeds `6` homogeneous slices, switch to Module 02's `@node(parallel_worker=True, max_parallel_workers=k)` map pattern.
- **Join memory footprint:** Because `JoinNode` aggregates predecessor outputs into a single Python dict `{predecessor_name: latest_output}`, store compact Pydantic summaries (`BranchKpiMetric`) rather than full multi-megabyte row dumps in branch outputs; write raw rows to Cloud Storage or BigQuery temporary tables when payloads grow large.
- **Session rewind safety:** When debugging a cyclic loop that mutated state keys across three iterations, consult `SessionService` rewind semantics (`https://adk.dev/sessions/session/rewind/`) rather than mutating cached `Session` objects in place.

### Graph Verification Commands (Live Default vs. Offline CI)

Validate all five Module 01 graphs locally in deterministic offline mode before running the curated live smoke targets (`l01_1`, `l01_3`, `l01_5`) against BigQuery and Vertex AI:

```bash
# Run Module 01 lessons deterministically offline (zero cloud billing)
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_1_sequential_workflow/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_3_parallel_fan_out_and_join/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_5_loops_and_self_correction/demo.py --offline

# Inspect graphs visually via ADK Web UI (loopback binding for Cloudtop port forwarding)
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

**Design invariants enforced across all five Module 01 lessons:**

- Zero `END` sentinels and zero explicit `nodes=` arguments in `Workflow` definitions.
- Every LLM branch feeding a persistent `JoinNode` declares a Pydantic `output_schema` (`BranchKpiMetric`).
- Every cyclic refinement agent re-writes the shared `output_key` (`"current_sql"`) so the BigQuery dry-run critic evaluates the updated draft rather than looping on Draft 1.

## Official Documentation

- [ADK Workflow Graphs Overview](https://adk.dev/graphs/)
- [Graph Data Handling Guide](https://adk.dev/graphs/data-handling/)
- [Graph Routing and Branching](https://adk.dev/graphs/routes/)
- [Workflow Orchestration Patterns](https://adk.dev/workflows/patterns/)
- [BigQuery Cost Best Practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
