---
marp: true
theme: default
paginate: true
---

# Google ADK Intermediate — Deck 01
## Workflow Graphs, Dynamic Fan-Out, and Resilient Execution

- **Modules:** M01 (`l01_1`–`l01_5`) and M02 (`l02_1`–`l02_4`)
- **Running Scenario:** **TheLook Analyst Stage 2** (`bigquery-public-data.thelook_ecommerce`)
- **Runtime:** Python `3.12`, `uv`, `google-adk==2.15.0` on Vertex AI (live default + `--offline` CI)
- **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) (`Apache-2.0`)
- **Companion Guides:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) | [Cheatsheet 01](../cheatsheets/01_workflow_edges_routes_and_node_types.md) | [Cheatsheet 02](../cheatsheets/02_workflow_data_passing_and_state_matrix.md)

---

## Why Deterministic Graphs Beat Prompt-Only Chains (`l01_1`)

Prompt-only orchestration asks an LLM to remember step order, scan budgets, and stop conditions on every turn.

- **Failure 1 — Skipped dry runs:** An LLM forgets to estimate query scan bytes and executes a `250 MB` `CROSS JOIN`.
- **Failure 2 — Unbounded loops:** A prompt refiner repeats the same broken query until the token budget runs out.
- **Failure 3 — Unreproducible branches:** Minor wording shifts cause inconsistent routing between alert handlers.
- **ADK `2.15.0` solution:** Encode fixed control flow in `google.adk.workflow.Workflow` Python edges and reserve the LLM for bounded analytical reasoning inside nodes.

---

## ADK `2.15.0` `Workflow` Mental Model & Valid Edge Grammar

Every workflow compiles into an immutable `Graph` validated at construction time (`Graph.validate_graph()`):

| Legacy Broken Pattern | Verified ADK `2.15.0` Rule |
| :--- | :--- |
| Pluralized workflow module path (`...workflows`) | Always import singular **`google.adk.workflow`** |
| `(node_b, END)` | **`END` does not exist** — terminal nodes are inferred from zero outgoing edges; start from `START` |
| `("START", [a, b])` (Python `list`) | Static fan-out MUST use a **tuple**: `(START, (a, b), join_node)` |
| `(critic, refine, predicate)` | Use a **`RoutingMap` dict** or `Edge(from_node=..., to_node=..., route=...)` |
| `Graph(nodes=[...], edges=[...])` | Never pass `nodes=` explicitly — all nodes are inferred from `edges` and must be valid Python identifiers |

---

## Data Passing Matrix: `state` vs. `node_input` vs. `output_key` (`l01_2`)

Three orthogonal data channels keep graph nodes modular and testable:

- **`node_input`:** Direct edge payload passed from `"START"` or the immediate predecessor (`normalize_request(node_input: str, ctx: Context)`).
- **`LlmAgent(output_key="kpi_draft")`:** Persists an agent's final output into `session.state["kpi_draft"]` for downstream `{kpi_draft}` (mandatory) or `{analyst_notes?}` (optional) prompt interpolation.
- **`@node(parameter_binding="state")` (default):** Binds function arguments directly from `ctx.state` keys (`compose_region_brief(target_region, metric_window, kpi_draft)`), failing loudly if a required key is missing.
- **Scope prefixes:** session (no prefix), `user:`, `app:`, and invocation-only `temp:`.

---

## Static Fan-Out Tuples and `JoinNode` Barrier (`l01_3`)

Fan out heterogeneous TheLook KPI slices concurrently (`Workflow(max_concurrency=3)`) and synchronize cleanly at `JoinNode`:

```mermaid
flowchart LR
    S["START"] --> REV["revenue_branch<br/>output_schema=BranchKpiMetric"]
    S --> RET["returns_branch<br/>output_schema=BranchKpiMetric"]
    S --> CHAN["channel_branch<br/>output_schema=BranchKpiMetric"]
    REV --> J["JoinNode<br/>join_kpi_branches"]
    RET --> J
    CHAN --> J
    J --> SYN["synthesize_kpi_report"]
```

- **Latency impact:** `4` slices drop from `5.68 s` sequential to `2.35 s` parallel (`2.42x` critical-path speedup).
- **Persistence rule:** Always set Pydantic `output_schema` on LLM predecessors feeding a persistent `JoinNode`.

---

## Conditional Routing and Cyclic BigQuery Dry-Run Critic (`l01_4`, `l01_5`)

Deterministic Python nodes return `Event(route=...)` (stored on `event.actions.route`, NOT `event.route`) to drive `RoutingMap` transitions and bounded self-correction loops:

```python
root_agent = Workflow(
    name="thelook_sql_refinement_loop",
    edges=[
        (START, sql_drafter, dry_run_critic),
        (dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql}),
        (sql_refiner, dry_run_critic),
    ],
)
```

- **`l01_4`:** Explicit `"critical"` / `"warning"` routes plus `DEFAULT_ROUTE` catching unmapped `"normal"` status.
- **`l01_5`:** `dry_run_critic` runs BigQuery `dry_run=True` (`\$0.00` billed); `sql_refiner` MUST set `output_key="current_sql"` so Attempt 2 evaluates Draft 2 (`14.5 MB <= 50 MB`) instead of looping on Draft 1 (`250 MB`).

---

## Dynamic Nodes (`ctx.run_node`) & Bounded Parallel Workers (`l02_1`)

When item cardinality is only known at runtime (variable product categories), combine `await ctx.run_node(...)` with `@node(parallel_worker=True, max_parallel_workers=k)`:

```python
@node(parallel_worker=True, max_parallel_workers=2)
async def analyze_category_worker(node_input: str) -> dict[str, object]:
    return {"category": node_input, "status": "ok"}

@node(rerun_on_resume=True)  # Mandatory whenever calling ctx.run_node()!
async def dispatch_category_fanout(node_input: str, ctx: Context) -> Event:
    results = await ctx.run_node(analyze_category_worker, node_input=categories)
    return Event(output=results, state={"category_results": results})
```

- **Quota protection:** `k = 4` hits `84` categories/min under a `90 QPM` ceiling; unbounded `k = 16` triggers HTTP `429` throttling and lowers net throughput to `62` categories/min.
- **Item-level retries:** Retrying one failed category does not cancel healthy sibling workers.

---

## Resilience: `RetryConfig`, Timeouts, and `ReflectAndRetryToolPlugin` (`l02_2`)

Separate infrastructure failures from malformed LLM tool calls across three clean layers:

| Failure Type | ADK `2.15.0` Mechanism | Key Contract |
| :--- | :--- | :--- |
| Transient BigQuery `503` or timeout | `@node(retry_config=RetryConfig(...), timeout=5.0)` | `NodeTimeoutError` subclasses **`Exception`** so `RetryConfig` retries timeouts cleanly |
| Malformed LLM tool arguments | `App(plugins=[ReflectAndRetryToolPlugin(max_retries=2)])` | Attach ONLY on `App(plugins=[...])`, never deprecated `Runner(plugins=...)` |
| Unrecoverable corrupt payload | Deterministic `Event(route="error")` -> `degrade_to_cached_kpi` | Zero `try/except` clutter inside `agent.py` |

- **Critical Exception Trap:** `NodeInterruptedError` subclasses **`BaseException`**. Never write bare `except BaseException:` around `ctx.run_node()` or HITL pause/resume breaks.

---

## Human Input Mid-Graph: `RequestInput` and `ResumabilityConfig` (`l02_3`)

Pause a running workflow between nodes for typed operator sign-off before scanning large backfill partitions:

1. Wrap `root_agent` in `App(name=..., root_agent=root_agent, resumability_config=ResumabilityConfig(is_resumable=True))`.
2. Decorate the checkpoint node with `@node(rerun_on_resume=True)`.
3. On Turn 1 (`interrupt_id not in ctx.resume_inputs`), return `RequestInput(interrupt_id=..., message=..., response_schema=BackfillApproval)`.
4. ADK emits `FunctionCall(name="adk_request_input", id=interrupt_id)` and halts before downstream side effects execute.
5. On Turn 2, resume with `invocation_id=paused_invocation_id` and `FunctionResponse(id=interrupt_id, name="adk_request_input", response={"approved": True, "max_mb": 150})`.

---

## Testing Graphs Deterministically: `ScriptedLlm` v2 & N02 Decision (`l02_4`)

- **Deterministic offline CI:** `adk_lab.offline.ScriptedLlm` v2 routes turns by unique instruction role tags (`turns_by_agent`), reports `cached_content_token_count == 0`, and pairs with `adk_lab.fakes` (which raise an error if loaded without `--offline`).
- **Route assertions:** Always inspect `event.actions.route` and re-fetch state via `session_service.get_session()` after each isolated session test.
- **ADK Conformance (Phase 0 N02 decision):** `adk conformance test --mode replay` replays static recorded fixtures, while `adk conformance record` is WIP and `--mode live` is unimplemented in ADK `2.15.0`. Keep `pytest` + `ScriptedLlm` v2 + `adk_lab.fakes` as the primary CI regression harness.

---

## Break-It Forensics and Cost Guardrails

Every lesson in M01–M02 proves a concrete failure boundary in Stage 5 (`break_it_fn`) and bounds live spend:

- **Cost caps:** `RunConfig(max_llm_calls=12)`, BigQuery `maximum_bytes_billed=100_000_000` (minimum floor `10 MB`), and `\$0.00` dry-run checks before query execution.
- **Dual enterprise env:** Set `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`, `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, and `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` for zero deprecation warnings and private traces.
- **Break-it proofs:** `<lambda>` rejection (`l01_1`), missing state key (`l01_2`), list fan-out rejection (`l01_3`), `DEFAULT_ROUTE` list validation (`l01_4`), missing `output_key` stall (`l01_5`), missing `rerun_on_resume=True` (`l02_1`), `NodeTimeoutError` (`l02_2`), operator rejection (`l02_3`).

---

## Hands-On Lab Checkpoints and Transition to M03–M04

Before moving to Deck 02 (Multi-Agent Delegation & Guardrails), verify all nine M01–M02 lessons locally:

```bash
# Run M01 & M02 smoke demos offline
uv run --directory workshops/google-adk-intermediate python m01_workflow_graphs/l01_5_loops_and_self_correction/demo.py --offline
uv run --directory workshops/google-adk-intermediate python m02_dynamic_and_resilient_graphs/l02_3_human_input_with_request_input/demo.py --offline

# Launch ADK Web UI on loopback for interactive graph inspection
uv run --directory workshops/google-adk-intermediate adk web --host 127.0.0.1 --port 8000 workshops/google-adk-intermediate
```

- **Next deck:** [`02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md`](./02_delegation_callbacks_dlp_and_knowledge_catalog_deck.md)
- **Deep reading:** [Lecture 01](../lectures/01_workflow_graphs_and_stateful_dag_execution.md) | [Lecture 02](../lectures/02_dynamic_resilient_and_human_interruptible_graphs.md)
