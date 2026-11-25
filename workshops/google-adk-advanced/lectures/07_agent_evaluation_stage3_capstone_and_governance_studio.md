# Lecture 07 — Systematic Evaluation, Stage 3 Governed Capstone, and Governance Studio

- **Module Alignment:** `m07_quality_and_capstone` + `studio/` (**Governance Studio** on `127.0.0.1:8086`)
- **Lessons Covered:** `l07_1_agent_evaluation_with_adk`, `l07_2_capstone_governed_data_agent` (+ automated `grade.py`), `studio/app.py`
- **Google Cloud Services:** Vertex AI Gemini (`GOOGLE_CLOUD_LOCATION=global`), Vertex AI Agent Runtime & Memory Bank (`GOOGLE_CLOUD_REGION=us-central1`), Regional Model Armor + Cloud DLP (Repo Blueprint Rule), Agent Registry, BigQuery (`thelook_ecommerce` & `agent_analytics.agent_events`), Local FastAPI (`get_fast_api_app` on `127.0.0.1:8086`)
- **Companion Navigation:** [Workshop README](../README.md) | [ADR 07](../architectures/07_evaluation_stage3_capstone_and_governance_studio_topology.md) | [Cheatsheet 07](../cheatsheets/07_live_voice_generative_ui_ambient_and_eval.md) | [Deck 03](../slides/03_zero_trust_governance_multimodal_and_capstone_deck.md)

## 1. Engineering Problem & Production Stakes

Building an enterprise multi-agent system across Modules 01–06 is only half the engineering battle. Shipping it safely into production — and keeping it safe across weekly prompt edits, model upgrades, and schema changes — fails in three predictable ways when evaluation and operational visibility are bolted on as afterthoughts:

1. **Single-Run Evaluation Flakiness and "Vibe-Check" Regressions:** Because LLMs are stochastic even at low temperature, running each golden test case once (`num_runs=1`) produces huge statistical variance (`±15.6` percentage points on a 20-case golden suite at `85%` true pass rate). Teams either ignore red CI builds as "model flakiness" or ship broken prompt edits that silently drop BigQuery read-only filters, skip Cloud DLP redaction, or misroute A2A specialists. Worse, legacy workshop scripts often hardcoded `"PASS / 100%"` strings or reached into unstable private SDK internals instead of invoking ADK `2.15.0`'s public `AgentEvaluator` and `MultiRunConfig`.
2. **Untested Composition Gaps Between Security, Persistence, and Teardown:** Individual unit demos pass in isolation, yet real enterprise failures happen at component seams — a capstone agent forgets `ResumabilityConfig`, skips Cloud DLP before regional Model Armor, sets `RunConfig(max_llm_calls)` too low (`< 20`) for multi-branch tool + A2A flows, or leaks `\$0.30/GiB-month` Sessions and Memory Bank storage after tests finish. A genuine capstone grader (`grade.py`) must test real ADK runtime behavior and real `adk_lab.ledger` teardown round-trips rather than accepting 15-line shortcut scripts.
3. **Opaque Governance Decisions for Compliance and Operations Teams:** Security reviewers and platform SREs cannot audit raw terminal logs to prove that Cloud DLP ran before regional Model Armor on every turn, that global project-wide Floor Settings remained untouched, that the agent uses a creation-locked SPIFFE `AGENT_IDENTITY` with valid Agent Registry bindings, and that `agent_events` captures latency without storing raw PII. Operators need a dedicated, loopback-bound **Governance Studio** (`127.0.0.1:8086`) mounting the exact Stage 3 capstone via ADK's `get_fast_api_app(...)`.

Module 07 unites all seven modules into the **Stage 3 Governed TheLook Data Agent**, verifies release readiness statistically via `AgentEvaluator` + `MultiRunConfig`, grades every pillar via `grade.py`, surfaces live audit telemetry in Governance Studio (`:8086`), and prepares a clean handoff into Stage 4 (`../google-adk-agentcli/README.md`).

## 2. Core Mental Model & First Principles

### Principle 1: Trajectory + Rubric Evaluation Over Multi-Run Trials

Evaluating an enterprise agent requires checking **two independent dimensions** across repeated stochastic trials:
1. **Deterministic Tool Trajectory (`tool_trajectory_avg_score`):** Did the agent invoke the exact expected sequence of tools with valid arguments (e.g., calling read-only BigQuery SQL, never attempting DDL/DML, triggering A2A delegation when margin analysis is requested)?
2. **Semantic & Rubric Quality (`response_match_score` / LLM-as-Judge Rubrics):** Did the final response accurately reflect the grounded numbers, obey currency/region preferences from Memory Bank, and omit masked PII?

Running each golden case $k$ times via `MultiRunConfig(num_runs=k, max_crashed_runs=0)` turns noisy single-shot spot checks into statistically bounded release gates whose 95% confidence-interval half-width shrinks cleanly as $1 / \sqrt{k}$.

### Principle 2: Clean Dependency Injection for Live vs. Offline Capstone Parity

Our Stage 3 capstone `agent.py` enforces two strict architectural principles simultaneously:
- **Zero offline branching and zero `try`/`except` inside `agent.py` (`<= 150` logical lines):** Production agent definitions stay readable, declarative, and directly inspectable by `adk web`.
- **Clean factory injection (`build_capstone_app`):** Exporting `build_capstone_app(*, model_armor_client=None, analytics_enabled=True, tools_override=None) -> App` allows `demo.py`, `grade.py`, and `studio/app.py` to wire live regional Google Cloud clients by default — and inject `adk_lab.fakes` (`FakeModelArmorClient`, `FakeBigQueryClient`, `ScriptedLlm` v2) strictly when `--offline` / `ADK_OFFLINE=1` is active.

### Principle 3: Governance Studio Architecture on `get_fast_api_app`

Rather than re-implementing an HTTP agent runtime from scratch, **Governance Studio** (`workshops/google-adk-advanced/studio/app.py`) builds directly on ADK `2.15.0`'s official `get_fast_api_app(agents_dir=..., web=False, host="127.0.0.1", port=8086)` and layers three read-only compliance views plus an interactive turn-screening tester:
1. **View 1 — Policy Decisions per Turn (`/policies` & `/api/policies`):** Displays turn-by-turn verdicts (`ALLOW`, `DEIDENTIFY_SDP`, `BLOCK_PI`), confirming Cloud DLP ran **before** regional Model Armor (**repository blueprint rule**), showing regional REP endpoint `modelarmor.us-central1.rep.googleapis.com`, and proving `floor_settings_mutated == False`.
2. **View 2 — Identity & Registry Bindings (`/identity`):** Displays the creation-locked `AGENT_IDENTITY` SPIFFE principal URI, zero-static-key posture, and active Agent Registry (`v1`) source-to-target URN bindings (`urn:agent:...` -> `urn:mcp:...`).
3. **View 3 — `agent_events` Telemetry Timeline (`/events`):** Surfaces structured latency and event rows from the 17-column `BigQueryAgentAnalyticsPlugin` schema while verifying `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.

Every interactive banner uses accessible inline HTML (`<div role="status" aria-live="polite">` / `role="alert"`) — zero native browser blocking dialogs (`alert`, `confirm`, `prompt`) — and runs strictly on loopback `127.0.0.1:8086`.

## 3. Intuition & One Worked Quantitative Example

### Operational Sizing Rule: Multi-Run Confidence Tightening vs. Eval Release Cost

For a golden evaluation suite of $M$ test cases with true pass rate $p$, evaluating every case $k$ independent times (`MultiRunConfig(num_runs=k)`) yields $M \cdot k$ trials, reducing the 95% pass-rate confidence-interval half-width proportionally to $1 / \sqrt{k}$ while scaling token cost linearly in $k$:

```python
import math

def eval_ci_and_cost(cases: int, num_runs: int, pass_rate: float = 0.85,
                     agent_usd: float = 0.00405, judge_usd: float = 0.0010125) -> tuple[float, float]:
    """Return (95% CI half-width in percentage points, total USD) for MultiRunConfig."""
    half_width_pp = 1.96 * math.sqrt(pass_rate * (1.0 - pass_rate) / (cases * num_runs)) * 100.0
    total_usd = cases * num_runs * (agent_usd + judge_usd)
    return round(half_width_pp, 2), round(total_usd, 3)
```

For deeper statistical evaluation theory and OpenTelemetry observability foundations, study [`learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) and [`learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb`](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb).

### Worked Numerical Calculation (`MultiRunConfig` on `20` Golden TheLook Cases, `gemini-3.8-flash`)

Using verified `adk_lab/pricing.json` (`2026-11-24`) rates for `gemini-3.8-flash` (`\$0.75` input / `\$3.75` output per 1M tokens) over **`M = 20` golden cases** at an **`85%` (`0.85`) true pass rate**:

1. **Per-Trial Agent Inference Cost (`2,400` in / `600` out tokens):**
   - `(2,400 * 0.75 + 600 * 3.75) / 1,000,000 = (1,800 + 2,250) / 1,000,000` = **`\$0.00405`** per agent trial.
2. **Per-Trial LLM-as-Judge Rubric Cost (`600` in / `150` out tokens):**
   - `(600 * 0.75 + 150 * 3.75) / 1,000,000 = (450 + 562.5) / 1,000,000` = **`\$0.0010125`** per judge call.
3. **Combined Per-Trial Spend:** `\$0.00405 + \$0.0010125` = **`\$0.0050625`** per evaluated trial.

Compare release-gate reliability across `k = 1, 3, 5, 10` runs:

| `MultiRunConfig(num_runs=k)` | Total Trials (`20 * k`) | 95% CI Half-Width (`pp`) | Tightening Factor (`sqrt(k)`) | Release-Gate Cost (`USD`) | Verdict |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **`k = 1`** | `20` | `±15.6 pp` | `1.00x` | `\$0.10` | Too noisy — false CI rollbacks |
| **`k = 3`** | `60` | `±9.0 pp` | `1.73x` | `\$0.30` | Acceptable for PR inner loop |
| **`k = 5`** | **`100`** | **`±7.0 pp`** | **`2.24x`** | **`\$0.51`** | **Recommended release-candidate gate** |
| **`k = 10`** | `200` | `±4.9 pp` | `3.16x` | `\$1.01` | High-stakes model migration gate |

At **`k = 5`**, you shrink statistical uncertainty by **`2.24x`** (`sqrt(5)`) for roughly fifty cents (`\$0.51`) per release candidate — and the right-hand panel of Chart 07 confirms the full Stage 3 governed turn executes in **`893 ms`** median end-to-end latency (`38 ms` Gateway/Identity + `102 ms` DLP & regional Model Armor + `85 ms` Memory Bank preload + `640 ms` BQ/A2A specialist + `28 ms` `agent_events` flush).

![Module 07: Multi-Run Evaluation Statistical Tightening vs Cost and Stage 3 Studio Telemetry](../assets/07_stage3_capstone_eval_variance_and_studio_telemetry.png)

## 4. ADK `2.15.0` Internals & API Surface

### 4.1 Public Evaluation API (`l07_1`)

Always import strictly from ADK `2.15.0`'s public evaluation modules — never reach into private internal facade classes:

| Class / Method | Exact ADK `2.15.0` Import | Key Fields & Contract |
| :--- | :--- | :--- |
| **`AgentEvaluator`** | `google.adk.evaluation.agent_evaluator` | `await AgentEvaluator.evaluate_eval_set(agent_module=..., eval_set=..., eval_config=..., num_runs=...)`; raises `AssertionError` on any trajectory or rubric regression |
| **`MultiRunConfig`** | `google.adk.evaluation.eval_config` | Public fields: `num_runs`, `max_crashed_runs`, `cross_run_scoring`, `cross_run_scoring_by_metric`, `cross_run_criteria`, `custom_methods` |
| **`EvalConfig`** | `google.adk.evaluation.eval_config` | Combines metric thresholds (`tool_trajectory_avg_score`, `response_match_score`, custom rubric criteria) with `multi_run_config` |

### 4.2 FastAPI Mounting & Starlette `TestClient` Subtlety (`studio/app.py`)

`get_fast_api_app` (`google.adk.cli.fast_api`) returns a configured FastAPI application mounting your `agents_dir` cleanly. Verified directly in ADK `2.15.0` (`fast_api.py` and `api_server.py`):
- Passing `bind_host="127.0.0.1"` activates ADK's DNS-rebinding middleware, which **rejects** Starlette `TestClient`'s default `Host: testserver` header during automated pytest runs!
- **Canonical Production + Testable Pattern:** Inside `studio/app.py:create_app()`, pass `web=False, host="127.0.0.1", port=8086` and leave **`bind_host=None`** so `TestClient` (`tests/test_studio.py`) returns `HTTP 200`, while `main()` launches `uvicorn.run(app, host="127.0.0.1", port=8086)` to enforce loopback binding strictly on the network socket.
- Expose **`GET /health`** (avoiding Cloud Run reserved platform health paths) returning JSON metadata (`status`, `service`, `host`, `port`, `mounted_agent`, `mode`).

### 4.3 Hardened Anti-Cheater Capstone Grader (`grade.py`)

A rigorous capstone grader prevents shortcut implementations from scoring `100/100`:
1. **Structural AST & ADK Runtime Verification:** Rejects dummy or 15-line zero-ADK files (`< 100`, `rc=1`) by importing the target module, verifying real `App` / `BaseAgent` / `ModelArmorPlugin` / `BigQueryAgentAnalyticsPlugin` composition, and enforcing `agent.py <= 150` logical lines with zero `try`/`except` and zero offline branching.
2. **Behavioral Governance Assertions:** Runs deterministic turns asserting (a) Cloud DLP masks PII **before** regional Model Armor (`repo blueprint rule`), (b) prompt injection is blocked fail-closed, (c) BigQuery read-only guardrails reject DDL/DML, (d) `event.is_final_response()` emits grounded KPI output, and (e) `floor_settings_mutated is False`.
3. **Isolated Ledger Teardown Round-Trip:** Overrides `ADK_LAB_LEDGER_PATH` to a temporary path, executes real `record_resource(...)` -> `teardown_owner(...)`, and asserts `0` active entries remain afterward.

## 5. Google Cloud Reference Architecture & Dataflow

```mermaid
flowchart TD
    OP["Platform Engineer / Auditor<br/>(Cloudtop Browser -> 127.0.0.1:8086)"]

    subgraph Stage3["Stage 3 Capstone: TheLook Governed Data Agent (l07_2)"]
        APP["ADK 2.15.0 App (build_capstone_app)<br/>Resumability + ContextCache +<br/>ToolCallIntegrityPlugin + BigQueryAgentAnalyticsPlugin"]
        GUARD["Defense-in-Depth Guardrails<br/>1. Cloud DLP De-ID (Repo Blueprint Rule)<br/>2. Regional ModelArmorPlugin + 2-Gap Callback"]
        SERVICES["Managed Backends<br/>VertexAiSessionService · Memory Bank<br/>Read-Only BigQuery · RemoteA2aAgent · AGENT_IDENTITY"]
    end

    subgraph ReleaseGate["Automated Quality & Grading (l07_1 + grade.py)"]
        EVAL["AgentEvaluator + MultiRunConfig (k=5)<br/>(thelook_eval.evalset.json -> ~$0.51/RC)"]
        GRADE["Anti-Cheater grade.py (100 Points)<br/>+ Isolated ADK_LAB_LEDGER_PATH Round-Trip"]
    end

    subgraph Studio["Governance Studio (studio/app.py, 127.0.0.1:8086)"]
        API["get_fast_api_app(web=False, host='127.0.0.1', port=8086)<br/>/health · / · /api/policies/screen"]
        VIEWS["3 Audit Views (0 Native Dialogs)<br/>/policies · /identity · /events"]
    end

    OP --> API
    API --> VIEWS
    API --> GUARD
    GUARD --> APP
    APP <--> SERVICES
    APP -->|"agent_events (17 cols)"| VIEWS
    EVAL --> APP
    GRADE --> APP
```

### Release-Gate to Governance Studio Audit Sequence

```mermaid
sequenceDiagram
    participant CI as Release Engineer / CI
    participant Eval as AgentEvaluator (MultiRunConfig k=5)
    participant Cap as Stage 3 Capstone (l07_2)
    participant Studio as Governance Studio (127.0.0.1:8086)
    participant Ledger as adk_lab.teardown (infra/teardown.py)

    CI->>Eval: evaluate_eval_set(thelook_eval.evalset.json, num_runs=5)
    Eval->>Cap: Execute 100 stochastic trials (20 cases x 5 runs)
    Cap-->>Eval: Trajectories + grounded answers (event.is_final_response())
    Eval-->>CI: Pass rate >= threshold (+/-7.0 pp 95% CI, 0 crashed runs)
    CI->>Studio: POST /api/policies/screen + GET /policies, /identity, /events
    Studio-->>CI: Verified DLP-first verdicts, SPIFFE bindings & agent_events timeline
    CI->>Ledger: python infra/teardown.py && python infra/teardown.py --dry-run
    Ledger-->>CI: 0 active ledger entries (Sessions & Memory Bank storage purged)
```

## 6. Annotated Production Code Walkthrough

### 6.1 Multi-Run Evaluation Gate (`l07_1`)

```python
from pathlib import Path
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_config import EvalConfig, MultiRunConfig
from google.adk.evaluation.eval_set import EvalSet


async def run_release_candidate_eval(evalset_path: Path, num_runs: int = 5) -> None:
    """Gate Stage 3 release candidates with multi-run trajectory and rubric thresholds."""
    eval_set = EvalSet.model_validate_json(evalset_path.read_text(encoding="utf-8"))
    eval_cfg = EvalConfig(
        criteria={
            "tool_trajectory_avg_score": 1.0,
            "response_match_score": 0.80,
        },
        multi_run_config=MultiRunConfig(
            num_runs=num_runs,
            max_crashed_runs=0,
        ),
    )
    await AgentEvaluator.evaluate_eval_set(
        agent_module="m07_quality_and_capstone.l07_2_capstone_governed_data_agent",
        eval_set=eval_set,
        eval_config=eval_cfg,
        num_runs=num_runs,
    )
```

### 6.2 Stage 3 Capstone Composition Factory (`l07_2/agent.py`)

```python
import os
from google.adk.agents import LlmAgent
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps import App, ResumabilityConfig
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.models.google_llm import Gemini
from google.adk.plugins import BigQueryAgentAnalyticsPlugin, ToolCallIntegrityPlugin


def build_capstone_app(
    *,
    model_armor_client=None,
    analytics_enabled: bool = True,
    tools_override=None,
) -> App:
    """Assemble Stage 3 Governed TheLook Data Agent cleanly with DI support for tests & Studio."""
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "your-gcp-project-id")
    region = os.getenv("GOOGLE_CLOUD_REGION", "us-central1")
    model_loc = os.getenv("GEMINI_MODEL_LOCATION", "global")

    root_agent = LlmAgent(
        name="thelook_stage3_governed_agent",
        model=Gemini(model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"), client_kwargs={"location": model_loc}),
        instruction="Answer TheLook revenue and policy questions using read-only governed tools only.",
        tools=tools_override if tools_override is not None else [query_thelook_kpis_readonly],
        after_tool_callback=dlp_deidentify_before_model_armor_callback,  # Repo blueprint rule
    )

    plugins = [
        ToolCallIntegrityPlugin(secret_key=os.getenv("ADK_TOOL_HMAC_KEY", "dev-rotation-key").encode("utf-8")),
        ModelArmorPlugin(
            config=ModelArmorConfig(
                prompt_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-prompt",
                response_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-response",
                tool_output_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-tool",
                block_on_screening_failure=True,
                deidentify_sensitive_data=False,
            ),
            client=model_armor_client,
        ),
    ]
    if analytics_enabled:
        plugins.append(BigQueryAgentAnalyticsPlugin(project_id=project_id, dataset_id="agent_analytics"))

    return App(
        name="thelook_stage3_governed_capstone",
        root_agent=root_agent,
        context_cache_config=ContextCacheConfig(min_tokens=4096, ttl_seconds=1800),
        resumability_config=ResumabilityConfig(is_resumable=True),
        plugins=plugins,
    )
```

### 6.3 Golden Evaluation Dataset Schema (`thelook_eval.evalset.json`)

Every ADK `2.15.0` evaluation case locks both expected tool calls (`expected_tool_use`) and expected semantic response criteria so regressions cannot slip past CI:

```json
{
  "eval_set_id": "thelook_stage3_release_gate",
  "name": "TheLook Governed Stage 3 Golden Suite",
  "eval_cases": [
    {
      "eval_id": "case_01_emea_margin_readonly",
      "conversation": [
        {
          "user_content": {
            "role": "user",
            "parts": [{"text": "Report Q4 EMEA outerwear revenue and return rate."}]
          },
          "intermediate_data": {
            "tool_uses": [
              {
                "name": "query_thelook_kpis_readonly",
                "args": {"region": "EMEA", "category": "Outerwear & Coats"}
              }
            ]
          },
          "final_response": {
            "role": "model",
            "parts": [{"text": "Q4 EMEA Outerwear revenue and return rate summary grounded in thelook_ecommerce."}]
          }
        }
      ]
    }
  ]
}
```

### 6.4 Governance Studio Mounting, Accessible Inline Banners & CLI (`studio/app.py`)

Governance Studio mounts `l07_2_capstone_governed_data_agent` via `get_fast_api_app(..., web=False, host="127.0.0.1", port=8086)` while leaving `bind_host=None` inside `create_app()` so Starlette `TestClient` receives `HTTP 200`, and serves accessible inline banners (`role="status"` / `role="alert"`) with zero native browser dialogs:

```python
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from google.adk.cli.fast_api import get_fast_api_app

STUDIO_HOST = "127.0.0.1"
STUDIO_PORT = 8086


def create_app(*, agents_dir: Path | None = None) -> FastAPI:
    app = get_fast_api_app(
        agents_dir=str(agents_dir or CAPSTONE_AGENT_DIR),
        web=False,
        session_service_uri="memory://",
        artifact_service_uri="memory://",
        memory_service_uri="memory://",
        use_local_storage=False,
        host=STUDIO_HOST,
        port=STUDIO_PORT,
    )

    @app.get("/health")
    def health() -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "service": "governance-studio",
                "host": STUDIO_HOST,
                "port": STUDIO_PORT,
                "mounted_agent": "l07_2_capstone_governed_data_agent",
            }
        )

    return app
```

```bash
# 1. Verify Governance Studio routes, loopback binding, and zero native browser dialogs
workshops/google-adk-advanced/.venv/bin/pytest workshops/google-adk-advanced/tests/test_studio.py -q

# 2. Launch Governance Studio strictly on loopback (127.0.0.1:8086)
ADK_OFFLINE=1 uv run --directory workshops/google-adk-advanced python -m studio.app

# 3. Grade Stage 3 Capstone (exercise.py must fail < 100; solution.py must pass 100/100)
uv run --directory workshops/google-adk-advanced python m07_quality_and_capstone/l07_2_capstone_governed_data_agent/grade.py --offline --target solution.py

# 4. Run zero-orphan teardown and verify 0 active ledger entries
uv run --directory workshops/google-adk-advanced python infra/teardown.py
python3 workshops/google-adk-advanced/infra/teardown.py --dry-run
```

### 6.5 Ordered 10-Category `adk_lab.teardown` Priority Matrix

To prevent orphaned dependencies and silent `\$0.30/GiB-month` storage bills, `adk_lab.teardown` deletes `fcntl.flock`-tracked ledger entries strictly in dependency-safe order:

| Teardown Priority | Resource Category | Why This Order Matters |
| :---: | :--- | :--- |
| **10–20** | Vertex AI Context Caches & Regional Model Armor Templates | Eliminates active cache TTL fees and ephemeral templates (zero global floor mutation) |
| **30–40** | Eventarc Triggers / Buses & Pub/Sub Subscriptions / Topics | Stops inbound ambient push triggers before removing downstream services |
| **50–60** | Cloud Run Services & Agent Registry Entries / Bindings | Removes serving endpoints and cleans up `services/*` / `bindings/*` |
| **70–90** | Sessions, Memory Bank Entries & Firestore Session Docs | **Purges `\$0.30/GiB-month` storage BEFORE deleting the Reasoning Engine!** |
| **100–120** | Vertex AI Reasoning Engines & Temporary BigQuery Tables / GCS Prefixes | Tears down Agent Runtime compute containers and temporary datasets |
| **130–140** | Optional Spanner Databases & Instances (when `enable_spanner=true`) | Prevents `~\$65.70/month` provisioned Spanner drift if trial expired |

### 6.6 Stage 3 `grade.py` 100-Point Rubric & Governance Studio JSON Contract

| Grading Pillar (`grade.py`) | Weight | Behavioral & Structural Verification |
| :--- | :---: | :--- |
| **1. Real ADK `App` & Simplicity Budget** | `20 pts` | Imports real `build_capstone_app` (`agent.py <= 150` logical lines, `0` `try`/`except`, `0` offline branching); rejects zero-ADK shortcuts |
| **2. Durable Resumability & Caching** | `15 pts` | Verifies `ResumabilityConfig(is_resumable=True)` and `ContextCacheConfig(min_tokens >= 4096)` |
| **3. Plugins (`ToolCallIntegrity` + `agent_events`)** | `20 pts` | Verifies HMAC stamping/verification and `BigQueryAgentAnalyticsPlugin` targeting `agent_events` |
| **4. Zero-Trust DLP-First + Regional Model Armor** | `25 pts` | Verifies Cloud DLP runs before regional Model Armor (repo blueprint rule), blocks prompt injection, and leaves `floor_settings_mutated == False` |
| **5. Read-Only BigQuery + Isolated Ledger Round-Trip** | `20 pts` | Verifies read-only SQL allowlist, `event.is_final_response()`, and temporary `ADK_LAB_LEDGER_PATH` `record_resource` -> `teardown_owner` (`0` active entries) |

Governance Studio's `GET /api/policies` JSON endpoint exposes machine-readable audit state verified by `tests/test_studio.py`:

```json
{
  "repo_rule": "Cloud DLP de-identification runs BEFORE Regional Model Armor screening",
  "regional_endpoint": "modelarmor.us-central1.rep.googleapis.com",
  "floor_settings_mutated": false,
  "decisions": [
    {"turn": 1, "dlp_findings": 1, "model_armor_verdict": "ALLOW_AFTER_DEID"},
    {"turn": 2, "dlp_findings": 0, "model_armor_verdict": "BLOCK_PROMPT_INJECTION"}
  ]
}
```

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

| Failure Mode | Symptom Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- | :--- |
| **Eval gate misses regression (`l07_1` Break-It)** | Broken agent passes `l07_1` silently | Hardcoded mock score instead of real `AgentEvaluator.evaluate_eval_set(...)` | Execute real `AgentEvaluator` with golden regression case asserting `AssertionError` |
| **Studio `TestClient` returns `421` / `403`** | `tests/test_studio.py` fails on `GET /health` | Passed `bind_host="127.0.0.1"` to `get_fast_api_app()` inside `create_app()` | Leave `bind_host=None` inside `create_app()` and bind `127.0.0.1` in `uvicorn.run()` |
| **Web safety gate fails on `studio/`** | Gate 4 Check 12 flags JS/HTML error | Used native browser `alert()` / `confirm()` / `prompt()` or non-loopback `host=` | Replace dialogs with inline `<div role="status">` / `role="alert"` banners and bind `127.0.0.1:8086` |
| **Capstone grader accepts stub file** | Weak grader gives `100/100` to minimal stub | Checked only file existence or printed string | Enforce real ADK `App` inspection, DLP-first + Model Armor behavior checks, and ledger round-trip |
| **Multi-agent capstone aborts mid-turn (`L4`)** | `MaxLlmCallsExceeded` on live smoke | `RunConfig(max_llm_calls)` set too low (`< 20`) | Set `RunConfig(max_llm_calls >= 20)` across capstone & Studio invocations |
| **Stale pricing estimate warning** | `adk_lab.usage` logs staleness notice | `adk_lab/pricing.json` entry `retrieved_date` older than `90` days | Refresh dated entries from official Vertex AI pricing docs and update `retrieved_date` |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Operational Goal | Recommended Mechanism | FinOps & Governance Guarantee |
| :--- | :--- | :--- |
| **PR inner-loop quality check** | `AgentEvaluator` + `MultiRunConfig(num_runs=3)` (`\$0.30`) | Fast trajectory regression detection in `< 30 s` |
| **Release-candidate promotion gate** | `AgentEvaluator` + `MultiRunConfig(num_runs=5)` (`\$0.51`) | `2.24x` tighter 95% CI (`±7.0 pp`) with `max_crashed_runs=0` |
| **Operator compliance & audit UI** | Governance Studio (`studio/app.py` on `127.0.0.1:8086`) | Loopback-only, `/health` probe, inline banners (`0` native dialogs), `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` |
| **Zero-orphan FinOps closure** | `infra/teardown.py` + `fcntl.flock` ledger | Purges Sessions & Memory Bank (`\$0.30/GiB-month`), regional Model Armor templates, context caches, Pub/Sub, and engines |

### Handoff to Stage 4 (`workshops/google-adk-agentcli/`)

With Stage 3 verified end-to-end — durable `BaseAgent` cascades, enterprise protocols, context caching & PT burndown, managed Sessions/Memory/RAG/Data Agents, zero-trust Identity/Registry/Gateway/Model Armor, multimodal Live/A2UI/Ambient agents, multi-run evaluation, and Governance Studio (`:8086`) — you are ready for **Stage 4: Production Lifecycle with Agents CLI** ([`workshops/google-adk-agentcli/README.md`](../../google-adk-agentcli/README.md)), adding spec-driven `agents-cli` scaffolding, GEPA prompt optimization, Workload Identity Federation CI/CD, multi-target Agent Runtime/Cloud Run/GKE deployment, and the FinOps **Ops Console (`127.0.0.1:8087`)**.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Review Questions

1. **Statistical Release Gating:** You expand your golden suite from `20` cases to `40` cases and run `MultiRunConfig(num_runs=5)` at `85%` pass rate (`\$0.0050625` per trial on `gemini-3.8-flash`). What are the new 95% CI half-width and total USD cost per release candidate?

<details>
<summary>Worked Solution</summary>

Total trials = `40 * 5 = 200` (identical trial count to `20` cases × `10` runs!):
- 95% CI half-width: `1.96 * sqrt(0.85 * 0.15 / 200) * 100` = **`±4.95 pp`**.
- Total release-candidate eval cost: `200 * \$0.0050625` = **`\$1.01`**.

</details>

2. **Governance Studio `TestClient` Fix:** Why does setting `bind_host="127.0.0.1"` inside `get_fast_api_app(...)` break `tests/test_studio.py`, and how do you preserve strict loopback security without breaking `TestClient`?

<details>
<summary>Worked Solution</summary>

ADK's `get_fast_api_app(..., bind_host="127.0.0.1")` enables DNS-rebinding protection that rejects Starlette `TestClient`'s synthetic `Host: testserver` request header. Leave `bind_host=None` inside `create_app()` (passing `host="127.0.0.1", port=8086, web=False`) so `TestClient` receives `HTTP 200`, while `uvicorn.run(app, host="127.0.0.1", port=8086)` binds the real server socket exclusively to loopback.

</details>

3. **Capstone Dependency Injection:** Why does `l07_2/agent.py` export `build_capstone_app(*, model_armor_client=None, ...)` instead of checking `if "--offline" in sys.argv:` directly inside `agent.py`?

<details>
<summary>Worked Solution</summary>

Workshop Gate 4 enforces zero offline branching, zero `try`/`except`, and `<= 150` logical lines inside capstone `agent.py` so the deployed agent code never ships mock fallbacks to production. Exporting a clean factory function lets `demo.py`, `grade.py`, and `studio/app.py` inject `adk_lab.fakes` strictly under `--offline` while keeping `agent.py` 100% live-clean.

</details>

4. **End-of-Workshop FinOps Verification:** After live smoke tests pass on `l07_2`, which single command proves zero ephemeral cloud resources remain tracked and why is purging Sessions and Memory Bank mandatory even though idle Agent Runtime compute is free?

<details>
<summary>Worked Solution</summary>

Run `python3 workshops/google-adk-advanced/infra/teardown.py --dry-run` after `infra/teardown.py` and confirm **`0` active ledger entries**. Even though idle Agent Runtime compute is unbilled, **Sessions and Memory Bank storage incur `\$0.30/GiB-month` indefinitely** until explicitly purged.

</details>

### Official References & Go Deeper

- [ADK Agent Evaluation Guide](https://adk.dev/evaluate/)
- [ADK BigQuery Agent Analytics Integration](https://adk.dev/integrations/bigquery-agent-analytics/)
- [ADK Model Armor Integration](https://adk.dev/integrations/model-armor/)
- [ADK Agent Registry Integration](https://adk.dev/integrations/agent-registry/)
- [ADK Agent Identity Integration](https://adk.dev/integrations/agent-identity/)
- **Next Workshop Stage:** [`workshops/google-adk-agentcli/README.md`](../../google-adk-agentcli/README.md)
- **First-Principles Learning Track:** [`learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb`](../../../learning/14-evaluation-and-llm-as-judge/04_agent_and_trajectory_evals.ipynb) · [`learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb`](../../../learning/18-guardrails-security-and-llmops/04_observability_with_opentelemetry.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
