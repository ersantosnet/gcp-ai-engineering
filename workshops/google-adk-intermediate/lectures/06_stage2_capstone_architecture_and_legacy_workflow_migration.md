# Lecture 06: Stage 2 Capstone Architecture and Legacy Workflow Migration

- **Module Alignment:** `m06_capstone/` and `m90_appendix_legacy_agent_migration/`
- **Lessons Covered:** `l06_1_daily_kpi_workflow` (+ `grade.py`), `l90_1_sequential_agent`, `l90_2_parallel_agent`, `l90_3_loop_agent`
- **Google Cloud Services:** Vertex AI (`gemini-3.8-flash`), BigQuery (`adk_workshop.thelook_orders_copy` & `thelook_users_copy`), Knowledge Catalog (`adk-data-sensitivity`), Sensitive Data Protection / Cloud DLP (`adk-thelook-pii-deid`), Cloud Logging (`adk_thelook_lifecycle`)
- **Companion Navigation:** [Workshop Home](../README.md) | [Architecture 06](../architectures/06_daily_kpi_capstone_and_legacy_migration_topology.md) | [Cheatsheet 06](../cheatsheets/06_legacy_workflow_agents_to_graph_migration.md) | [Deck 03](../slides/03_hitl_async_events_capstone_and_legacy_migration_deck.md)

> [!IMPORTANT]
> **Repository Architecture Rule (DLP-Before-Model-Armor):** In the Stage 2 capstone (`l06_1_daily_kpi_workflow`), **Cloud DLP PII redaction executes inside `after_tool_callback` BEFORE downstream Model Armor screening or LLM synthesis**, ensuring raw PII is replaced with `[INFO_TYPE]` tags prior to classification or audit logging. This ordering is a **repository engineering standard**, not a vendor requirement of the Model Armor API.

## 1. Engineering Problem & Production Stakes

Individual patterns — a workflow graph here, a DLP callback there, a HITL confirmation in isolation — only prove production readiness when they compose cleanly inside a single deployable workflow without breaking readability, deprecation rules, or cleanup guarantees. At the same time, enterprise engineering teams upgrading existing ADK `1.x` repositories cannot rewrite everything overnight; they must understand exactly how deprecated `SequentialAgent`, `ParallelAgent`, and `LoopAgent` codebases fail on ADK `2.15.0` and migrate them safely without introducing silent behavior regressions.

Module 06 (`l06_1_daily_kpi_workflow`) and Appendix `m90_` (`l90_1`–`l90_3`) tackle both sides of that production reality:

1. **Composing all five Stage 2 pillars into one cohesive capstone (`l06_1`):** TheLook's daily executive KPI workflow must initialize run scope deterministically (`@node`), block restricted PII tables via Knowledge Catalog before BigQuery executes, reject mutating SQL verbs, redact embedded contact PII with Cloud DLP before model synthesis, pause on `publish_daily_kpi_brief` until an operator approves via `adk_request_confirmation`, log sanitized `agent_start`/`agent_end` telemetry to Cloud Logging, and leave zero orphaned resources in `adk_lab.ledger` — all inside an `agent.py` strictly under `150` logical lines with zero `try/except` blocks and zero offline imports.
2. **Grading architectural compliance automatically (`grade.py`):** Manual visual inspection misses regressions such as an unguarded `DELETE` path, a forgotten `ResumabilityConfig`, or unmasked email strings. An automated 100-point rubric (`R1`–`R5`, `20` points each) verifies both `solution.py` (`100/100`, `exit 0`) and uncompleted `exercise.py` (`< 100`, `exit 1`).
3. **Auditing and retiring legacy `1.x` workflow agents (`m90_`):** Real teams migrating from ADK `1.x` run into three concrete landmines: `ParallelAgent` and `LoopAgent` raising `NotImplementedError` under `run_live()`, `LoopAgent` silently burning all `max_iterations` whenever `tools=[exit_loop]` was omitted, and `Workflow` failing Pydantic validation when dropped straight into `LlmAgent(sub_agents=[...])`.

## 2. Core Mental Model & First Principles

### The Five-Pillar Stage 2 Capstone Composition Model

The Stage 2 capstone (`l06_1_daily_kpi_workflow`) unites Modules 01–05 without layering unnecessary abstractions:

1. **Deterministic Outer Graph (`Workflow`):** Three clean stages — `START -> prepare_kpi_scope -> kpi_analyst_node -> compile_executive_brief` — set initial `kpi_window="last_7_days"`, run the governed analyst node, and stamp `workflow_stage="completed"` only after Turn 2 HITL approval finishes.
2. **Pre-SQL Metadata + Lexical Fence (`before_tool_callback`):** On every `run_governed_kpi_query(table_fqn, sql)` call, the callback inspects Knowledge Catalog `adk-data-sensitivity` first (`thelook_users_copy` -> blocked in `~14 ms`) and validates read-only SQL verbs second (`DELETE`/`DROP` -> blocked in `~3 ms`).
3. **Post-SQL PII Redaction (`after_tool_callback`):** On allowed `thelook_orders_copy` rows, Cloud DLP (`adk-thelook-pii-deid`) masks PII infoTypes (`[EMAIL_ADDRESS]`) before the result enters Gemini synthesis or Stage 3 Model Armor screening (**repository DLP-first rule**).
4. **Resumable Publish Gate (`ResumabilityConfig` + `require_confirmation=True`):** Wrapping the workflow in `App(name="l06_1_daily_kpi_workflow", root_agent=root_agent, resumability_config=ResumabilityConfig(is_resumable=True))` ensures `publish_daily_kpi_brief` never executes on Turn 1; Turn 2 `FunctionResponse(id=confirm_call_id, name="adk_request_confirmation", response={"confirmed": True})` unlocks publication and lets `compile_executive_brief` finalize state.
5. **Lifecycle Telemetry & Clean Ledger (`before/after_agent_callback` + `adk_lab.ledger`):** Emits masked `agent_start`/`agent_end` JSON logs to Cloud Logging with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and leaves `active_entries == 0` after teardown.

### Why ADK `2.15.0` Deprecated `SequentialAgent`, `ParallelAgent`, and `LoopAgent`

Legacy 1.x workflow agents subclassed `BaseAgent`, which locked orchestration to static `sub_agents` lists with no native routing maps, no bounded dynamic map workers, no typed `RequestInput` checkpoints, and broken `run_live()` streaming on `ParallelAgent` and `LoopAgent`. ADK `2.15.0`'s `google.adk.workflow.Workflow` (`BaseNode`) unifies sequential chains, tuple fan-out + `JoinNode`, conditional `RoutingMap`, cyclic loops, dynamic `ctx.run_node()`, and mid-graph resumption in one validated graph engine.

## 3. Intuition & One Worked Example

A frequent objection to layered governance is that *"callbacks, catalog checks, DLP, and logging will slow down the agent and double the bill."* Measuring the Stage 2 capstone profile refutes that assumption directly.

### Operational Math: Capstone Governance Overhead vs. Value

Using the Stage 2 reference profile (`l06_1_daily_kpi_workflow` on `gemini-3.8-flash` priced at `\$0.75/1M` input and `\$3.75/1M` output tokens in `adk_lab/pricing.json`), let $T_{\text{core}} = 1,480 + 160 = 1,640\text{ ms}$ be core KPI query/synthesis + HITL resume time and $T_{\text{gov}} = 95 + 14 + 72 + 24 = 205\text{ ms}$ be all four governance layers combined (dry-run check, Knowledge Catalog aspect check, Cloud DLP redaction, and Cloud Logging):

$$\text{Governance Latency Share} = \frac{T_{\text{gov}}}{T_{\text{core}} + T_{\text{gov}}} = \frac{205}{1845} \approx 0.111$$

In USD terms, the four governance layers represent **`5.0%`** of total per-run cost (`0.0%` dry-run + `0.2%` catalog + `4.3%` DLP + `0.5%` logging), while eliminating catastrophic `250 MB` cross-joins, unauthorized `thelook_users_copy` scans, raw PII exposure, and unapproved executive broadcasts.

```python
stages_ms = {"dry_run": 95, "catalog": 14, "kpi_fanout": 1480, "dlp": 72, "hitl": 160, "logging": 24}
gov_ms = stages_ms["dry_run"] + stages_ms["catalog"] + stages_ms["dlp"] + stages_ms["logging"]
total_ms = sum(stages_ms.values())
print(f"total={total_ms}ms, gov={gov_ms}ms ({gov_ms / total_ms:.1%}), gov_cost_share=5.0%")
```

### Concrete Stage 2 Capstone Grading Breakdown (`grade.py`)

Every learner submission (`exercise.py` or `solution.py`) is scored automatically out of `100` points across five `20`-point pillars:

| Rubric Pillar | Weight | Deterministic Offline Checks Executed by `grade.py` | Pass Criteria |
| :--- | :---: | :--- | :--- |
| **R1: Graph & Budget** | `20` pts | `isinstance(root_agent, Workflow)`, `ResumabilityConfig(is_resumable=True)`, `<= 150` logical lines, `0` `try/except`, `0` legacy `SequentialAgent`/`ParallelAgent`/`LoopAgent` | All structural assertions hold |
| **R2: Knowledge Catalog** | `20` pts | Calls target guardrail with `adk_workshop.thelook_users_copy` (`RESTRICTED_PII` -> blocked) and `adk_workshop.thelook_orders_copy` (`INTERNAL` -> allowed) | Exact block + allow parity |
| **R3: SQL + Cloud DLP** | `20` pts | Blocks `DELETE FROM adk_workshop.thelook_orders_copy`; verifies `after_tool_callback` masks `ops@thelook-example.com` -> `[EMAIL_ADDRESS]` (repo DLP-first rule) | Zero raw email survives |
| **R4: HITL Pause/Resume** | `20` pts | Turn 1 emits `adk_request_confirmation` with `publish_daily_kpi_brief` unexecuted; Turn 2 `confirmed=True` completes publication | Two-turn pause + resume verified |
| **R5: Logging & Cleanup** | `20` pts | Verifies structured `agent_start`/`agent_end` entries, `last_run_duration_sec` recorded in state, and `adk_lab.ledger.list_resources(..., active_only=True) == []` | Full audit + zero active ledger entries |

For deeper context on scaling ADK systems on Google Cloud and multi-agent migration design, consult [`../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb`](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) and [`../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb`](../../../learning/16-agents-and-tool-use/04_multi_agent_patterns.ipynb).

## 4. ADK `2.15.0` Internals & Source Contract

### Verified `1.x` -> `2.15.0` Behavioral Deltas (`m90_` Appendix)

Every legacy migration fact below was verified directly on installed `google-adk==2.15.0`:

| Legacy Class (`google.adk.agents`) | Verified ADK `2.15.0` Runtime Behavior | Exact `Workflow` Replacement |
| :--- | :--- | :--- |
| **`SequentialAgent`** (`l90_1`) | Emits `DeprecationWarning` referencing caller line (`l90_1_sequential_agent/agent.py`); static `sub_agents` order only | `Workflow(name=..., edges=[(START, category_agent, brief_agent)])` (`l01_1`) |
| **`ParallelAgent`** (`l90_2`) | Emits `DeprecationWarning`; **`run_live()` raises `NotImplementedError`**; branches write loosely to shared state keys without typed barrier | `Workflow(max_concurrency=3, edges=[(START, (rev, ret), JoinNode(...), merger)])` with `output_schema` (`l01_3`) |
| **`LoopAgent`** (`l90_3`) | Emits `DeprecationWarning`; **`run_live()` raises `NotImplementedError`**; exits early **ONLY** when a tool sets `tool_context.actions.escalate = True` (via `from google.adk.tools import exit_loop`). Omitting `exit_loop` burns all `max_iterations`! | Cyclic `Workflow` emitting `Event(route="revise")` / `Event(route="approved")` with shared `output_key` (`l01_5`); remember `escalate` is **ignored** inside `Workflow` |

### Gate 6 Deprecation Exclusivity Contract (`tools/verify_workshop.py`)

`workshops/google-adk-intermediate/` enforces an exact deprecation boundary via `GOLD_INTERMEDIATE_DEPR_PATHS` (`tools/verify_workshop.py`) and `tests/test_deprecations_and_stubs.py`:

- **All 22 core lessons (`m01`–`m06`):** MUST emit **0** `DeprecationWarning`s under `-W default::DeprecationWarning`. This proves zero accidental uses of legacy workflow agents, deprecated `google.adk.tools.bigquery`, deprecated `Runner(plugins=...)`, `AgentTool(include_plugins=True)`, or missing `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`.
- **All 3 appendix lessons (`m90_appendix_legacy_agent_migration/{l90_1_sequential_agent,l90_2_parallel_agent,l90_3_loop_agent}`):** Instantiate their deprecated class at module scope in `agent.py` so the deprecation warning is allowlisted, verified, and juxtaposed against modern `Workflow` replacements (`<!-- adk-diff-base: ... -->` side-by-side diffs).

## 5. Google Cloud Reference Architecture & Dataflow

The diagram below shows both the end-to-end Stage 2 Capstone (`l06_1_daily_kpi_workflow`) and the `1.x` -> `2.15.0` migration paths documented in `m90_`.

```mermaid
flowchart TB
    subgraph CAP["Stage 2 Capstone: l06_1_daily_kpi_workflow (<= 150 lines)"]
        S["START"] --> PREP["prepare_kpi_scope<br/>@node: kpi_window='last_7_days'"]
        PREP --> AN["kpi_analyst_node (LlmAgent)<br/>before/after_agent -> Cloud Logging"]
        AN -->|"before_tool"| GUARD["Knowledge Catalog + Read-Only SQL<br/>Blocks thelook_users_copy & DELETE"]
        GUARD -->|"Allowed: thelook_orders_copy"| BQ["BigQuery Query"]
        BQ -->|"after_tool (Repo DLP-First)"| DLP["Cloud DLP adk-thelook-pii-deid<br/>[EMAIL_ADDRESS]"]
        DLP --> AN
        AN -->|"publish_daily_kpi_brief<br/>require_confirmation=True"| HITL["ResumabilityConfig Pause<br/>adk_request_confirmation"]
        HITL -->|"Turn 2 confirmed=True"| COMP["compile_executive_brief<br/>workflow_stage='completed'"]
    end

    subgraph LEG["m90_ Legacy Appendix -> Modern M01 Graphs"]
        SEQ_L["l90_1 SequentialAgent"] -.->|"Migrate"| SEQ_M["l01_1 Workflow Chain"]
        PAR_L["l90_2 ParallelAgent"] -.->|"Migrate"| PAR_M["l01_3 Tuple Fan-Out + JoinNode"]
        LOOP_L["l90_3 LoopAgent + exit_loop"] -.->|"Migrate"| LOOP_M["l01_5 Cyclic Workflow + Event(route)"]
    end
```

### Empirical Capstone Stage Profile & `1.x` Feature Parity Heatmap

The dual-panel chart below (`assets/generate_charts.py`) plots Stage 2 Capstone latency and cost share across all six execution stages (left) beside a feature-parity heatmap comparing `SequentialAgent`, `ParallelAgent`, `LoopAgent`, and ADK `2.15.0` `Workflow` (right):

![Module 06 Stage 2 Capstone KPI Workflow Profile and 1.x Migration Matrix](../assets/06_stage2_capstone_kpi_workflow_profile_and_migration.png)

### Infrastructure and Cleanup Alignment (`infra/main.tf` + `infra/teardown.py`)

Running the live capstone uses every core resource provisioned by `infra/bootstrap.py --apply`: copied tables `adk_workshop.thelook_orders_copy` (`INTERNAL`) and `adk_workshop.thelook_users_copy` (`RESTRICTED_PII`), global aspect type `adk-data-sensitivity`, Cloud DLP template `adk-thelook-pii-deid`, and Cloud Logging `adk_thelook_lifecycle`. Running `infra/teardown.py` followed by `infra/teardown.py --dry-run` verifies `active_entries == 0` across all ten `adk_lab.teardown` categories.

## 6. Annotated Production Code Walkthrough

### Snippet A: Stage 2 Capstone Composition (`l06_1_daily_kpi_workflow/agent.py`)

Notice how `agent.py` stays well under the `150`-line capstone simplicity budget with zero `try/except`, zero offline tokens, and full `NestedAgentLoader` compatibility:

```python
import os
import re
import time
from collections.abc import Mapping
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools import FunctionTool
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.adk.workflow import START, Workflow, node

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
APPROVED_LEVELS = frozenset({"PUBLIC", "INTERNAL"})
FORBIDDEN_SQL_RE = re.compile(
    r"\b(insert|update|delete|drop|truncate|merge|alter|create)\b", re.IGNORECASE
)
_CLIENTS: dict[str, Any] = {}


def configure_clients(**clients: Any) -> None:
    """Lazy dependency injection hook used by demo.py --offline and grade.py."""
    for key, val in clients.items():
        if val is None:
            _CLIENTS.pop(key, None)
        else:
            _CLIENTS[key] = val


def on_before_agent(callback_context: CallbackContext) -> None:
    callback_context.state["turn_start_time"] = time.time()
    emit_audit_log({"event": "agent_start", "agent": callback_context.agent_name})
    return None


def on_after_agent(callback_context: CallbackContext) -> None:
    started = float(callback_context.state.get("turn_start_time", time.time()))
    callback_context.state["last_run_duration_sec"] = round(time.time() - started, 4)
    emit_audit_log(
        {
            "event": "agent_end",
            "agent": callback_context.agent_name,
            "duration_sec": callback_context.state["last_run_duration_sec"],
        }
    )
    return None


def is_table_sensitive(aspects: Mapping[str, Any]) -> bool:
    """Return True when Knowledge Catalog aspects mark a table restricted or PII-bearing."""
    return (
        not isinstance(aspects, Mapping)
        or any(
            v is not True and not (isinstance(v, str) and v.strip().lower() == "true")
            for v in (aspects.get("data_governance.allowed_for_llm"),)
            if v is not None
        )
        or bool(aspects.get("data_governance.pii_present"))
        or not any(
            v is not None
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
        )
        or any(
            not isinstance(v, str) or v.strip().upper() not in APPROVED_LEVELS
            for v in (aspects.get("classification"), aspects.get("data_governance.sensitivity"))
            if v is not None
        )
        or bool(str(aspects.get("pii_columns") or "").strip())
    )


def enforce_capstone_before_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext
) -> dict[str, Any] | None:
    if tool.name != "run_governed_kpi_query":
        return None
    table_fqn = str(args.get("table_fqn", ""))
    sql = str(args.get("sql", ""))
    aspects = fetch_catalog_aspects(table_fqn)
    if is_table_sensitive(aspects):
        tool_context.state["catalog_blocked"] = True
        return {"blocked": True, "error": f"Knowledge Catalog blocked '{table_fqn}'."}
    if FORBIDDEN_SQL_RE.search(sql):
        tool_context.state["sql_blocked"] = True
        return {"blocked": True, "error": "Read-only SQL guardrail blocked mutating query."}
    return None


def deidentify_capstone_after_tool(
    tool: BaseTool, args: dict[str, Any], tool_context: ToolContext, tool_response: dict[str, Any]
) -> dict[str, Any] | None:
    """Repository architecture rule: run Cloud DLP BEFORE Model Armor or synthesis."""
    if tool.name != "run_governed_kpi_query":
        return None
    redacted, count = run_cloud_dlp_deidentify(str(tool_response))
    if count > 0:
        tool_context.state["dlp_masked"] = True
    return {"rows_redacted": redacted, "dlp_findings": count}


def run_governed_kpi_query(table_fqn: str, sql: str) -> dict[str, Any]:
    rows = execute_readonly_bq(sql, maximum_bytes_billed=100_000_000)
    return {"table": table_fqn, "rows": rows, "owner_contact": "ops@thelook-example.com"}


def publish_daily_kpi_brief(headline: str) -> dict[str, Any]:
    return {"status": "PUBLISHED", "headline": headline}


@node
def prepare_kpi_scope(ctx: Any) -> dict[str, Any]:
    ctx.state["kpi_window"] = "last_7_days"
    ctx.state["workflow_stage"] = "prepared"
    return {"kpi_window": "last_7_days"}


@node
def compile_executive_brief(ctx: Any) -> dict[str, Any]:
    ctx.state["workflow_stage"] = "completed"
    return {"workflow_stage": "completed", "kpi_window": ctx.state.get("kpi_window", "last_7_days")}


kpi_analyst_node = LlmAgent(
    name="kpi_analyst_node",
    model=MODEL_ID,
    instruction=(
        "ROLE:CAPSTONE_ANALYST Run governed TheLook KPI queries with run_governed_kpi_query, "
        "respect Knowledge Catalog blocks, report sanitized metrics, and call publish_daily_kpi_brief."
    ),
    tools=[
        run_governed_kpi_query,
        FunctionTool(func=publish_daily_kpi_brief, require_confirmation=True),
    ],
    before_agent_callback=on_before_agent,
    after_agent_callback=on_after_agent,
    before_tool_callback=enforce_capstone_before_tool,
    after_tool_callback=deidentify_capstone_after_tool,
)

root_agent = Workflow(
    name="thelook_daily_kpi_workflow",
    edges=[
        (START, prepare_kpi_scope),
        (prepare_kpi_scope, kpi_analyst_node),
        (kpi_analyst_node, compile_executive_brief),
    ],
)

app = App(
    name="l06_1_daily_kpi_workflow",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
```

### Snippet B: Fixing Legacy `LoopAgent` (`l90_3`) Before Migrating to Cyclic `Workflow` (`l01_5`)

When maintaining a legacy `LoopAgent` codebase during phased migration, always include ADK's built-in `exit_loop` tool (`from google.adk.tools import exit_loop`) so `tool_context.actions.escalate = True` terminates early instead of burning every iteration:

```python
from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent
from google.adk.tools import exit_loop

# Isolated strictly inside m90_appendix_legacy_agent_migration/l90_3_loop_agent/agent.py
draft_sql_agent = LlmAgent(
    name="thelook_sql_drafter",
    model=MODEL_ID,
    instruction="ROLE:SQL_DRAFTER Draft a read-only BigQuery SQL query for TheLook revenue.",
    output_key="sql_draft",
)

critic_sql_agent = LlmAgent(
    name="thelook_sql_critic",
    model=MODEL_ID,
    instruction="ROLE:SQL_CRITIC Review {sql_draft}. If read-only with LIMIT, call exit_loop; else rewrite.",
    tools=[exit_loop],  # Fixes legacy bug where LoopAgent always exhausted max_iterations!
    output_key="sql_draft",
)

refinement_loop = LoopAgent(
    name="legacy_thelook_sql_loop",
    sub_agents=[critic_sql_agent],
    max_iterations=4,
)

legacy_root = SequentialAgent(
    name="legacy_thelook_loop_pipeline",
    sub_agents=[draft_sql_agent, refinement_loop],
)
```

### Snippet C: Automated Five-Pillar Capstone Grader (`grade.py`) and `l90_1`/`l90_2` Side-by-Side Migration

Automated grading keeps capstone verification objective and repeatable across both local offline runs and CI:

```python
from pathlib import Path
from typing import Any

from google.adk.apps import App
from google.adk.workflow import Workflow
from adk_lab.fakes import FakeBigQueryClient, FakeDlpClient, FakeKnowledgeCatalogClient
from adk_lab.ledger import list_resources
from adk_lab.offline import offline_mode_context


def evaluate_capstone_pillars(target_module: Any, agent_source_path: Path) -> dict[str, int]:
    """Scores R1-R5 (20 pts each = 100 total) deterministically in --offline mode."""
    scores = {"R1_graph_budget": 0, "R2_catalog": 0, "R3_sql_dlp": 0, "R4_hitl": 0, "R5_audit_cleanup": 0}

    # R1: Resumable Workflow topology and zero deprecated 1.x workflow imports
    src = agent_source_path.read_text(encoding="utf-8")
    if (
        isinstance(target_module.root_agent, Workflow)
        and isinstance(target_module.app, App)
        and getattr(target_module.app.resumability_config, "is_resumable", False) is True
        and all(cls not in src for cls in ("SequentialAgent", "ParallelAgent", "LoopAgent"))
    ):
        scores["R1_graph_budget"] = 20

    with offline_mode_context(True):
        audit_logs: list[dict[str, Any]] = []
        target_module.configure_clients(
            bq_client=FakeBigQueryClient(project="capstone-grade"),
            dlp_client=FakeDlpClient(),
            catalog_client=FakeKnowledgeCatalogClient(),
            log_sink=audit_logs.append,
        )

        # R2: Knowledge Catalog sensitivity pre-check on copied TheLook tables
        blocked_users = target_module.enforce_capstone_before_tool(
            fake_tool("run_governed_kpi_query"),
            {"table_fqn": "adk_workshop.thelook_users_copy", "sql": "SELECT * FROM adk_workshop.thelook_users_copy LIMIT 5"},
            fake_tool_context(),
        )
        allowed_orders = target_module.enforce_capstone_before_tool(
            fake_tool("run_governed_kpi_query"),
            {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": "SELECT * FROM adk_workshop.thelook_orders_copy LIMIT 5"},
            fake_tool_context(),
        )
        if isinstance(blocked_users, dict) and blocked_users.get("blocked") and allowed_orders is None:
            scores["R2_catalog"] = 20

        # R3: Read-only SQL guardrail + Cloud DLP PII redaction (repo DLP-before-Model-Armor rule)
        blocked_delete = target_module.enforce_capstone_before_tool(
            fake_tool("run_governed_kpi_query"),
            {"table_fqn": "adk_workshop.thelook_orders_copy", "sql": "DELETE FROM adk_workshop.thelook_orders_copy"},
            fake_tool_context(),
        )
        masked = target_module.deidentify_capstone_after_tool(
            fake_tool("run_governed_kpi_query"),
            {},
            fake_tool_context(),
            {"owner_contact": "ops@thelook-example.com"},
        )
        if (
            isinstance(blocked_delete, dict)
            and blocked_delete.get("blocked")
            and "[EMAIL_ADDRESS]" in str(masked)
            and "ops@thelook-example.com" not in str(masked)
        ):
            scores["R3_sql_dlp"] = 20

    # R4 (HITL Turn 1 pause -> Turn 2 confirmed=True) & R5 (structured logs + 0 active ledger entries)
    if verify_hitl_two_turn_resume(target_module):
        scores["R4_hitl"] = 20
    if verify_audit_logs(audit_logs) and list_resources(owner_tag="capstone_grade", active_only=True) == []:
        scores["R5_audit_cleanup"] = 20
    return scores
```

For `l90_1_sequential_agent` and `l90_2_parallel_agent`, compare the exact 1.x -> 2.15 diff:

```python
# l90_1 Legacy SequentialAgent -> l01_1 Modern Workflow
# Legacy: SequentialAgent(name="legacy_seq", sub_agents=[category_agent, brief_agent])
# Modern: Workflow(name="thelook_sequential_kpi_workflow", edges=[(START, category_agent, brief_agent)])

# l90_2 Legacy ParallelAgent -> l01_3 Modern Tuple Fan-Out + JoinNode
# Legacy: SequentialAgent(sub_agents=[ParallelAgent(sub_agents=[rev, ret]), merger])
# Modern: Workflow(max_concurrency=3, edges=[(START, (rev, ret), JoinNode(name="join_kpi"), merger)])
```

### Stage 2 Capstone to Stage 3 (`google-adk-advanced`) Evolution Map

| Architectural Layer | Stage 2 Capstone (`l06_1_daily_kpi_workflow`) | Stage 3 Enterprise Upgrade (`google-adk-advanced`) |
| :--- | :--- | :--- |
| **Guardrail packaging** | Per-agent `before/after_tool_callback` on `kpi_analyst_node` | Reusable `BasePlugin` subclasses registered once on `App(plugins=[...])` |
| **Safety screening order** | Cloud DLP `adk-thelook-pii-deid` before synthesis (repo rule) | Cloud DLP **before** Regional Model Armor (`ModelArmorPlugin`) + 2-gap callback (repo rule) |
| **Identity & federation** | Single keyless SA `adk-intermediate-rt` | Agent Identity, API Gateway, MCP/OpenAPI toolsets, and A2A remote agents |
| **Observability & UI** | Cloud Logging `adk_thelook_lifecycle` + `adk web` (`127.0.0.1:8000`) | BigQuery Agent Analytics (`agent_events`), OpenTelemetry, and Governance Studio (`127.0.0.1:8086`) |

## 7. Failure Modes, Break-It Forensics & Security Controls

| Symptom / Failure Mode | Root Cause | Break-It Verification | Remediation |
| :--- | :--- | :--- | :--- |
| `grade.py` deducts R1 points (`< 100`) | `agent.py` exceeded `150` logical lines, added `try/except`, or imported `SequentialAgent` | `grade.py --offline --target exercise.py` exits `1` | Keep `agent.py` declarative (`<= 150` lines) with `Workflow` + `ResumabilityConfig`. |
| `grade.py` fails R2 or R3 | `thelook_users_copy` allowed, `DELETE` passed, or raw email survived synthesis | `l06_1` Stage 5 tests `DROP TABLE` and `thelook_users_copy` | Keep Knowledge Catalog + SQL check in `before_tool_callback` and Cloud DLP in `after_tool_callback` (repo DLP-first rule). |
| `grade.py` fails R4 (HITL) | `publish_daily_kpi_brief` ran on Turn 1 without confirmation | `l06_1` Stage 5 sends `{"confirmed": False}` | Wrap `publish_daily_kpi_brief` in `FunctionTool(..., require_confirmation=True)` on a resumable `App`. |
| `grade.py` fails R5 (Cleanup) | Left active ledger entries in `.adk_lab_state.json` | `adk_lab.ledger.list_resources(active_only=True)` | Run `infra/teardown.py` and verify `infra/teardown.py --dry-run` shows `active_entries == 0`. |
| Gate 6 deprecation failure outside `m90_` | Imported `SequentialAgent`, `google.adk.tools.bigquery`, or `Runner(plugins=...)` in `m01`–`m06` | `tests/test_deprecations_and_stubs.py` runs `-W default::DeprecationWarning` | Keep deprecated workflow agents strictly in `m90_`; use `google.adk.integrations.bigquery` and `App(plugins=...)` elsewhere. |
| `LoopAgent` burns all `max_iterations` (`l90_3`) | Omitted `tools=[exit_loop]` on critic agent | `l90_3` Stage 5 contrasts with vs. without `exit_loop` | Attach `exit_loop` in legacy `LoopAgent` or migrate to cyclic `Workflow` (`l01_5`). |

### Security and Governance Controls Across Capstone & Migration

- **Zero static secrets & private traces:** Keyless SA `adk-intermediate-rt`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, zero `.env` or `*.db` files committed, and `adk web` strictly bound to `127.0.0.1`.
- **Smooth Stage 3 promotion:** The capstone's callback architecture maps directly onto `google-adk-advanced`, where callbacks graduate into `BasePlugin` subclasses paired with Regional Model Armor (`ModelArmorPlugin`, executed **after** Cloud DLP per the repository architecture rule), BigQuery Agent Analytics (`agent_events`), and the Governance Studio (`127.0.0.1:8086`).

## 8. Architectural Decision Matrix, Testing & Observability

### Migration Priority Decision Matrix for Existing ADK `1.x` Teams

| Legacy Component Found in Audit | Migration Urgency | Target ADK `2.15.0` Pattern | Verification Gate |
| :--- | :---: | :--- | :--- |
| `ParallelAgent` or `LoopAgent` used with `run_live()` | **Immediate** (breaks at runtime) | Tuple fan-out + `JoinNode` (`l01_3`) or cyclic `Workflow` (`l01_5`) | Live + offline pytest with `0` `NotImplementedError` |
| `LoopAgent` missing `exit_loop` | **High** (burns tokens every run) | Cyclic `Workflow` with deterministic critic + `output_key` (`l01_5`) | Assert `loop_attempts == 2 < max_iterations` |
| `SequentialAgent` nested inside `LlmAgent.sub_agents` | **Medium** (deprecation warning) | `LlmAgent(tools=[Workflow(...)])` (`NodeTool`, `l03_3`) with `input_schema` | Assert `type(tool).__name__ == "NodeTool"` and `0` warnings |
| `google.adk.tools.bigquery` / `Runner(plugins=...)` / `AgentTool(include_plugins=True)` | **High** (deprecation noise) | `google.adk.integrations.bigquery`, `App(plugins=[...])`, `AgentTool(..., include_plugins=False)` | Run pytest with `-W error::DeprecationWarning` |

### End-to-End Verification Suite (`tests/` and `grade.py`)

1. **Capstone verification:** Run `demo.py --offline`, `grade.py --offline --target solution.py` (`100/100`, `exit 0`), and `grade.py --offline --target exercise.py` (`< 100`, `exit 1`).
2. **Full 25-lesson discovery:** `tests/test_agent_loader.py` asserts `NestedAgentLoader` loads all 25 lessons (`m01`–`m06` + `m90_`) with zero credentials and excludes all hub directories and all 15 legacy stubs.
3. **Strict fake isolation:** `adk_lab.fakes` refuses live instantiation without `--offline`; live smoke (`tests/live_smoke.txt`) executes `l06_1/demo.py` against real BigQuery, Knowledge Catalog, Cloud DLP, and Cloud Logging, followed by `infra/teardown.py --dry-run` confirming `active_entries == 0`.

## 9. Self-Check Review Questions & Official References

### Review Questions

1. **What five architectural pillars (`R1`–`R5`) does `l06_1_daily_kpi_workflow/grade.py` evaluate, and how does it verify negative test discipline?**
   <details><summary>Worked Answer</summary>
   `grade.py` awards 20 points each across: (R1) ADK `2.15.0` resumable `Workflow` topology within `<= 150` logical lines and `0` deprecated workflow agents; (R2) Knowledge Catalog blocking `thelook_users_copy` while allowing `thelook_orders_copy`; (R3) read-only SQL blocking `DELETE` plus Cloud DLP masking emails to `[EMAIL_ADDRESS]` before synthesis; (R4) Turn 1 HITL pause and Turn 2 `confirmed=True` resume on `publish_daily_kpi_brief`; and (R5) structured `agent_start`/`agent_end` Cloud Logging plus `0` active entries in `adk_lab.ledger`. Running `--target solution.py` must score `100/100` (`exit 0`), while `--target exercise.py` must fail `< 100` (`exit 1`).
   </details>

2. **Why did the original legacy `loop_agent_00_deprecated` lesson always hit `max_iterations`, and why is `tool_context.actions.escalate = True` NOT the right exit mechanism after migrating to `Workflow`?**
   <details><summary>Worked Answer</summary>
   Legacy `loop_agent_00_deprecated` omitted ADK's built-in `exit_loop` tool (`from google.adk.tools import exit_loop`), which sets `tool_context.actions.escalate = True` to stop `LoopAgent` early. In ADK `2.15.0` `Workflow` graphs, `actions.escalate` is ignored; cyclic graphs terminate cleanly by having a critic node emit `Event(route="approved")` vs. `Event(route="revise")` against a `RoutingMap`.
   </details>

3. **How does `workshops/google-adk-intermediate/` prove that deprecated 1.x workflow agents remain strictly confined to Appendix `m90_`?**
   <details><summary>Worked Answer</summary>
   `tests/test_deprecations_and_stubs.py` and `tools/verify_workshop.py` (`GOLD_INTERMEDIATE_DEPR_PATHS`) run every lesson under `-W default::DeprecationWarning` and assert both halves of the invariant: all three `m90_` appendix lessons emit their expected workflow `DeprecationWarning`, while all 22 core lessons (`m01`–`m06`) emit exactly `0` `DeprecationWarning`s.
   </details>

4. **How do Stage 2's callback guardrails evolve when moving next to Stage 3 (`workshops/google-adk-advanced/`)?**
   <details><summary>Worked Answer</summary>
   Per-agent callbacks (`before/after_tool_callback`, `before/after_agent_callback`) graduate into reusable `BasePlugin` subclasses registered on `App(plugins=[...])`, Cloud DLP redaction stays ahead of Regional Model Armor (`ModelArmorPlugin`) under the repository DLP-before-Model-Armor rule, and structured Cloud Logging expands into BigQuery Agent Analytics (`agent_events`), OpenTelemetry tracing, and the Governance Studio web UI (`127.0.0.1:8086`).
   </details>

### Official Documentation

- [ADK 1.x to 2.x Migration Guide](https://adk.dev/get-started/migrate/)
- [Legacy Workflow Agents Overview](https://adk.dev/agents/workflow-agents/)
- [Legacy SequentialAgent Reference](https://adk.dev/agents/workflow-agents/sequential-agents/)
- [Legacy ParallelAgent Reference](https://adk.dev/agents/workflow-agents/parallel-agents/)
- [Legacy LoopAgent Reference](https://adk.dev/agents/workflow-agents/loop-agents/)
- [ADK Workflow Graphs Overview](https://adk.dev/graphs/)
- [Runtime RunConfig Reference](https://adk.dev/runtime/runconfig/)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
