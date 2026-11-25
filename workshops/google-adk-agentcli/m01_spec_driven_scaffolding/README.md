# Module 01: Spec-Driven Scaffolding, Agent Skills & Inner Loop

> **Estimated time:** 2.0–2.5 hours | **Level:** Intermediate–Advanced | **Running scenario:** TheLook Analyst (Stage 4) | **Toolchain:** `google-adk==2.15.0`, `google-agents-cli==1.15.0`, `uv`

Module 01 establishes the foundation of the **Agents CLI (`agents-cli==1.15.0`)** production lifecycle around the single committed Stage 4 application in [`../reference_app/`](../reference_app/README.md). Instead of duplicating `agent.py` across 16 lesson folders, every lesson clones `reference_app/` into an isolated temporary directory and drives real CLI, skill-validation, and local inner-loop workflows against that copy.

## Module Objectives

By the end of Module 01, you will be able to:

1. Verify local `agents-cli==1.15.0`, `uv`, ADK `2.15.0`, and Google Cloud ADC prerequisites with masked preflight output and zero secret leaks.
2. Author and validate open Agent Skills (`SKILL.md`) conforming to the [Agent Skills Specification](https://agentskills.io/specification) and load them into ADK `2.15.0` via `load_skill_from_dir()` + `SkillToolset(skills=[...])`.
3. Write a Phase 0 specification gate (`.agents-cli-spec.md`) and scaffold a production-ready TheLook Analyst project via `agents-cli scaffold create` with `AGENT_GUIDANCE.md`, `agent_identity` defaults, and `bq_analytics: true`.
4. Operate the local inner development loop with `agents-cli playground --host 127.0.0.1 --port 8080`, `agents-cli run` (one-off, persistent server, and remote `--mode`), and `agents-cli lint`.

## Module Architecture

```mermaid
flowchart LR
    L1["l01_1: Skills & Environment<br/>agents-cli setup/info + SKILL.md"] --> L2["l01_2: Spec & Scaffold Prototype<br/>.agents-cli-spec.md + manifest"]
    L2 --> L3["l01_3: Development Inner Loop<br/>playground :8080 + run + lint"]
    L3 --> M2["Module 02: Quality Flywheel<br/>Eval Datasets, Compare & GEPA"]
    REF["reference_app/<br/>Single Committed Stage 4 App"] -. "temp copy per lesson" .-> L1
    REF -. "temp copy per lesson" .-> L2
    REF -. "temp copy per lesson" .-> L3
```

## Lesson Progression

| Lesson | Folder | Core Focus | Primary `agents-cli==1.15.0` & ADK `2.15.0` Surface |
| :--- | :--- | :--- | :--- |
| **01.1** | [`l01_1_skills_and_environment/`](l01_1_skills_and_environment/README.md) | Toolchain, open Agent Skills & preflight | `agents-cli setup`, `update`, `login --status`, `info --json`, `load_skill_from_dir`, `SkillToolset`, `adk_lab.preflight` |
| **01.2** | [`l01_2_spec_and_scaffold_prototype/`](l01_2_spec_and_scaffold_prototype/README.md) | Spec-first scaffolding & BigQuery tool cap | `.agents-cli-spec.md`, `agents-cli scaffold create --prototype --root-agent-name --cloud-run-identity-default`, `agents-cli-manifest.yaml` |
| **01.3** | [`l01_3_development_inner_loop/`](l01_3_development_inner_loop/README.md) | Interactive playground, headless run & lint | `agents-cli playground --host 127.0.0.1 --port 8080`, `agents-cli run --start-server/--session-id/--mode`, `agents-cli lint` |

## Companion Reference Hubs

- **Lecture:** [Lecture 01 — Spec-Driven Scaffolding, Agent Skills, and Inner Loop](../lectures/01_spec_driven_scaffolding_skills_and_inner_loop.md)
- **Architecture:** [Architecture 01 — Spec, Skills, and Inner-Loop Topology](../architectures/01_spec_skills_and_inner_loop_topology.md)
- **Cheatsheet:** [Cheatsheet 01 — Agents CLI Command Matrix](../cheatsheets/01_agents_cli_command_matrix.md)
- **Slides:** [Deck 01 — Scaffolding, Skills, and Quality Flywheel](../slides/01_scaffolding_skills_and_quality_flywheel_deck.md)

## Key `reference_app/` Artifacts Exercised

| Artifact | Purpose in Module 01 |
| :--- | :--- |
| [`../reference_app/.agents-cli-spec.md`](../reference_app/.agents-cli-spec.md) | Phase 0 specification gate covering Problem Statement, Tools, Safety, and Deployment. |
| [`../reference_app/agents-cli-manifest.yaml`](../reference_app/agents-cli-manifest.yaml) | Canonical `acli_version: "1.15.0"` project manifest tracking target, identity defaults, and guidance file. |
| [`../reference_app/AGENT_GUIDANCE.md`](../reference_app/AGENT_GUIDANCE.md) | Custom guidance file generated with `--agent-guidance-filename AGENT_GUIDANCE.md` (avoids nested `GEMINI.md`). |
| [`../reference_app/app/skills/thelook-kpi-analyst/SKILL.md`](../reference_app/app/skills/thelook-kpi-analyst/SKILL.md) | Canonical `agentskills.io` skill loaded via `load_skill_from_dir()` and attached to `SkillToolset`. |
| [`../reference_app/app/agent.py`](../reference_app/app/agent.py) | Stage 4 `thelook_analyst` `LlmAgent` with `Gemini(model=..., client_kwargs={"location": "global"})`, `maximum_bytes_billed=50_000_000`, and return-policy verification. |

## Running Module 01 Locally

Run every lesson live by default (requires Google Cloud ADC and `GOOGLE_CLOUD_PROJECT`) or deterministically offline with `--offline`:

```bash
# Offline deterministic smoke pass across all three Module 01 lessons
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_2_spec_and_scaffold_prototype/demo.py --offline
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_3_development_inner_loop/demo.py --offline

# Verify reference_app/ integration suite directly
ADK_OFFLINE=1 uv run --directory workshops/google-adk-agentcli pytest reference_app/tests/integration/test_agent.py -q
```

## Prerequisites & Environment Split

- **Active virtualenv:** `workshops/google-adk-agentcli/.venv` synced with `google-adk==2.15.0`, `google-agents-cli==1.15.0`, and editable `adk-lab==0.1.0`.
- **Vertex AI global vs. regional split:** Keep `GEMINI_MODEL=gemini-3.8-flash` routed to `GEMINI_MODEL_LOCATION=global` via `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})`, while regional GCP resources (Agent Runtime, Cloud Run, Artifact Registry, GCS) target `GOOGLE_CLOUD_REGION=us-central1`.
- **Safe defaults:** `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, `maximum_bytes_billed=50_000_000`, and loopback-only local servers (`127.0.0.1:8080`).

## Key `agents-cli==1.15.0` Commands Covered

| Command | Purpose | Notable `1.15.0` Flags |
| :--- | :--- | :--- |
| `agents-cli setup` / `update` | Install and sync core workflow skills to coding agents | Syncs 7 `google-agents-cli-*` skills with version checks |
| `agents-cli info --json` | Inspect detected project root, target, region, and CLI version | Emits structured JSON matching `agents-cli-manifest.yaml` |
| `agents-cli scaffold create` | Generate a new ADK project from spec | `--prototype`, `--root-agent-name`, `--cloud-run-identity-default agent_identity`, `--agent-runtime-identity-default agent_identity`, `--bq-analytics`, `--agent-guidance-filename AGENT_GUIDANCE.md` |
| `agents-cli playground` | Interactive local agent UI | `--host 127.0.0.1 --port 8080 --reload_agents` |
| `agents-cli run` | Scriptable local or remote prompt execution | `--start-server`, `--session-id`, `--stop-server`, `--url`, `--mode [a2a\|adk\|adk_live]`, `-v` |
| `agents-cli lint` | Pre-promotion code quality gate | Runs `ruff`, `codespell`, `ty`, plus optional `--mypy` and `--fix` |

## Common Module 01 Pitfalls & Fixes

| Symptom | Root Cause | Resolution |
| :--- | :--- | :--- |
| `ValueError: Cannot specify skills_folder without an environment` | Calling `SkillToolset(skills_folder=...)` on ADK `2.15.0` without a sandbox environment | Load skills explicitly with `load_skill_from_dir(SKILL_DIR)` and pass `SkillToolset(skills=[thelook_skill])`. |
| `OSError: Read-only file system` during `scaffold create` | Cookiecutter writes replay metadata under `$HOME` in restricted sandboxes | Set `HOME` to a writable temporary directory before invoking `agents-cli scaffold`. |
| `404 Publisher Model not found` in regional container | Calling `gemini-3.8-flash` against `us-central1` instead of `global` | Wrap `Gemini(model=..., client_kwargs={"location": os.getenv("GEMINI_MODEL_LOCATION", "global")})`. |
| Exit code `2` when running `demo.py` without `--offline` | Fail-closed preflight detected missing ADC or placeholder `GOOGLE_CLOUD_PROJECT` | Run `gcloud auth application-default login` and export your project ID, or pass `--offline` for CI. |

## Module 01 Completion Checklist

- [ ] `l01_1` validates `thelook-kpi-analyst/SKILL.md` frontmatter, loads it through `load_skill_from_dir()`, and catches folder/name mismatches in Stage 5 Break-It.
- [ ] `l01_2` validates `.agents-cli-spec.md`, `agents-cli-manifest.yaml` (`acli_version: "1.15.0"`), and executes `query_thelook_revenue_by_category` with `maximum_bytes_billed=50_000_000` on a temp copy of `reference_app/`.
- [ ] `l01_3` completes a two-turn inner-loop session (revenue query + 620 USD supervisor-approval return check), enforces `127.0.0.1:8080` loopback binding, and catches syntax/lint defects in Stage 5 Break-It.
- [ ] `reference_app/` remains clean and unmutated after running all three lessons.

## Next Module

Proceed to [Module 02: The Quality Flywheel, Evaluation & GEPA Optimization](../m02_quality_flywheel/README.md) to benchmark and optimize `reference_app/` with the 17 built-in evaluation metrics and GEPA prompt/skill evolution.

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
