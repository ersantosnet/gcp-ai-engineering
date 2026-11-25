# Architecture 01 — Spec-Driven Scaffolding, Agent Skills & Inner Development Loop

- **Module Alignment:** `m01_spec_driven_scaffolding` (`l01_1_skills_and_environment`, `l01_2_spec_and_scaffold_prototype`, `l01_3_development_inner_loop`)
- **CLI & SDK Versions:** `google-agents-cli==1.15.0` + `google-adk==2.15.0`
- **Companion Navigation:** [Track Blueprint](./00_agentcli_track_blueprint.md) | [Lecture 01](../lectures/01_spec_driven_scaffolding_skills_and_inner_loop.md) | [Cheatsheet 01](../cheatsheets/01_agents_cli_command_matrix.md) | [Slide Deck 01](../slides/01_scaffolding_skills_and_quality_flywheel_deck.md)

## Architectural Context & Constraints

Teams adopting AI coding assistants face two recurring failure modes at project kickoff: (1) dumping tens of thousands of tokens of framework documentation into every prompt, which bloats context cost and dilutes instruction adherence, and (2) jumping straight into hand-rolled Dockerfiles, Terraform modules, and CI pipelines before validating agent tool contracts on real data. Module 01 resolves both failure modes through **Open Agent Skills (`agentskills.io`) progressive disclosure**, a **Spec Gate (`.agents-cli-spec.md`)**, and **prototype-first scaffolding (`agents-cli scaffold create --prototype`)** writing a single declarative `agents-cli-manifest.yaml`.

Key constraints enforced in `agents-cli==1.15.0`:

1. **Progressive Disclosure Budget:** `agents-cli setup` installs the CLI via `uv tool install` and injects the Google ADK skill suite via `npx skills` into `~/.agents/skills/` (or `--workspace` for project-local isolation). At session startup, the coding assistant loads only Level 1 YAML frontmatter (~50 tokens/skill); Level 2 `SKILL.md` instructions (~3,500 tokens) load only when a task matches a skill trigger, and Level 3 reference files load on demand.
2. **Declarative Manifest as Single Source of Truth:** `agents-cli scaffold create` generates `agents-cli-manifest.yaml` recording `deployment_target`, `agent_directory`, `--root-agent-name`, identity defaults (`--cloud-run-identity-default agent_identity`, `--agent-runtime-identity-default`), `--agent-gateway`, `--memory-bank`, and `--bq-analytics`. Project names must be `<= 26` characters (lowercase letters, digits, hyphens) and target a fresh directory.
3. **Loopback-Only Inner Dev Loop:** `agents-cli playground` binds `127.0.0.1:8080` for interactive tracing with hot reload, while `agents-cli run --start-server` spawns a persistent loopback runner (30-minute idle auto-restart) that avoids repeating 2.8-second cold startups across iterative prompts.

## Primary System Topology

```mermaid
flowchart TD
    subgraph WS["Developer Workstation (Cloudtop / Local IDE)"]
        CLI["agents-cli 1.15.0<br/>setup / update / info / login"]
        SK["~/.agents/skills/ (agentskills.io)<br/>L1 Frontmatter (50 tok) -> L2 SKILL.md -> L3 Refs"]
        SPEC["Phase 0 Spec Gate<br/>.agents-cli-spec.md<br/>(Tools, Models, Eval Criteria, Constraints)"]
    end

    subgraph SCAFF["Prototype Scaffold & Single reference_app/"]
        CMD["agents-cli scaffold create --prototype<br/>--region us-central1 --bq-analytics"]
        MAN["agents-cli-manifest.yaml<br/>(deployment_target, agent_directory, identity defaults)"]
        APP["reference_app/app/agent.py<br/>Gemini(location=global) + BigQuery Tools"]
    end

    subgraph LOOP["Inner Development Loop (Loopback 127.0.0.1)"]
        PG["agents-cli playground<br/>--host 127.0.0.1 --port 8080"]
        RUN["agents-cli run --start-server<br/>Warm In-Memory Session Reuse"]
        LINT["agents-cli lint<br/>ruff check/format + codespell + ty check"]
    end

    subgraph CLOUD["Google Cloud Services"]
        ADC["ADC Preflight<br/>python -m adk_lab.preflight"]
        VTX["Vertex AI Global<br/>(gemini-3.8-flash)"]
        BQ["BigQuery Public Dataset<br/>thelook_ecommerce"]
    end

    CLI --> SK --> SPEC --> CMD
    CMD --> MAN
    CMD --> APP
    MAN --> PG
    MAN --> RUN
    APP --> PG
    APP --> RUN
    APP --> LINT
    ADC --> VTX
    PG --> VTX
    RUN --> VTX
    APP --> BQ
```

## Execution Sequence

```mermaid
sequenceDiagram
    participant Dev as Engineer
    participant Asst as Coding Assistant (Skills Runtime)
    participant CLI as agents-cli 1.15.0
    participant Srv as Local Persistent Server (127.0.0.1)
    participant VTX as Vertex AI (global)

    Dev->>CLI: agents-cli setup --agent all
    CLI-->>Asst: Install 7 Google Agent Skills (L1 frontmatter active)
    Dev->>Asst: Draft TheLook analyst spec (.agents-cli-spec.md)
    Asst->>Asst: Load L2 workflow & scaffold SKILL.md on demand
    Dev->>CLI: agents-cli scaffold create thelook-analyst --prototype --region us-central1 --bq-analytics
    CLI-->>Dev: Emit agents-cli-manifest.yaml + app/agent.py + tests/eval/
    Dev->>CLI: agents-cli run --start-server "Top 5 categories by net revenue"
    CLI->>Srv: Start persistent loopback server (cold start ~2.8s)
    Srv->>VTX: generate_content gemini-3.8-flash
    VTX-->>Srv: Tool call + structured BigQuery summary
    Srv-->>Dev: Turn 1 response + session_id
    Dev->>CLI: agents-cli run --session-id s1 "Break down return rate by channel"
    CLI->>Srv: Reuse warm server (~0.45s overhead) + session state
    Srv-->>Dev: Turn 2 response
    Dev->>CLI: agents-cli lint && agents-cli run --stop-server
```

## Key Trade-Offs & Alternatives Matrix

| Architectural Axis | Recommended Pattern | Alternative | Trade-Off Analysis |
| :--- | :--- | :--- | :--- |
| **Skill injection scope** | Global `~/.agents/skills/` via `agents-cli setup` | Project-local `--workspace` | Global shares skills across repos automatically; `--workspace` pins skill versions per repository for regulated teams. |
| **Initial project footprint** | `--prototype` first (`l01_2`), then `scaffold enhance` (`l03_1`) | Full production scaffold on Day 1 | Prototype avoids premature Terraform/CI boilerplate while `agents-cli-manifest.yaml` guarantees clean in-place promotion later. |
| **Interactive testing** | `agents-cli playground --host 127.0.0.1 --port 8080` | Raw `python` print loops | Playground renders ADK events, tool payloads, and traces live without modifying `agent.py`; pair with `run --start-server` for scripted CLI tests. |
| **Remote smoke mode** | `agents-cli run --url ... --mode adk` or `--mode a2a` | Ad-hoc `curl` JSON payloads | `--mode` handles ADK session negotiation and A2A JSON-RPC framing consistently across local and deployed endpoints. |
| **Region default override** | Always pass `--region us-central1` explicitly | Rely on CLI default (`us-east1`) | Keeps regional compute aligned with `infra/main.tf`, BigQuery `US` locality, and regional Model Armor templates. |

## Declarative Manifest & Directory Contract (`agents-cli-manifest.yaml`)

In `agents-cli==1.15.0`, `agents-cli-manifest.yaml` is the authoritative project metadata file consumed by `playground`, `run`, `eval`, `scaffold enhance`, `scaffold upgrade`, and `deploy`. Keeping deployment target, agent directory, root agent identifier, and identity defaults inside the manifest prevents configuration drift between local workstations and CI runners.

```yaml
# Canonical reference_app/agents-cli-manifest.yaml shape (agents-cli==1.15.0)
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

### Progressive Disclosure Loading Tiers (`agentskills.io`)

| Disclosure Tier | Loaded Artifact | Typical Size | Trigger Condition | Token Efficiency Impact |
| :--- | :--- | :---: | :--- | :--- |
| **Level 1 (Metadata)** | `SKILL.md` YAML frontmatter (`name`, `description`) | `~50` tokens / skill | Session start (`~/.agents/skills/`) | Keeps 7 installed skills at `~350` tokens total instead of `24,500` tokens |
| **Level 2 (Instructions)** | Active `SKILL.md` body (workflows, guardrails, commands) | `~3,500` tokens | Task matches a skill description | Loads only the relevant phase (e.g., `eval` or `deploy`) |
| **Level 3 (Deep Resources)** | `references/*.md`, scripts, schema templates | On demand | Explicit pointer from `SKILL.md` | Zero idle context burn until an edge case requires schema inspection |

## Production Guardrails & Anti-Patterns

- **Never Pre-Create the Target Project Folder:** `agents-cli scaffold create thelook-analyst` creates the directory itself; running `mkdir` first triggers scaffold collision errors unless `--output-dir` is explicit.
- **Explicit Global Model Binding in `reference_app/`:** Pin `GOOGLE_CLOUD_REGION=us-central1` for Cloud Run/Agent Runtime while keeping `GEMINI_MODEL_LOCATION=global` inside `Gemini(model=..., client_kwargs={"location": ...})` so GA Gemini 3.x/4 requests never hit unsupported regional paths.
- **Zero Static Secrets & Privacy-Safe Tracing:** Use ADC (`gcloud auth application-default login`), keep `.env` git-ignored, set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, and pass `--otel-to-cloud` on `agents-cli playground`/`run` only when intentionally exporting spans (`adk deploy`/`adk web` use `--otel_to_cloud`).
- **Loopback Binding Discipline:** Always pass `--host 127.0.0.1` when launching `agents-cli playground` or `adk web` so VS Code Remote SSH forwards ports safely on Cloudtop without exposing the server on `0.0.0.0`.
- **Lint Before Eval:** Run `agents-cli lint` (`ruff check`, `ruff format --check`, `codespell`, `ty check`, optional `--mypy`) before every evaluation run so syntax or typing regressions fail locally in seconds at `\$0.00` cost.
- **Avoid Per-Lesson Agent Duplication:** Lessons `l01_1`–`l05_5` intentionally hold no `agent.py`; always inspect or modify an isolated copy of `reference_app/` so the canonical Stage 4 baseline stays deterministic across all 16 lessons.

## Official Documentation References

- [ADK Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [ADK Runtime Command Line](https://adk.dev/runtime/command-line/)
- [ADK Runtime Web Interface](https://adk.dev/runtime/web-interface/)
- [ADK Agent Skills Guide](https://adk.dev/skills/)
- [Agent Skills Open Standard Home](https://agentskills.io/home)
- [Agent Skills Specification](https://agentskills.io/specification)
- [Agent Skills Best Practices](https://agentskills.io/skill-creation/best-practices)
- [Application Default Credentials (ADC)](https://docs.cloud.google.com/docs/authentication/application-default-credentials)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
