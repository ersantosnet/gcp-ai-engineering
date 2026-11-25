# Lecture 01 — Spec-Driven Scaffolding, Open Agent Skills & The Inner Development Loop

- **Module Alignment:** `m01_spec_driven_scaffolding`
- **Lessons Covered:** `l01_1_skills_and_environment`, `l01_2_spec_and_scaffold_prototype`, `l01_3_development_inner_loop`
- **Google Cloud Services:** Vertex AI (`GOOGLE_CLOUD_LOCATION=global` for GA Gemini 3.x/4; `GOOGLE_CLOUD_REGION=us-central1` for regional services), BigQuery (`bigquery-public-data.thelook_ecommerce`), Application Default Credentials (ADC)
- **Toolchain Baseline:** Python `3.12` + `uv` + `google-adk==2.15.0` + `google-agents-cli==1.15.0`
- **Companion Navigation:** [Workshop README](../README.md) | [Lectures Index](./README.md) | [Architecture 01](../architectures/01_spec_skills_and_inner_loop_topology.md) | [Cheatsheet 01](../cheatsheets/01_agents_cli_command_matrix.md) | [Slide Deck 01](../slides/01_scaffolding_skills_and_quality_flywheel_deck.md)

## 1. Engineering Problem & Production Stakes

By the end of Stages 1 through 3 of the Google ADK track, you have designed a governed **TheLook Analyst** agent capable of querying `bigquery-public-data.thelook_ecommerce`, running deterministic ADK `2.15.0` `Workflow` graphs, filtering PII through Cloud DLP and regional Model Armor, and streaming telemetry into BigQuery. Yet when platform teams try to move that working Python script from a solo prototype into a multi-engineer production repository, three operational failure modes repeatedly stall delivery before the first pull request ever merges.

### Failure Mode 1 — Context Window Bloat & Stale Boilerplate in AI Coding Assistants

Engineering teams increasingly pair human engineers with AI coding assistants (Google Antigravity, Claude Code, Cursor, Windsurf, Codex) to build ADK services. Without a structured skill-loading mechanism, teams either rely on raw pre-training memory — which hallucinates deprecated ADK 1.x symbols and obsolete CLI flags — or paste tens of thousands of tokens of full documentation into every prompt. Loading seven full ADK lifecycle guides eagerly injects roughly `24,500` tokens of boilerplate on every single conversational turn. Over a 40-turn implementation session, eager injection burns nearly one million input tokens purely on scaffolding instructions, drives up response latency, and dilutes attention away from the actual BigQuery SQL and business rules in the prompt.

### Failure Mode 2 — Premature Infrastructure Lock-In vs. Unrepeatable Prototypes

A second failure mode sits at the opposite ends of the scaffolding spectrum:

- **Over-engineering Day 1:** Teams copy a 40-file production template containing Terraform VPCs, GKE manifests, Cloud Build triggers, and IAM bindings before proving that the agent's BigQuery tools even answer executive revenue questions accurately. When the tool contract changes in week one, engineers spend days rewriting dead infrastructure files.
- **Under-engineering Day 1:** Teams hack together an ad-hoc `agent.py` script with no `pyproject.toml`, no manifest, no evaluation directory, and hardcoded local environment paths. Weeks later, promoting that script to Cloud Run or Vertex AI Agent Runtime forces a complete rewrite of package layout, imports, and container entry points.

### Failure Mode 3 — Slow Inner-Loop Iteration & Accidental Credential Exposure

When every prompt edit requires manually rebuilding a container or cold-booting a fresh Python interpreter and ADK server (`~2.8s` per invocation), engineers stop testing multi-turn follow-up queries interactively. Worse, developers running local web UIs on shared Cloudtop or container workspaces frequently copy wildcard `0.0.0.0` host bindings from generic tutorials or paste raw API keys into tracked files, exposing unauthenticated agent endpoints across a network interface or risking secret commits.

Module 01 resolves all three failure modes with an opinionated, verifiable engineering assembly line built around **`google-agents-cli==1.15.0`** and the open **Agent Skills standard (`agentskills.io`)**.

## 2. Core Mental Model & First Principles

Understanding `agents-cli` requires separating **four distinct engineering layers** that teams often blur together:

1. **The Skill Delivery Plane (`agentskills.io` + `npx skills`):** Coding-assistant methodology is packaged as versioned directories containing a `SKILL.md` file with compact YAML frontmatter and optional on-demand `references/` documents. Rather than dumping every rule into system context at startup, assistants apply **3-Tier Progressive Disclosure**:
   - **Level 1 (Metadata Index):** Only the YAML `name` and `description` (~50 tokens per skill) load when a session begins.
   - **Level 2 (Active Methodology):** When the engineer's task matches a skill trigger (such as scaffolding a prototype or writing evaluation configs), the assistant reads that specific `SKILL.md` body (~3,500 tokens).
   - **Level 3 (Deep References):** Schema specifications, CLI option matrices, and edge-case tables load only when the active `SKILL.md` points to them.
2. **The Phase 0 Spec Gate (`.agents-cli-spec.md`):** Before running any code generator, the engineer and coding assistant freeze a short, human-reviewed specification capturing five concrete facts: (a) domain persona and boundary (TheLook e-commerce KPI analyst), (b) exact tools and data sources (`bigquery-public-data.thelook_ecommerce` read-only queries with `maximum_bytes_billed`), (c) active model and location split (`gemini-3.8-flash` on `global`, compute on `us-central1`), (d) non-negotiable security constraints (`ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, zero static keys), and (e) measurable evaluation metrics for Module 02.
3. **The Single Declarative Project Contract (`reference_app/` + `agents-cli-manifest.yaml`):** Unlike Stages 1–3 where each lesson introduces an isolated `agent.py`, production teams evolve **one codebase** across the entire software lifecycle. In `workshops/google-adk-agentcli/`, the agent lives once in `reference_app/` alongside `agents-cli-manifest.yaml`. Every lesson in `m01`–`m05` executes `agents-cli` against an isolated temporary copy of `reference_app/` so you observe real scaffolding, linting, evaluation, enhancement, and deployment transitions without corrupting the committed baseline.
4. **The Fast Loopback Inner Loop (`playground`, `run --start-server`, `lint`):** Rapid engineering feedback depends on three local primitives strictly bound to `127.0.0.1`: visual event inspection (`playground`), persistent-server CLI execution (`run --start-server`), and zero-cost static analysis (`lint`) running before any billable Vertex AI call.

### Prototype-First Lifecycle Invariant

```text
Phase 0 Spec (.agents-cli-spec.md)
   -> Prototype Scaffold (agents-cli scaffold create --prototype)
   -> Fast Loopback Inner Loop (playground / run --start-server / lint)
   -> Quality Flywheel & GEPA (Module 02)
   -> In-Place Enhancement & Terraform/WIF (Module 03 — zero app/agent.py rewrite!)
   -> Multi-Target Deploy & Day-2 Operations (Modules 04–05)
```

Notice the critical architectural inversion: infrastructure complexity is **deferred until after** the agent passes automated evaluation criteria, yet the prototype's directory layout and `agents-cli-manifest.yaml` are structured from minute one so `agents-cli scaffold enhance` can layer Dockerfiles, Terraform, and CI/CD cleanly in place.

### Open Agent Skill Directory Anatomy (`agentskills.io`)

Every skill installed by `agents-cli setup` under `~/.agents/skills/` follows the portable open-standard directory layout so the same methodology works identically across coding assistants without vendor lock-in:

```text
~/.agents/skills/
├── google-agents-cli-workflow/
│   ├── SKILL.md                  # Level 1 YAML frontmatter (~50 tok) + Level 2 body (~3,500 tok)
│   └── references/               # Level 3 deep references loaded only when cited
│       └── lifecycle-checklist.md
├── google-agents-cli-scaffold/
│   └── SKILL.md
├── google-agents-cli-adk-code/
│   └── SKILL.md
├── google-agents-cli-eval/
│   └── SKILL.md
├── google-agents-cli-deploy/
│   └── SKILL.md
├── google-agents-cli-publish/
│   └── SKILL.md
└── google-agents-cli-observability/
    └── SKILL.md
```

Inside each `SKILL.md`, the Level 1 YAML frontmatter acts as a semantic router:

```yaml
---
name: google-agents-cli-scaffold
description: >-
  Use when creating a new ADK project with agents-cli scaffold create,
  promoting a prototype with scaffold enhance, or merging upstream template
  updates with scaffold upgrade. Do NOT use for evaluation or deploy commands.
---
```

Including explicit negative triggers (`Do NOT use for ...`) prevents false-positive skill activation during unrelated turns, keeping active working memory tightly scoped to the engineering task at hand.

## 3. Intuition & One Worked Quantitative Example

Two concrete operational equations govern Module 01: **Progressive Disclosure token savings** for AI coding assistants, and **persistent-server startup amortization** during inner-loop CLI testing.

### Operational Formulas

For $K$ installed Agent Skills of full size $T_{\text{full}}$ tokens with Level 1 frontmatter size $T_{L1}$ tokens across $N_{\text{turns}}$ coding turns (where $1$ active skill loads per turn), total input token spend is:

$$T_{\text{eager}} = K \cdot T_{\text{full}} \cdot N_{\text{turns}}, \qquad T_{\text{prog}} = (K \cdot T_{L1} + T_{\text{full}}) \cdot N_{\text{turns}}$$

Similarly, over $M$ sequential CLI prompt iterations with cold-start overhead $t_{\text{cold}}$ and warm server reuse overhead $t_{\text{warm}}$, cumulative startup latency saved by `--start-server` is:

$$\Delta t_{\text{saved}} = (t_{\text{cold}} - t_{\text{warm}}) \cdot (M - 1) \approx (t_{\text{cold}} - t_{\text{warm}}) \cdot M$$

### Concise Python Verification (`pricing.json` Grounded)

```python
eager_tok = 7 * 3_500 * 40
prog_tok = (7 * 50 + 3_500) * 40
savings_pct = (1 - prog_tok / eager_tok) * 100
usd_eager, usd_prog = (eager_tok / 1e6) * 0.75, (prog_tok / 1e6) * 0.75
latency_saved_s = (2.8 - 0.45) * 30
print(f"Savings: {savings_pct:.1f}% (\${usd_eager:.4f} -> \${usd_prog:.4f}); saved {latency_saved_s:.1f}s")
```

### Worked Numerical Calculation (TheLook Stage 4 Session)

1. **Progressive Disclosure Token Budget (`gemini-3.8-flash` input rate `\$0.75 / 1M` tokens from `adk_lab/pricing.json`, retrieved `2026-11-24`):**
   - **Eager loading of 7 full skills:** `7 × 3,500 = 24,500` tokens/turn. Across `40` inner-loop coding turns, context overhead reaches `980,000` input tokens, costing **`\$0.7350`** purely for static framework instructions.
   - **Progressive Disclosure (7 L1 headers + 1 active L2 skill):** `7 × 50 + 3,500 = 3,850` tokens/turn. Across `40` turns, overhead drops to `154,000` input tokens, costing **`\$0.1155`**.
   - **Net reduction:** `(1 - 3,850 / 24,500) × 100 = 84.3%` fewer context tokens per turn — reclaiming `20,650` tokens of active working memory for real BigQuery schemas, tool definitions, and failing test traces.
2. **Inner-Loop Persistent Server Amortization (`30` prompt iterations):**
   - **Cold one-shot `agents-cli run`:** `30 × 2.8s = 84.0s` of repeated process boot and ADK graph initialization overhead (excluding LLM inference time).
   - **Warm persistent `agents-cli run --start-server`:** `2.8s + 29 × 0.45s = 15.85s` (`70.5s` saved across 30 turns on an amortized per-turn delta of `2.35s/turn`), while preserving in-memory session state across follow-up turns for up to 30 minutes of idle time.

![Module 01 Progressive Disclosure Token Savings and Inner-Loop Latency](../assets/01_skills_progressive_disclosure_and_inner_loop_latency.png)

For deeper first-principles treatment of agent context management and GCP runtime architecture, see [`learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb`](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb).

## 4. ADK `2.15.0` & Agents CLI `1.15.0` Internals

Every command and flag below is verified directly against `google-agents-cli==1.15.0` (`workshops/google-adk-agentcli/.venv/bin/agents-cli --help`) and `google-adk==2.15.0`.

### 4.1 Installation, Authentication & Skill Injection

- `agents-cli setup`: Installs the CLI toolchain via `uv tool install` and invokes `npx skills` to copy the official Google ADK skills suite into `~/.agents/skills/` (global across coding assistants) or into the repository root when `--workspace` is passed. Supported flags include `--skip-auth`, `--dry-run` / `--dryrun`, `--dev`, `-i` / `--interactive`, `--skills-source TEXT`, and `--agent TEXT` (`claude-code`, `cursor`, `all`).
- `agents-cli update`: Force-reinstalls updated skills across detected coding assistants (`--workspace`, `-i`/`--interactive`, `-y`/`--yes`/`--auto-approve`).
- `agents-cli login`: Configures Google Cloud authentication (`-i`/`--interactive`, `--status`); for Vertex AI workflows on Cloudtop or CI, Application Default Credentials (`gcloud auth application-default login`) remain the keyless standard.
- `agents-cli info --json`: Emits machine-readable JSON showing CLI version (`1.15.0`), active project root, and `agents-cli-manifest.yaml` fields — ideal for automated preflight assertions in `l01_1`.
- `agents-cli install`: Wraps `uv sync` (`--clean`, `--locked`) so teams never resort to unmanaged global package installations.

### 4.2 `agents-cli scaffold create` (`1.15.0` Identity & Platform Options)

In `agents-cli==1.15.0`, `agents-cli scaffold create [PROJECT_NAME]` (top-level alias `agents-cli create`) writes `agents-cli-manifest.yaml` as the single source of truth for downstream commands (`playground`, `run`, `eval`, `scaffold enhance`, `deploy`). Version `1.15.0` introduces critical identity, gateway, and memory flags:

| Flag (`agents-cli==1.15.0`) | Default / Allowed Values | Internal Behavior |
| :--- | :--- | :--- |
| `-p`, `--prototype` | `False` | Generates lean `app/agent.py` + `tests/eval/` + `agents-cli-manifest.yaml` with zero Terraform/Docker boilerplate |
| `--region TEXT` | `us-east1` (override to `us-central1`!) | Writes default GCP compute region into manifest and generated configs |
| `--root-agent-name TEXT` | `root_agent` | Binds the exported Python symbol name discovered by ADK `AgentLoader` |
| `-dir`, `--agent-directory TEXT` | `app` | Sets the Python package directory containing `agent.py` |
| `--bq-analytics` | `False` | Wires `BigQueryAgentAnalyticsPlugin` targeting `agent_events` into the scaffolded `App` |
| `--memory-bank` | `False` | Enables Vertex AI Memory Bank configuration in the scaffolded template |
| `--agent-gateway` / `--no-agent-gateway` | `False` | Configures Dockerfile root CA trust for Vertex AI Agent Gateway integration |
| `--cloud-run-identity-default` | `agent_identity` (`agent_identity\|service_account`) | Defaults new Cloud Run projects to IAM Agent Identity instead of legacy shared compute SAs |
| `--agent-runtime-identity-default` | `agent_identity\|service_account` | Records Agent Runtime identity preference in `agents-cli-manifest.yaml` |
| `-d`, `--deployment-target` | `agent_runtime\|cloud_run\|gke\|none` | Controls which deployment configuration `scaffold create` or `enhance` emits |
| `--session-type` | `in_memory\|cloud_sql\|agent_platform_sessions` | Selects session persistence backend for local vs. deployed execution |
| `--cicd-runner` | `google_cloud_build\|github_actions\|skip` | Selects CI pipeline generator when productionizing |

**Naming & Directory Invariant:** Project names must be at most `26` characters using only lowercase letters, digits, and hyphens (`[a-z0-9-]+`). Do **not** run `mkdir thelook-analyst` prior to `agents-cli scaffold create thelook-analyst`; the CLI creates the directory itself and raises a collision error on non-empty folders.

#### Inspecting the Emitted `agents-cli-manifest.yaml`

Unlike legacy project generators that scattered configuration flags across `pyproject.toml`, Makefiles, and shell scripts, `agents-cli==1.15.0` centralizes lifecycle metadata inside `agents-cli-manifest.yaml` at the project root:

```yaml
# Generated by agents-cli scaffold create (version 1.15.0)
name: thelook-analyst
agent_directory: app
root_agent_name: root_agent
deployment_target: agent_runtime
region: us-central1
session_type: agent_platform_sessions
bq_analytics: true
memory_bank: false
agent_gateway: false
agent_runtime_identity_default: agent_identity
cloud_run_identity_default: agent_identity
```

Every subsequent command (`agents-cli playground`, `agents-cli run`, `agents-cli eval run`, `agents-cli scaffold enhance`, `agents-cli deploy`) reads this manifest first so developer workstations and GitHub Actions CI runners agree on identical defaults.

### 4.3 Vertex AI `global` vs. Regional `us-central1` Split inside `reference_app/`

On Google Cloud Vertex AI, GA Gemini 3.x and Gemini 4 models (`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-4-argon`, `gemini-embedding-2`) serve on the **`global`** endpoint (`GOOGLE_CLOUD_LOCATION=global`), whereas regional infrastructure (Agent Runtime, Cloud Run, GKE, BigQuery jobs, Artifact Registry, IAM, and `gemini-3.8-live`) operates in **`us-central1`** (`GOOGLE_CLOUD_REGION=us-central1`). Inside `reference_app/app/agent.py`, wrap the model explicitly with ADK `2.15.0`'s `Gemini` wrapper so regional runtimes never send GA model requests to an unsupported regional host:

```python
import os
from google.adk.models import Gemini

thelook_model = Gemini(
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")},
)
```

### 4.4 Inner-Loop Commands (`playground`, `run`, `lint`)

- **`agents-cli playground --host 127.0.0.1 --port 8080`:** Launches the local ADK web interface with `--reload_agents` enabled by default. Passing `--otel-to-cloud` (hyphenated on `agents-cli`) exports OpenTelemetry GenAI spans (`invocation`, `invoke_agent`, `generate_content`, `execute_tool`, `invoke_node`) to Cloud Trace; note that core `adk web` and `adk deploy` use `--otel_to_cloud`.
- **`agents-cli run MESSAGE`:** Executes non-interactive single-prompt tests. Plain `agents-cli run` starts a one-off local server, executes the turn, and tears down. Adding `--start-server` keeps a background loopback process alive (auto-restarting after 30 minutes idle) so follow-up calls with `--session-id` reuse warm memory and skip 2.8s startup latency. Passing `--url https://... --mode adk` or `--mode a2a` (with repeatable `-H/--header` and `-f/--file`) smoke-tests remote deployments using the exact same CLI syntax. Stop the background server cleanly with `agents-cli run --stop-server`.
- **`agents-cli lint`:** Orchestrates `uv run ruff check .`, `uv run ruff format . --check`, `uv run codespell`, `uv run ty check .`, and optional `--mypy` (supporting `--fix`, `--skip-codespell`, `--skip-ty`).

## 5. Google Cloud Reference Architecture & Dataflow

The two diagrams below trace the control plane (skill injection, spec gate, scaffold manifest generation, and static linting) alongside the data plane (ADC preflight, Vertex AI `global` Gemini inference, and read-only BigQuery queries over `bigquery-public-data.thelook_ecommerce`).

```mermaid
flowchart TD
    subgraph WORKSTATION["Developer Workstation (Cloudtop / IDE)"]
        SETUP["agents-cli setup (1.15.0)<br/>uv tool install + npx skills"]
        SKILLS["~/.agents/skills/ (agentskills.io)<br/>L1 Metadata (50 tok) -> L2 SKILL.md -> L3 Refs"]
        SPEC["Phase 0 Spec Gate<br/>.agents-cli-spec.md"]
        CREATE["agents-cli scaffold create --prototype<br/>--region us-central1 --bq-analytics"]
    end

    subgraph REPO["Single Canonical reference_app/"]
        MAN["agents-cli-manifest.yaml<br/>(deployment_target, agent_directory, identity defaults)"]
        AGENT["app/agent.py<br/>Gemini(location=global) + Read-Only BQ Tools"]
        LOOP["Loopback Inner Loop (127.0.0.1)<br/>playground :8080 | run --start-server | lint"]
    end

    subgraph GCP["Google Cloud Platform"]
        PRE["adk_lab.preflight (ADC Check)<br/>GOOGLE_CLOUD_REGION=us-central1"]
        VTX["Vertex AI Global Endpoint<br/>gemini-3.8-flash ($0.75/$3.75 per 1M)"]
        BQ["BigQuery Public Dataset<br/>bigquery-public-data.thelook_ecommerce"]
    end

    SETUP --> SKILLS --> SPEC --> CREATE
    CREATE --> MAN
    CREATE --> AGENT
    MAN --> LOOP
    AGENT --> LOOP
    PRE --> VTX
    LOOP --> VTX
    AGENT --> BQ
```

```mermaid
sequenceDiagram
    participant Dev as Engineer
    participant Preflight as adk_lab.preflight
    participant CLI as agents-cli 1.15.0
    participant Local as Loopback Server (127.0.0.1:8080)
    participant VTX as Vertex AI (global)
    participant BQ as BigQuery (thelook_ecommerce)

    Dev->>Preflight: uv run python -m adk_lab.preflight
    Preflight-->>Dev: Masked project ID, enabled APIs, gemini-3.8-flash verified
    Dev->>CLI: agents-cli run --start-server --session-id s01 "Top 5 categories by net revenue"
    CLI->>Local: Boot persistent server (cold start ~2.8s)
    Local->>VTX: generate_content gemini-3.8-flash (ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false)
    VTX-->>Local: FunctionCall query_thelook_revenue
    Local->>BQ: Execute read-only SQL (maximum_bytes_billed >= 10 MB)
    BQ-->>Local: Top 5 category revenue rows
    Local->>VTX: Synthesize grounded summary
    VTX-->>Local: Final executive answer
    Local-->>Dev: Turn 1 output + session s01 retained in memory
    Dev->>CLI: agents-cli run --session-id s01 "Compare return rates across those 5 categories"
    CLI->>Local: Warm dispatch (~0.45s overhead) reusing session s01
    Local-->>Dev: Turn 2 follow-up output
    Dev->>CLI: agents-cli lint && agents-cli run --stop-server
```

## 6. Annotated Production Walkthrough

Module 01 maps directly onto three progressive pure-Python lessons (`l01_1` through `l01_3`) that exercise `agents-cli==1.15.0` against an isolated temporary copy of `reference_app/`.

### 6.1 Lesson `l01_1` — Skills Onboarding & Preflight Environment Verification

Configure `.env` (git-ignored) with warning-free ADK `2.15.0` dual flags and privacy-first tracing defaults:

```dotenv
GOOGLE_CLOUD_PROJECT=my-project-id
GOOGLE_CLOUD_REGION=us-central1
ADK_LAB_REGION=us-central1
GOOGLE_CLOUD_LOCATION=global
GEMINI_MODEL_LOCATION=global
GEMINI_MODEL=gemini-3.8-flash
GOOGLE_GENAI_USE_ENTERPRISE=TRUE
GOOGLE_GENAI_USE_VERTEXAI=TRUE
ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false
OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT
```

Verify the CLI, installed Agent Skills, and Vertex AI preflight cleanly:

```bash
# Confirm pinned CLI version and inspect JSON environment state
workshops/google-adk-agentcli/.venv/bin/agents-cli --version
workshops/google-adk-agentcli/.venv/bin/agents-cli info --json

# Run keyless ADC & API preflight (masks project ID; exits code 2 if ADC missing)
uv run --directory workshops/google-adk-agentcli python -m adk_lab.preflight

# Execute l01_1 live or in deterministic $0.00 offline mode
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/demo.py --offline
```

### 6.2 Lesson `l01_2` — Phase 0 Spec Gate & Prototype Scaffolding

Write a concise `.agents-cli-spec.md` freezing tool contracts and quality targets before invoking `scaffold create --prototype`:

```markdown
# Phase 0 Spec — TheLook Stage 4 Analyst
- **Domain:** Read-only e-commerce KPI analyst over `bigquery-public-data.thelook_ecommerce`.
- **Model & Endpoints:** `gemini-3.8-flash` on `global`; compute and BigQuery in `us-central1`.
- **Tool Guardrails:** `WriteMode.BLOCKED`, `maximum_bytes_billed >= 10 MB`, zero PII exposure.
- **Quality Targets:** `MULTI_TURN_TASK_SUCCESS >= 0.85`, `MULTI_TURN_TOOL_USE_QUALITY >= 0.85`, `SAFETY >= 0.95`.
- **Security & Telemetry:** `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `enable_otel_correlation=True`, keyless ADC/WIF.
```

Then scaffold the prototype project cleanly:

```bash
# Scaffold the TheLook analyst prototype into a fresh temporary workspace
agents-cli scaffold create thelook-analyst \
  --prototype \
  --region us-central1 \
  --root-agent-name root_agent \
  --bq-analytics \
  --cloud-run-identity-default agent_identity \
  --yes
```

Inside the scaffolded `reference_app/app/agent.py`, keep the agent definition concise, declarative, and free of offline branching so ADK's `NestedAgentLoader` loads it cleanly with zero import-time network calls:

```python
import os
from google.adk.agents import LlmAgent
from google.adk.models import Gemini

root_agent = LlmAgent(
    name="thelook_analyst",
    model=Gemini(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")},
    ),
    instruction=(
        "You are the TheLook Stage 4 KPI Analyst. Answer executive revenue, margin, "
        "and return-rate questions using read-only SQL over bigquery-public-data.thelook_ecommerce. "
        "Always report table names, filters, and exact numerical aggregates."
    ),
)
```

Inspect the emitted `agents-cli-manifest.yaml` and confirm two invariants: `region: us-central1` (overriding the CLI's `us-east1` default) and `bq_analytics: true`. Note that `l01_2/demo.py` validates this scaffold structure against a fresh copy of `reference_app/` inside `tempfile.TemporaryDirectory()` so repeated runs stay idempotent and never litter the Git working tree.

### 6.3 Lesson `l01_3` — Fast Inner Loop (`playground`, `run --start-server`, `lint`)

Launch the interactive loopback web playground on Cloudtop so VS Code Remote SSH auto-forwards port `8080`:

```bash
# Visual trace inspection on loopback (never bind 0.0.0.0)
agents-cli playground --host 127.0.0.1 --port 8080

# Persistent-server multi-turn CLI verification
agents-cli run --start-server --session-id thelook_dev "List top 5 TheLook product categories by net sales"
agents-cli run --session-id thelook_dev "Filter out Cancelled orders and show return rate"
agents-cli run --stop-server

# Zero-cost static lint gate before running Vertex AI evals
agents-cli lint
```

When validating a deployed endpoint in Modules 04–05, the same `agents-cli run` subcommand switches to remote mode cleanly:

```bash
agents-cli run --url "https://thelook-analyst-us-central1.run.app" --mode adk \
  -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  "Summarize Q4 return trends by traffic source"
```

## 7. Failure Modes, Forensics & "Break-It" Diagnostics

Stage 5 (`break-it`) inside each lesson `demo.py` deliberately exercises broken configurations so you recognize root causes immediately during production incidents.

| Symptom / Error Observed | Root Cause | Verified Remediation |
| :--- | :--- | :--- |
| `agents-cli scaffold create` fails with directory exists or invalid name error | Target folder was pre-created via `mkdir`, or project name exceeds `26` chars / uses underscores | Delete the empty folder and pass a lowercase hyphenated slug `<= 26` characters (`thelook-analyst`) |
| Deployed Agent Runtime or Cloud Run returns `404 Model not found` on `gemini-3.8-flash` | Regional compute (`us-central1`) inherited regional Vertex AI location instead of `global` | Wrap model in `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})` |
| `agents-cli scaffold create` defaults resources to `us-east1` instead of `us-central1` | CLI built-in default for `--region` is `us-east1` | Always pass `--region us-central1` explicitly on `scaffold create`, `enhance`, and `deploy` |
| Sensitive customer prompts appear verbatim in legacy Cloud Trace span attributes | ADK defaults `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` to `'true'` on legacy spans | Pin `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.env.example` and container env vars |
| `agents-cli playground` fails security gate or exposes unauthenticated agent UI | Developer bound wildcard `0.0.0.0` instead of loopback | Always pass `--host 127.0.0.1 --port 8080` so VS Code Remote SSH forwards safely |
| `DeprecationWarning` emitted on startup when only `GOOGLE_GENAI_USE_VERTEXAI=TRUE` is set | ADK `2.15.0` expects enterprise environment parity for Vertex AI sessions | Set both `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE` in `.env` |
| `OfflineModeRequiredError` or exit code `2` when running `demo.py` | Missing ADC credentials or placeholder `GOOGLE_CLOUD_PROJECT` in live-by-default mode | Run `gcloud auth application-default login` + set real project in `.env`, or pass `--offline` for CI |
| `agents-cli lint` fails on unformatted imports or unresolved types | Code edited in `reference_app/` without running `ruff` / `ty` | Run `agents-cli lint --fix` locally (`\$0.00`) before invoking `agents-cli eval run` |

## 8. Architectural Decision Matrix, Security & Cost Controls

| Design Choice | Prototype-First (`agents-cli`) | Full Infra on Day 1 | Unstructured Manual Scripts |
| :--- | :--- | :--- | :--- |
| **Time to first verified tool call** | `< 10` minutes | `1–2` days | `30` minutes |
| **Promotion to Terraform & WIF CI/CD** | Non-destructive `scaffold enhance --dry-run` | Already present (often stale) | Full manual rewrite |
| **Coding-assistant token overhead** | `3,850` tok/turn (`84.3%` savings via `agentskills.io`) | `24,500+` tok/turn if docs pasted | Unpredictable / hallucinated APIs |
| **Multi-lesson maintainability** | Single canonical `reference_app/` (zero drift) | High maintenance burden | Divergent copies per engineer |
| **Local inner-loop cost** | `\$0.00` (`lint` + `--offline`), `<\$0.15` live session | High idle cloud spend | Unbounded loops without caps |

### Mandatory Security & Cost Guardrails for Module 01

- **Keyless Authentication Only:** Authenticate locally with `gcloud auth application-default login` (ADC); never generate or commit service account JSON keys or raw `GOOGLE_API_KEY` tokens.
- **Explicit Loop & Query Ceilings:** Keep `RunConfig(max_llm_calls=12)` on every demo invocation and `maximum_bytes_billed >= 10_000_000` (10 MB) on BigQuery tools so malformed exploratory SQL cannot trigger surprise scans.
- **Zero Untracked State Leaks:** Ensure `.env`, `uv.lock`, `.adk/`, `*.db`, and `.adk_lab_state.json*` stay git-ignored, and stop persistent `--start-server` processes cleanly when finishing a session.
- **R5 Teardown Discipline:** Module 01 creates zero persistent cloud resources beyond ephemeral BigQuery dry-runs/queries, keeping live spend under `\$0.15` and `infra/teardown.py --dry-run` at `0` active entries.

## 9. Self-Check Review Questions (With Worked Solutions) & Official References

### Question 1 — Progressive Disclosure Context Math
Suppose a team adds `3` custom domain skills (total `10` installed skills, each `L1 = 50` tokens and `L2 = 3,500` tokens) and runs a `50`-turn coding session where `1` skill activates per turn on `gemini-3.8-flash` (`\$0.75 / 1M` input tokens). Compute the token reduction percentage and USD savings compared with eager loading of all `10` skills.

<details>
<summary>Worked Solution</summary>

- **Eager load:** `10 × 3,500 = 35,000` tokens/turn × `50` turns = `1,750,000` tokens (`1.75 × \$0.75 = \$1.3125`).
- **Progressive Disclosure:** `10 × 50 + 3,500 = 4,000` tokens/turn × `50` turns = `200,000` tokens (`0.20 × \$0.75 = \$0.1500`).
- **Savings:** `(1 - 4,000 / 35,000) × 100 = 88.6%` token reduction (`\$1.1625` saved per 50-turn session). Notice that progressive disclosure scales linearly in tiny L1 headers (`+50` tokens/skill) rather than full skill bodies (`+3,500` tokens/skill).

</details>

### Question 2 — Why Does `google-adk-agentcli` Prohibit Per-Lesson `agent.py` Files?
Stages 1–3 (`basics`, `intermediate`, `advanced`) ship an `agent.py` and `__init__.py` inside every lesson folder, whereas `google-adk-agentcli` forbids them under `m01`–`m05`. Explain the architectural reason and how `demo.py` isolates lesson runs.

<details>
<summary>Worked Solution</summary>

Stages 1–3 teach independent SDK primitives (tools, graphs, callbacks, protocols) where small self-contained agents (`<= 60` logical lines) clarify each API. Stage 4 teaches the **production software lifecycle** (`scaffold create` -> `eval` -> `scaffold enhance` -> `deploy` -> `publish` -> `observe`), which operates on a **single evolving repository** anchored by `agents-cli-manifest.yaml`. Keeping one canonical `reference_app/` eliminates 16 diverging copies, and each lesson's `demo.py` copies `reference_app/` into a fresh temporary directory before running `agents-cli` mutations so every lesson remains reproducible and isolated.

</details>

### Question 3 — Global Model Location vs. Regional GCP Infrastructure
Your engineer sets `GOOGLE_CLOUD_LOCATION=us-central1` globally so Cloud Run deploys to Iowa, and `reference_app/` immediately fails with a model-not-found error on `gemini-3.8-flash`. How do you fix both compute locality and model resolution cleanly?

<details>
<summary>Worked Solution</summary>

Separate compute region from model endpoint location: keep `GOOGLE_CLOUD_REGION=us-central1` (and `ADK_LAB_REGION=us-central1`) for Agent Runtime, Cloud Run, GKE, BigQuery, and Terraform, while setting `GOOGLE_CLOUD_LOCATION=global` / `GEMINI_MODEL_LOCATION=global` and wrapping the model in `Gemini(model="gemini-3.8-flash", client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})`. That guarantees regional infrastructure locality while routing GA Gemini 3.x/4 inference to Vertex AI's `global` endpoint.

</details>

### Question 4 — `agents-cli` vs. `adk` Tracing Flags & Privacy Defaults
An operator launches `agents-cli playground --host 127.0.0.1 --port 8080 --otel-to-cloud` without modifying `.env`. Why might sensitive user text still appear in legacy span attributes, and what exact variable prevents it?

<details>
<summary>Worked Solution</summary>

While OpenTelemetry GenAI semantic convention spans default to `NO_CONTENT` (`OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`), ADK's legacy span attribute flag `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` defaults to `'true'`. Setting `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in `.env` forces ADK to emit `"{}"` instead of prompt/response text in legacy spans. Also note the CLI flag spelling difference: `agents-cli playground`/`run` use hyphenated `--otel-to-cloud`, whereas `adk web` and `adk deploy` use underscored `--otel_to_cloud`.

</details>

### Official Documentation & Companion Links

- [ADK Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [ADK Runtime Command Line](https://adk.dev/runtime/command-line/)
- [ADK Runtime Web Interface](https://adk.dev/runtime/web-interface/)
- [ADK Agent Skills Guide](https://adk.dev/skills/)
- [Agent Skills Open Standard Home](https://agentskills.io/home)
- [Agent Skills Specification](https://agentskills.io/specification)
- [Agent Skills Best Practices](https://agentskills.io/skill-creation/best-practices)
- [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)
- [Create an ADK Agent on Agent Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/create-an-adk-agent)
- **Go Deeper:** [`learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb`](../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb) · [`demos/adk-tools-showcase/README.md`](../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
