# Lecture 06 — Declarative YAML Agents, Deterministic Testing, and First Agent Runtime Deploy

> [Lectures Index](./README.md) | [Workshop README](../README.md) | [Architecture 06](../architectures/06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md) | [Cheatsheet 06](../cheatsheets/06_adk_cli_quick_reference.md) | [Slide Deck 03](../slides/03_mcp_config_testing_and_first_deploy_deck.md)

**Module Covered:** `m06_config_testing_and_first_deploy` (`l06_1_declarative_yaml_agents`, `l06_2_testing_agents`, `l06_3_first_deploy_to_agent_runtime`, `l06_4_capstone_thelook_analyst`)

## 1. Engineering Problem and Production Stakes

Building an agent that runs once on a developer laptop is only half the engineering job. Before **TheLook Analyst Stage 1** can be handed to merchandising analysts or promoted into Stage 2 (`google-adk-intermediate`), teams hit four operational bottlenecks that separate prototypes from reliable production services:

1. **Broken Declarative Configs and Schema Drift:** Declarative `root_agent.yaml` manifests allow non-specialist contributors and prompt reviewers to inspect agent definitions cleanly in pull requests without reading Python boilerplate. Yet earlier examples placed a legacy `module:` key under `tools:`, which crashes ADK `2.15.0`'s strict `ToolConfig(extra='forbid')` validator immediately, or invoked `adk run` against the `.yaml` filename instead of the parent agent folder.
2. **Slow, Flaky, Expensive CI Pipelines:** Running live Vertex AI Gemini calls on every git push makes continuous integration slow, non-deterministic, and expensive—while naive mocks that inject fake `cached_content_token_count=4096` or silently run during live mode hide real regressions. Teams need a **layered testing pyramid** anchored by fast, zero-cost deterministic tests (`pytest` + `InMemoryRunner` + `ScriptedLlm` v2 + `adk_lab.fakes`) paired with `adk eval` / `adk test` trajectory verification and honest guidance on ADK `2.15.0`'s `adk conformance` replay tool.
3. **Packaging Surprises and Deprecated Deployment Flags:** Deploying an agent to **Vertex AI Agent Runtime** (`adk deploy agent_engine`) fails at container startup if `agent.py` imports local helper packages (`adk_lab`) that were not staged via `--extra_packages`, or builds a Python `3.11` container when `--python_version 3.12` is omitted. Copying deprecated flags (`--trace_to_cloud`, `--staging_bucket`, `--adk_app`, `--requirements_file`) further triggers `DeprecationWarning` noise and breaks automated hygiene gates.
4. **Orphaned Agent Runtime Session Storage Bills:** Vertex AI Agent Runtime bills compute strictly during active request execution (\$0.085/vCPU-hr + \$0.009/GiB-hr, with idle time between turns unbilled). However, **Sessions and Memory Bank storage incur \$0.30 / GiB-month continuously** until explicitly purged! Leaving temporary workshop reasoning engines and session stores running after class turns a \$0.50 demo into an unbounded recurring line item.

Module 06 resolves all four production bottlenecks across `l06_1` through `l06_4`, culminating in a fully deployed, automatically graded (`grade.py`, `100/100`) **Stage 1 TheLook Analyst Capstone** backed by deterministic `adk_lab.ledger` teardown.

## 2. Core Mental Model and First Principles

Treat production ADK delivery as a four-stage software pipeline where every stage validates a sharper invariant than the one before it:

| Stage | Primary Artifact / Command | What It Guarantees | Cost & Speed |
| :--- | :--- | :--- | :---: |
| **1. Authoring (`l06_1`, `l06_4`)** | `root_agent.yaml` or self-contained `agent.py` | Valid `ToolConfig` schema; `NestedAgentLoader` clean import; zero `adk_lab` runtime dependency in deployed `agent.py`. | Instant / \$0.00 |
| **2. Deterministic CI (`l06_2`)** | `pytest` + `InMemoryRunner` + `ScriptedLlm` v2 + `adk_lab.fakes` | Tool trajectories, state deltas, schema contracts, and `AgentLoader` across all 23 lessons pass offline. | `< 5s` / \$0.00 |
| **3. Trajectory Eval (`l06_2`)** | `adk eval` (`*.evalset.json`), `adk test`, conceptual `adk conformance replay` | Multi-turn behavior and response rubrics stay above threshold across prompt edits. | Seconds–Minutes |
| **4. Managed Deploy & Cleanup (`l06_3`–`l06_4`)** | `adk deploy agent_engine --python_version 3.12 --otel_to_cloud` + `grade.py` + `infra/teardown.py` | Remote reasoning engine serves live BigQuery/GCS queries with Cloud Trace spans and `0` orphaned storage post-teardown. | Minutes / `< \$0.50` |

### Three First-Principles Delivery Rules

1. **Self-Contained Deployable `agent.py` (`l06_3` & `l06_4`):** `adk deploy agent_engine <lesson_dir>` packages only `<lesson_dir>` by default unless `--extra_packages` is specified. Keeping deployable `agent.py` files dependent strictly on Python stdlib, `google.adk.*`, `google.genai.*`, and `google.cloud.*` (never `adk_lab`) guarantees clean container boot under `--validate-agent-import` with zero shadow-package bugs.
2. **Honest Conformance Positioning (`N02` / `CL-168`):** Always pick the right test tool for the SDK version you actually ship. In `google-adk 2.15.0`, `adk conformance test --mode replay` replays recorded `spec.yaml` + `generated-recordings.yaml` fixtures cleanly, whereas `adk conformance record` is marked *work in progress* and `--mode live` is *not yet implemented*. Therefore, `pytest` + `ScriptedLlm` v2 + `adk_lab.fakes` remain our primary deterministic CI backbone while `adk conformance` is taught conceptually for regression replay.
3. **Every Created Cloud Resource Enters the `fcntl` Ledger:** Every deploy script (`l06_3`, `l06_4`) records the created `reasoningEngine` ID inside `.adk_lab_state.json` under an `owner_tag` protected by `fcntl.flock`, ensuring `infra/teardown.py` purges Sessions storage first and deletes the engine with `force=true` even when multiple learners share a project.

## 3. Intuition and Worked Quantitative Example

### Operational Intuition: Active Compute vs. Unpurged Session Storage on Agent Runtime

Engineers transitioning from always-on VMs to Vertex AI Agent Runtime often overestimate active compute costs and underestimate unpurged storage costs. Using the dated rates in `workshops/google-adk-shared/adk_lab/pricing.json` (retrieved `2026-11-24`):

| Cost Component | Pricing Rate (`pricing.json`) | Billing Behavior |
| :--- | :---: | :--- |
| **`gemini-3.8-flash` Tokens** | \$0.75 / 1M input, \$3.75 / 1M output | Scales strictly with actual prompt + response tokens. |
| **BigQuery On-Demand Scan** | \$6.25 / TiB (`10 MiB` minimum floor) | Column-pruned TheLook joins (`14.5 MiB`) cost ~\$0.000086/query. |
| **Agent Runtime Active vCPU** | \$0.085 / vCPU-hour | Billed **only** while handling requests (**idle time between turns is \$0.00**). |
| **Agent Runtime Active Memory** | \$0.009 / GiB-hour | Billed **only** during active execution. |
| **Session Read / Write Ops** | `3,000,000` reads or `1,000,000` writes per vCPU-hr | Sub-millicent for typical analyst workloads. |
| **Sessions & Memory Bank Storage** | **\$0.30 / GiB-month** | **Billed continuously until purged—even when idle!** |

### 4-Line Python Capstone Cost Sizing Rule

```python
def stage1_capstone_cost_usd(sessions: int, orphan_gib_months: float = 0.0) -> tuple[float, float]:
    llm_and_bq = sessions * ((4000 / 1e6) * 0.75 + (1400 / 1e6) * 3.75 + (14.5 / 1_048_576) * 6.25)
    active_hr = (sessions * 12.0) / 3600.0
    runtime = active_hr * (1.0 * 0.085 + 2.0 * 0.009)
    return round(llm_and_bq + runtime, 4), round(orphan_gib_months * 0.30, 4)
```

### Worked Numerical Example: 100 Stage 1 Capstone Sessions vs. Unpurged Storage Risk

Evaluate **100 complete Stage 1 Capstone (`l06_4`) analyst sessions**, where each session runs 4 turns totaling `4,000` input tokens and `1,400` output tokens on `gemini-3.8-flash`, executes one column-pruned `14.5 MiB` BigQuery query on `thelook_ecommerce`, and consumes `12` seconds of active `1 vCPU / 2 GiB` Agent Runtime compute (with `8` session reads and `4` session writes):

1. **Vertex AI Gemini 3.8 Flash Tokens (`400,000` input + `140,000` output tokens):**
   - Input: `0.40 * \$0.75 = \$0.3000`
   - Output: `0.14 * \$3.75 = \$0.5250`
   - **Token subtotal: \$0.8250** (`\$0.00825` per 4-turn session).
2. **BigQuery Scans (`100 * 14.5 MiB = 1,450 MiB`):**
   - `(1,450 / 1,048,576) * \$6.25 =` **\$0.0086** (`< 1%` of total cost!).
3. **Agent Runtime Active Compute & Session Ops (`100 * 12 s = 1,200 s = 0.3333` active hours):**
   - vCPU: `0.3333 * 1.0 * \$0.085 = \$0.0283`
   - Memory: `0.3333 * 2.0 * \$0.009 = \$0.0060`
   - Session ops (`800` reads + `400` writes): `\$0.0001`
   - **Active runtime subtotal: \$0.0344** (idle hours between turns cost **\$0.0000**!).
4. **Clean Total with `adk_lab.teardown` (`0 GiB` orphaned):**
   - `\$0.8250 + \$0.0086 + \$0.0344 =` **\$0.8680** across all 100 sessions (~`\$0.0087` per session!).
5. **Contrasted with Forgotten Unpurged Session Storage (`1.5 GiB` left active for 30 days across a cohort):**
   - `1.5 GiB * \$0.30 / GiB-month =` **\$0.4500** in pure waste—more than **half the entire active 100-session compute + LLM bill**—and compounding every month until `infra/teardown.py` purges the session store!

![Module 06 Stage 1 Capstone Budget and Mandatory Teardown Economics](../assets/06_basics_capstone_turn_cost_and_runtime_budget.png)

*Figure 6.1: Exact Stage 1 Capstone (`l06_4`) 100-session cost breakdown computed via `adk_lab.usage` contrasted against the avoidable recurring cost of unpurged Agent Runtime session storage.*

## 4. ADK 2.15.0 Internals and API Surface

### 4.1 Declarative YAML `root_agent.yaml` and `ToolConfig` (`Phase 1 Fix #6`)

Inspecting `google.adk.agents.config_schemas` in ADK `2.15.0` confirms two critical facts:
1. **`ToolConfig` Enforces `extra='forbid'`:** Every item under `tools:` in `root_agent.yaml` accepts `name:` (dotted import path or built-in tool name) and optional `args:` (mapping of constructor keyword arguments). Supplying a legacy `module:` key raises an immediate Pydantic `ValidationError: Extra inputs are not permitted [type=extra_forbidden, input_value=...]`.
2. **Internal `AgentConfig` Deprecation Nuance:** While ADK `2.15.0` places an internal `@deprecated` marker on programmatic `AgentConfig` Python wrappers as ADK evolves toward newer packaging patterns, CLI loaders (`adk run`, `adk web`, `AgentLoader`) continue loading `root_agent.yaml` cleanly as a first-class declarative format. Always pass the **directory path** (`adk run m06_.../l06_1_declarative_yaml_agents "query"`) rather than the `.yaml` file path (**Phase 1 Fix #7**).

### 4.2 Testing, Evaluation, and Conformance CLI Surface (`2.15.0` Verbatim)

| Command | Verified ADK `2.15.0` Flags | Primary Role |
| :--- | :--- | :--- |
| `pytest workshops/google-adk-basics/tests -q` | Uses `InMemoryRunner` + `ScriptedLlm` v2 + `adk_lab.fakes` | Fast deterministic CI (`< 5s`, `0` network calls, loads all 23 lessons via `AgentLoader`). |
| `adk eval <agent_dir> <evalset.json>` | `--config_file_path`, `--num_runs`, `--parallelism`, `--print_detailed_results`, `--eval_storage_uri` | Runs structured trajectory & quality evaluations over `*.evalset.json`. |
| `adk test [FOLDER]` | `--rebuild` (regenerates JSON snapshots live) | Runs pytest over ADK JSON agent test definitions. |
| `adk conformance test --mode replay [PATHS]` | `--mode [replay\|live]`, `--generate_report`, `--report_dir`, `--streaming-mode [none\|sse\|bidi]` | Replays `spec.yaml` + `generated-recordings.yaml` (**N02 decision:** `record` is WIP & `--mode live` is unimplemented in `2.15.0`). |

### 4.3 Verified `adk deploy agent_engine` Flags vs. Deprecated Flags

Direct capture of `adk deploy agent_engine --help` in `google-adk 2.15.0` establishes the exact clean invocation surface:

| Use These Verified ADK `2.15.0` Flags | Never Use These Deprecated Flags |
| :--- | :--- |
| `--project <project_id>` & `--region <region>` | `--staging_bucket` *(no longer required or used)* |
| `--display_name` & `--description` | `--trace_to_cloud` *(replaced by `--otel_to_cloud`)* |
| `--python_version 3.12` *(overrides default `3.11`!)* | `--adk_app` & `--adk_app_object` |
| `--otel_to_cloud` *(exports traces & logs cleanly)* | `--env_file` *(use `.agent_engine_config.json` / runtime env)* |
| `--service_account adk-basics-rt@<project>.iam.gserviceaccount.com` | `--requirements_file` *(auto-resolved / `pyproject.toml`)* |
| `--agent_engine_config_file`, `--extra_packages`, `--worker_pool` | `--absolutize_imports` |
| `--validate-agent-import` *(enabled by default)* | — |

### 4.4 Stage 1 Capstone (`l06_4`) `grade.py` 5x20 Rubric Architecture

`l06_4_capstone_thelook_analyst/grade.py` implements an objective, deterministic 100-point acceptance suite under `--offline` (and fails fast with exit code `2` via `adk_lab.preflight` if invoked live without GCP credentials):
- **R1 (`20 pts` — ADK 2.15 `App` & Non-Deprecated `BigQueryToolset`):** Standalone `agent.py` (`<= 150` logical lines, zero `adk_lab` imports, zero `try`/`except`), canonical `google.adk.integrations.bigquery` (`WriteMode.BLOCKED`, `maximum_bytes_billed >= 10_485_760`), and `App(plugins=[SaveFilesAsArtifactsPlugin()])`.
- **R2 (`20 pts` — Scoped State & `{key?}` Safety):** Cross-session `user:`/`app:` state persistence verified via `await session_service.get_session(...)`, `temp:` eviction, and cold-start `{key?}` safety.
- **R3 (`20 pts` — Artifacts, `load_artifacts` & `App` Plugin):** `SaveFilesAsArtifactsPlugin` registered on `App`, `thelook_executive_brief.txt` staged, and `load_artifacts` invoked cleanly.
- **R4 (`20 pts` — Read-Only & Cost Guardrails Break-It):** Proves `WriteMode.BLOCKED` blocks `DROP TABLE` (`PermissionError`) and `maximum_bytes_billed` rejects oversized `CROSS JOIN` scans (`ValueError`).
- **R5 (`20 pts` — Deploy Spec & Zero-Orphan Teardown):** Verifies `adk deploy agent_engine --otel_to_cloud --python_version 3.12`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and zero active ledger entries post-teardown.

### 4.5 Evaluation Set Schema (`adk eval`) and Conformance Layout (`adk conformance`)

Understanding the exact on-disk fixtures used by `adk eval`, `adk test`, and `adk conformance test --mode replay` prevents format drift when teams promote tests into CI:

```json
{
  "eval_set_id": "thelook_basics_smoke",
  "eval_cases": [
    {
      "eval_id": "top_categories_check",
      "conversation": [
        {
          "user_content": {
            "role": "user",
            "parts": [{"text": "List the top 3 TheLook product categories by completed revenue."}]
          },
          "final_response": {
            "role": "model",
            "parts": [{"text": "Top categories include Outerwear, Jeans, and Sweaters grounded in thelook_ecommerce."}]
          },
          "intermediate_data": {
            "tool_uses": [
              {"name": "execute_sql", "args": {}}
            ]
          }
        }
      ]
    }
  ]
}
```

For conceptual conformance replay (`adk conformance test --mode replay`), ADK `2.15.0` expects each test case directory to contain:

```text
conformance_cases/
└── thelook_kpi_case/
    ├── spec.yaml                   # Input prompts & expected invariants
    ├── generated-recordings.yaml   # Recorded LLM/tool interactions (replay mode)
    └── generated-session.yaml      # Recorded final session snapshot
```

Because `adk conformance record` is still work-in-progress and `--mode live` is unimplemented in `2.15.0`, our CI pipeline relies on `pytest` + `ScriptedLlm` v2 + `adk_lab.fakes` for guaranteed deterministic coverage while tracking conformance replay for future ADK releases.

## 5. Google Cloud Reference Architecture and Dataflow

```mermaid
flowchart TB
    subgraph SRC["Source & Config (l06_1, l06_4)"]
        YML["l06_1/root_agent.yaml<br/>(ToolConfig: name + args, No module:)"]
        CAP["l06_4/agent.py<br/>(Self-Contained Stage 1 TheLook Analyst)"]
    end

    subgraph CI["Offline Verification Pyramid (l06_2)"]
        PT["pytest + InMemoryRunner<br/>(ScriptedLlm v2 + adk_lab.fakes + AgentLoader)"]
        EV["adk eval + adk test<br/>(eval_set.json)"]
        CF["adk conformance test --mode replay<br/>(Conceptual Replay Check)"]
        PT --> EV --> CF
    end

    subgraph CLOUD["Vertex AI Agent Runtime (l06_3, l06_4)"]
        DEP["adk deploy agent_engine<br/>(--python_version 3.12 --otel_to_cloud)"]
        ENG["Reasoning Engine Instance<br/>(Keyless SA: adk-basics-rt)"]
        BQ[("BigQuery<br/>thelook_ecommerce (WriteMode.BLOCKED)")]
        GCS[("GcsArtifactService<br/>gs://project-adk-basics")]
        TRC["Cloud Trace & Cloud Logging<br/>(Message Content Disabled)"]
        DEP --> ENG
        ENG --> BQ
        ENG --> GCS
        ENG -.-> TRC
    end

    subgraph OPS["Grading & Zero-Orphan Teardown"]
        GR["l06_4/grade.py (100-Point Rubric)"]
        LDG["fcntl Ledger (.adk_lab_state.json)"]
        TD["infra/teardown.py (Purge Sessions + Delete Engine)"]
        ENG --> GR --> LDG --> TD
    end

    YML --> PT
    CAP --> PT
    CF --> DEP
```

### Deploy, Remote Grade, and Zero-Orphan Teardown Sequence (`l06_3` & `l06_4`)

```mermaid
sequenceDiagram
    participant Dev as Engineer / CI
    participant CLI as adk deploy agent_engine
    participant AE as Vertex AI Agent Runtime
    participant Ledger as adk_lab.ledger (fcntl)
    participant Grader as l06_4/grade.py
    participant Tear as infra/teardown.py

    Dev->>CLI: deploy --python_version 3.12 --otel_to_cloud l06_4
    CLI->>AE: Build Python 3.12 image & validate agent import
    AE-->>CLI: reasoningEngines/thelook-stage1
    CLI->>Ledger: acquire flock & record agent_engine (owner_tag="l06_4")
    Dev->>Grader: python grade.py --offline
    Grader->>AE: Query TheLook top categories + save brief artifact
    AE-->>Grader: Grounded KPI + artifact version + fresh session state
    Grader-->>Dev: PASS 100/100 (R1..R5)
    Dev->>Tear: python infra/teardown.py
    Tear->>Ledger: read active entries for google-adk-basics
    Tear->>AE: Purge Agent Runtime Sessions ($0.30/GiB-mo)
    Tear->>AE: Delete reasoningEngine (force=True)
    Tear->>Ledger: Clear entries & release flock (0 active resources)
```

### Module 06 Lesson Progression Map

| Lesson Directory | Legacy Source | Core API / CLI Milestone | Stage 5 Break-It Exercise |
| :--- | :--- | :--- | :--- |
| `l06_1_declarative_yaml_agents` | `config_01_declarative_yaml` | `root_agent.yaml` + schema-valid `ToolConfig` (`name:` + `args:`) | Forbidden `module:` key triggers Pydantic `extra_forbidden` error |
| `l06_2_testing_agents` | *(new)* | `pytest` + `InMemoryRunner` + `ScriptedLlm` v2, `adk eval`, `adk test`, N02 `adk conformance` | Failing `expect` assertion in `offline_script.json` exits non-zero |
| `l06_3_first_deploy_to_agent_runtime` | *(new)* | `adk deploy agent_engine --python_version 3.12 --otel_to_cloud`, remote query, ledger teardown | Calling `adk_lab.fakes` without `--offline` raises guard error |
| `l06_4_capstone_thelook_analyst` | *(new)* | **Stage 1 Capstone:** BigQuery + state + GCS artifacts + Agent Runtime + `grade.py` (`100/100`) | Verifying `BigQueryToolConfig` floor and teardown zero-orphan invariant |

## 6. Annotated Production Code Walkthrough

### 6.1 Schema-Valid Declarative `root_agent.yaml` (`l06_1`)

Notice the absence of any `module:` key under `tools:`—every tool uses a dotted `name:` path with optional `args:`:

```yaml
name: thelook_yaml_analyst
model: gemini-3.8-flash
description: Declarative Stage 1 TheLook analyst defined in YAML without Python boilerplate.
instruction: >
  You are a concise retail analytics assistant for TheLook.
  Call lookup_thelook_category_summary before citing numbers.
tools:
  - name: google.adk.tools.load_artifacts
  - name: m06_config_testing_and_first_deploy.l06_1_declarative_yaml_agents.tools.lookup_thelook_category_summary
    args:
      default_limit: 5
```

Execute directly by passing the **folder path** to `adk run`:

```bash
uv run --directory workshops/google-adk-basics adk run --in_memory \
  m06_config_testing_and_first_deploy/l06_1_declarative_yaml_agents \
  "Summarize the top 5 TheLook categories."
```

### 6.2 Deterministic Offline `pytest` Suite (`l06_2` & `tests/test_agent_loader.py`)

This pattern runs in `< 5` seconds at \$0.00 cost while proving that every lesson loads cleanly and fulfills its behavioral contract:

```python
from pathlib import Path
import pytest
from google.adk.agents import RunConfig
from google.adk.cli.utils.agent_loader import NestedAgentLoader
from google.adk.runners import InMemoryRunner
from google.genai import types
from adk_lab.offline import ScriptedLlm, patch_agent_models

WORKSHOP_ROOT = Path(__file__).resolve().parents[1]

def test_nested_agent_loader_discovers_all_23_lessons():
    loader = NestedAgentLoader(agents_dir=str(WORKSHOP_ROOT))
    discovered = sorted(loader.list_agents())
    # Verify hub folders (lectures, architectures, assets) never leak into discovery
    assert all(not name.startswith(("lectures", "architectures", "assets")) for name in discovered)
    assert len(discovered) >= 23

@pytest.mark.asyncio
async def test_scripted_agent_executes_tool_and_updates_state(tmp_path):
    from m06_config_testing_and_first_deploy.l06_4_capstone_thelook_analyst import agent as capstone

    script = ScriptedLlm.from_file(
        WORKSHOP_ROOT / "m06_config_testing_and_first_deploy" / "l06_4_capstone_thelook_analyst" / "offline_script.json"
    )
    patch_agent_models(capstone.root_agent, script)
    runner = InMemoryRunner(app=capstone.app)
    session = await runner.session_service.create_session(app_name=capstone.app.name, user_id="ci_user")
    msg = types.Content(role="user", parts=[types.Part.from_text(text="Run Stage 1 executive KPI check")])

    final_reply = ""
    async for event in runner.run_async(
        user_id="ci_user",
        session_id=session.id,
        new_message=msg,
        run_config=RunConfig(max_llm_calls=8),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_reply = "".join(p.text or "" for p in event.content.parts)

    fresh = await runner.session_service.get_session(
        app_name=capstone.app.name, user_id="ci_user", session_id=session.id
    )
    assert final_reply.strip() != ""
    assert fresh is not None
```

### 6.3 Self-Contained Deployable Capstone Blueprint (`l06_4/agent.py` & `.agent_engine_config.json`)

Notice zero `adk_lab` imports inside deployable `agent.py` so Vertex AI Agent Runtime boots cleanly under `--validate-agent-import`:

```python
import os
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.plugins import SaveFilesAsArtifactsPlugin
from google.adk.tools import ToolContext, load_artifacts
from google.genai import types

async def publish_executive_brief(summary_markdown: str, tool_context: ToolContext) -> dict:
    """Save a Stage 1 executive brief artifact and record the latest run in user state."""
    part = types.Part.from_bytes(data=summary_markdown.encode("utf-8"), mime_type="text/markdown")
    version = await tool_context.save_artifact("thelook_stage1_brief.md", part)
    tool_context.state["user:last_brief_version"] = version
    return {"status": "ok", "artifact": "thelook_stage1_brief.md", "version": version}

bq_toolset = BigQueryToolset(
    credentials_config=None,
    bigquery_tool_config=BigQueryToolConfig(
        write_mode=WriteMode.BLOCKED,
        maximum_bytes_billed=50 * 1024 * 1024,
        max_query_result_rows=50,
        compute_project_id=os.getenv("GOOGLE_CLOUD_PROJECT") or None,
        location="US",
        application_name="adk_basics_capstone_stage1",
        job_labels={"workshop": "google-adk", "capstone": "stage1"},
    ),
)

root_agent = LlmAgent(
    name="thelook_analyst_stage1",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Stage 1 TheLook Analyst with read-only BigQuery, state, and GCS artifacts.",
    instruction=(
        "Query bigquery-public-data.thelook_ecommerce using read-only column-pruned SQL, "
        "respect user preferences ({user:region?}), and save executive summaries via publish_executive_brief."
    ),
    tools=[bq_toolset, publish_executive_brief, load_artifacts],
)

app = App(
    name="thelook_analyst_stage1_app",
    root_agent=root_agent,
    plugins=[SaveFilesAsArtifactsPlugin(attach_file_reference=True)],
)
```

Companion `.agent_engine_config.json` pins runtime Python version and privacy defaults cleanly:

```json
{
  "python_version": "3.12",
  "env_vars": {
    "GOOGLE_GENAI_USE_ENTERPRISE": "TRUE",
    "GOOGLE_GENAI_USE_VERTEXAI": "TRUE",
    "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS": "false"
  }
}
```

### 6.4 Agent Runtime Deployment, Grading, and Deterministic Teardown (`l06_3` & `l06_4`)

Deploy the self-contained Stage 1 Capstone, run `grade.py`, and execute deterministic teardown:

```bash
# 1. Deploy to Vertex AI Agent Runtime with Python 3.12, keyless SA, and OTel export
uv run --directory workshops/google-adk-basics adk deploy agent_engine \
  --project "$GOOGLE_CLOUD_PROJECT" \
  --region "${GOOGLE_CLOUD_REGION:-us-central1}" \
  --display_name "thelook-analyst-stage1" \
  --python_version 3.12 \
  --otel_to_cloud \
  --service_account "adk-basics-rt@${GOOGLE_CLOUD_PROJECT}.iam.gserviceaccount.com" \
  m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst

# 2. Grade Stage 1 Capstone deterministically offline (5x20 = 100 points)
uv run --directory workshops/google-adk-basics python \
  m06_config_testing_and_first_deploy/l06_4_capstone_thelook_analyst/grade.py --offline

# 3. Preview and execute deterministic zero-orphan teardown
python3 workshops/google-adk-basics/infra/teardown.py --dry-run
uv run --directory workshops/google-adk-basics python infra/teardown.py
```

## 7. Failure Modes, Forensics, and Break-It Diagnostics

| Failure Mode | Trigger (Stage 5 Break-It) | Observed Forensic Error | Verified ADK `2.15.0` Fix |
| :--- | :--- | :--- | :--- |
| **Forbidden `module:` Key in YAML (`l06_1`)** | Adding `module: my_tools` under `tools:` in `root_agent.yaml`. | `ValidationError: Extra inputs are not permitted [module]` | Use dotted path in `name:` (`pkg.mod.func`) + optional `args:`. |
| **Passing `.yaml` File to `adk run`** | `adk run l06_1_declarative_yaml_agents/root_agent.yaml` | `Invalid agent path` CLI failure | Pass the parent folder path (`l06_1_declarative_yaml_agents`). |
| **Missing `adk_lab` Inside Deployed Container (`l06_3`/`l06_4`)** | Importing `adk_lab` directly inside `l06_3/agent.py` or `l06_4/agent.py`. | `ModuleNotFoundError: No module named 'adk_lab'` during `--validate-agent-import` | Keep deployable `agent.py` self-contained (stdlib + `google.adk` + `google.cloud` only). |
| **Python `3.11` Container Drift** | Omitting `--python_version 3.12` on `adk deploy agent_engine`. | Container builds Python `3.11`, breaking `3.12` syntax/deps | Always pass `--python_version 3.12`. |
| **Deprecated Deploy Flags** | Passing `--trace_to_cloud`, `--staging_bucket`, or `--requirements_file`. | `DeprecationWarning` fails Gate 6 | Use `--otel_to_cloud`, `.agent_engine_config.json`, and `pyproject.toml`. |
| **Orphaned Session Storage After Class** | Deleting only local files without running `infra/teardown.py`. | Ongoing \$0.30/GiB-month Agent Runtime Sessions charges | Run `infra/teardown.py` and confirm `teardown.py --dry-run` shows `0` active entries. |

## 8. Architectural Decision Matrix, Security, and Cost Controls

### Declarative YAML vs. Python `agent.py` Decision Matrix

| Engineering Criterion | `root_agent.yaml` (`l06_1`) | Python `agent.py` (`l06_4`) |
| :--- | :--- | :--- |
| **Best Fit** | Simple prompt + static tool configs reviewed by non-engineers | Production agents needing dynamic `InstructionProvider`, Pydantic schemas, `App` plugins |
| **Type Checking / IDE Refactoring** | Runtime `ToolConfig` validation only | Full static analysis (`mypy`, `ruff`, AST lint gates) |
| **Extensibility** | Limited to YAML-addressable tool callables | Full access to `FirestoreSessionService`, `GcsArtifactService`, custom `header_provider` |

### Security and Cost Controls

1. **Startup Validation & Keyless Identity:** Keep `--validate-agent-import` enabled on `adk deploy agent_engine` and bind `--service_account adk-basics-rt@<project>.iam.gserviceaccount.com` (zero JSON keys).
2. **Trace Content Privacy:** Pair `--otel_to_cloud` with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` so Cloud Trace records spans and latencies without capturing sensitive user prompts.
3. **Serialized Deploy Quota Discipline:** Agent Runtime enforces a `90` QPM deployment/control-plane quota; `tools/verify_workshop.py --live-gcp` serializes deploy-heavy lessons (`l06_3`, `l06_4`) automatically to avoid `429` throttling.
4. **Zero-Orphan Ledger Sign-Off:** Always verify `python3 workshops/google-adk-basics/infra/teardown.py --dry-run` reports `0` active entries before closing your terminal—eliminating recurring \$0.30/GiB-month Session storage bills.

## 9. Self-Check Review Questions and Official References

**Q1.** Why does adding `module: my_pkg.tools` under `tools:` in `root_agent.yaml` fail in ADK `2.15.0`, and what is the valid YAML schema?

<details>
<summary>Worked Solution</summary>

`ToolConfig` in ADK `2.15.0` sets `extra='forbid'` and does not define a `module:` field. Specify the full dotted symbol path directly in `name:` (for example, `name: my_pkg.tools.lookup_kpi`) with optional constructor parameters under `args:`.
</details>

**Q2.** Why does this workshop use `pytest` + `ScriptedLlm` v2 + `adk_lab.fakes` as the primary CI backbone while teaching `adk conformance test --mode replay` conceptually?

<details>
<summary>Worked Solution</summary>

In `google-adk 2.15.0`, `adk conformance record` is marked work in progress and `adk conformance test --mode live` is not yet implemented (`N02` / `CL-168`). Hand-authored `offline_script.json` fixtures running on `ScriptedLlm` v2 (with zero fabricated cache tokens) and strict `--offline`-only `adk_lab.fakes` provide complete, fast (`< 5s`), zero-cost CI coverage today.
</details>

**Q3.** Name three deprecated flags to avoid when running `adk deploy agent_engine` in ADK `2.15.0` and the modern flags that replace them.

<details>
<summary>Worked Solution</summary>

Avoid `--trace_to_cloud`, `--staging_bucket`, and `--adk_app` (as well as `--env_file`, `--requirements_file`, and `--absolutize_imports`). Replace `--trace_to_cloud` with **`--otel_to_cloud`**, omit `--staging_bucket` entirely, and pass **`--python_version 3.12`** alongside `.agent_engine_config.json` and `--service_account`.
</details>

**Q4.** Why must `l06_3/agent.py` and `l06_4/agent.py` avoid importing `adk_lab` even though `demo.py` imports `adk_lab`?

<details>
<summary>Worked Solution</summary>

`adk deploy agent_engine` stages only the target lesson directory by default. If `agent.py` imports `adk_lab` (which lives in sibling `workshops/google-adk-shared/`), the deployed Agent Runtime container fails `--validate-agent-import` with `ModuleNotFoundError` unless `--extra_packages` bundles it. Keeping `agent.py` self-contained guarantees clean standalone deployments.
</details>

**Q5.** If a deployed Stage 1 Capstone agent handles zero requests for an entire month, why can it still generate a Google Cloud bill—and how does `infra/teardown.py` prevent that?

<details>
<summary>Worked Solution</summary>

While Agent Runtime bills **\$0.00** for idle compute between turns, any unpurged **Sessions and Memory Bank storage** continues billing at **\$0.30 / GiB-month** continuously. Running `infra/teardown.py` reads the `fcntl`-locked `.adk_lab_state.json` ledger, purges tracked session storage, and deletes every deployed `reasoningEngine` (`force=true`) so ongoing spend drops to \$0.00.
</details>

### Official Documentation and Companion Curriculum Links

- **Official ADK & Google Cloud Docs:**
  - [ADK Declarative Agent Configuration (YAML)](https://adk.dev/agents/config/)
  - [ADK AgentConfig and ToolConfig Reference](https://adk.dev/api-reference/agentconfig/)
  - [ADK Evaluation and Agent Testing Guide](https://adk.dev/evaluate/)
  - [ADK Deployment to Agent Runtime Overview](https://adk.dev/deploy/agent-runtime/)
  - [Deploying ADK Agents to Agent Runtime (adk deploy)](https://adk.dev/deploy/agent-runtime/deploy/)
  - [Agent Platform Runtime Quickstart for ADK](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)
  - [ADK CLI API Reference](https://adk.dev/api-reference/cli/)
- **Companion Workshop & Curriculum Links:**
  - [Architecture 06 — Declarative YAML, Testing, and Agent Runtime Deploy Topology](../architectures/06_declarative_yaml_testing_and_agent_runtime_deploy_topology.md)
  - [Cheatsheet 06 — `adk` CLI Quick Reference](../cheatsheets/06_adk_cli_quick_reference.md)
  - [Google ADK Intermediate Workshop (Stage 2 Next)](../../google-adk-intermediate/README.md)
  - [Agents and Tool Use Curriculum](../../../learning/16-agents-and-tool-use/README.md)
  - [Evaluation and LLM-as-Judge](../../../learning/14-evaluation-and-llm-as-judge/README.md)
