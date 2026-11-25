# Lesson l01_1: Agent Skills, Toolchain Setup & Preflight

> **Estimated time:** 35–45 minutes | **Level:** Intermediate | **Measured cost:** \$0.00 offline, < \$0.01 live preflight | **Google Cloud services:** Vertex AI, IAM Application Default Credentials (ADC), Service Usage

## Why This Matters

Modern AI engineering teams rely on both a **coding agent** (such as Gemini CLI or VS Code Copilot) and a **deterministic deployment toolchain** (`agents-cli==1.15.0` + `google-adk==2.15.0`). Without shared workflow skills and verified preflight checks, every developer invents slightly different deployment flags, leaks `.env` files, or triggers 404 model errors by calling global Gemini 3.x models against a regional endpoint.

This lesson verifies your local toolchain, inspects the open **Agent Skills** standard (`https://agentskills.io/specification`), and proves how `reference_app/` loads its `thelook-kpi-analyst` skill cleanly via ADK `2.15.0`'s `load_skill_from_dir()` and `SkillToolset`.

## Learning Objectives

After completing this lesson, you will be able to:

1. Verify `agents-cli==1.15.0`, `uv`, `google-adk==2.15.0`, and Google Cloud ADC readiness via `adk_lab.preflight` and `agents-cli info --json`.
2. Explain the three-level **progressive disclosure** structure of open Agent Skills (L1 YAML frontmatter, L2 `SKILL.md` instructions, L3 bundled scripts/references) and calculate context-window token savings.
3. Validate `SKILL.md` frontmatter rules (`name` slug matches folder name, non-empty `description <= 1024` chars) before attaching a skill to `SkillToolset(skills=[...])`.
4. Isolate `agents-cli` subprocess runs with a clean `HOME` directory and temporary copy of `reference_app/` so local experiments never mutate committed baselines.

## Intuition First

Loading seven full `google-agents-cli-*` skill guides eagerly on every coding turn wastes context tokens and degrades instruction adherence. Progressive disclosure loads only lightweight metadata (`~50` tokens per skill) up front and pulls the full `~3,500`-token body only for the active skill:

```python
num_skills, active, meta_tok, body_tok = 7, 1, 50, 3500
eager = num_skills * (meta_tok + body_tok)            # 24,850 tokens
progressive = num_skills * meta_tok + active * body_tok  # 3,850 tokens
savings_pct = 100.0 * (eager - progressive) / eager   # 84.51% saved
```

In TheLook Analyst Stage 4, keeping the KPI and return-policy instructions inside `reference_app/app/skills/thelook-kpi-analyst/SKILL.md` separates domain procedures from core agent wiring and lets Module 02's `GEPARootAgentOptimizer` evolve `skill_instructions:thelook-kpi-analyst` independently of `agent_prompt`. See the [Context Engineering notebook](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) for the underlying attention-budget trade-offs.

## Architecture

```mermaid
flowchart TB
    DEV["Developer / Coding Agent"] --> CLI["agents-cli 1.15.0<br/>setup / update / info --json"]
    DEV --> PRE["adk_lab.preflight<br/>ADC + Masked Project + APIs"]
    subgraph TEMP["Isolated Temp Copy of reference_app/"]
        MAN["agents-cli-manifest.yaml<br/>acli_version: 1.15.0"]
        SKILL["app/skills/thelook-kpi-analyst/SKILL.md<br/>L1 Metadata + L2 Rules"]
        AGENT["app/agent.py<br/>SkillToolset + LlmAgent"]
        SKILL --> |"load_skill_from_dir()"| AGENT
    end
    CLI --> |"cwd=temp_project_dir"| MAN
    PRE --> AGENT
```

## What Changed

Starting from the Stage 3 governed agent in `google-adk-advanced`, Stage 4 consolidates all application code into one committed project directory (`reference_app/`) managed by `agents-cli==1.15.0`:

```diff
--- stage3_per_lesson_layout
+++ workshops/google-adk-agentcli/reference_app
@@ -1,3 +1,5 @@
-mNN_slug/lNN_M_slug/agent.py              # Duplicated per lesson
+reference_app/agents-cli-manifest.yaml    # Single lifecycle manifest (acli_version: 1.15.0)
+reference_app/AGENT_GUIDANCE.md           # Custom guidance file (no nested GEMINI.md)
+reference_app/app/skills/thelook-kpi-analyst/SKILL.md
+reference_app/app/agent.py                # SkillToolset(skills=[load_skill_from_dir(SKILL_DIR)])
```

## Code Walkthrough

In `reference_app/app/agent.py`, ADK `2.15.0` loads the skill directory explicitly via `load_skill_from_dir()` rather than passing `skills_folder=` without a sandbox environment:

```python
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

thelook_skill = load_skill_from_dir(SKILL_DIR)
skill_toolset = SkillToolset(skills=[thelook_skill])
```

In `demo.py`, `validate_skill_spec()` enforces the `agentskills.io` contract before `NestedAgentLoader` loads `app` from the temporary copy of `reference_app/`:

```python
def validate_skill_spec(skill_dir: Path) -> list[str]:
    ...
```

And `reference_app/agents-cli-manifest.yaml` pins the `1.15.0` lifecycle metadata read by `agents-cli info --json`, `deploy`, and `scaffold upgrade`:

```yaml
name: "thelook-analyst"
acli_version: "1.15.0"
agent_directory: "app"
region: "us-central1"
```

## Run It

Live mode is the default and verifies real Google Cloud ADC credentials and APIs via `adk_lab.preflight`:

```bash
# Live default (requires GOOGLE_CLOUD_PROJECT and gcloud auth application-default login)
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/demo.py

# Deterministic offline CI run (zero network calls)
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/demo.py --offline

# Inspect the single committed reference_app interactively on loopback 127.0.0.1:8080
cd workshops/google-adk-agentcli/reference_app && uv run --directory .. agents-cli playground --host 127.0.0.1 --port 8080 --reload_agents

# Verify the reference solution offline
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/solution.py --offline
```

## Break-It

Stage 5 (`run_break_it`) creates a temporary skill folder named `bad-folder-name` whose `SKILL.md` declares `name: thelook-kpi-analyst`. Both `validate_skill_spec()` and ADK's `load_skill_from_dir()` reject the folder/name mismatch deterministically:

```text
=== Stage 5 — Break-It (l01_1_skills_and_environment) ===
[offline] Break-It verified: validate_skill_spec caught 1 error(s) (Skill name 'thelook-kpi-analyst' does not match directory name 'bad-folder-name'); load_skill_from_dir rejected=True.
```

## Cost and Cleanup

- **Run cost:** \$0.00 offline; live preflight makes read-only metadata calls only (< \$0.01). Every demo enforces `RunConfig(max_llm_calls=12)` and BigQuery `maximum_bytes_billed=50_000_000`.
- **Workspace cleanup:** `demo.py` copies `reference_app/` into `tempfile.mkdtemp()` and deletes the temporary workspace in its `finally:` block so `reference_app/` is never modified.
- **Cloud cleanup:** Verify zero active workshop resources in the ledger at any time:

```bash
uv run --directory workshops/google-adk-agentcli python infra/teardown.py --dry-run
```

## Exercise

Open `exercise.py` and implement the three typed `TODO` functions:

1. `parse_skill_frontmatter(skill_md: Path) -> dict[str, str]` — extract YAML key/value metadata between leading `---` delimiters.
2. `validate_skill_directory(skill_dir: Path) -> list[str]` — check lowercase hyphenated `name`, folder-name match, and non-empty `description <= 1024` chars.
3. `estimate_progressive_disclosure_savings(num_skills, active_skills, meta_tokens=50, body_tokens=3500) -> float` — compute percentage token savings.

Validate your work with `solution.py --offline`:

```bash
uv run --directory workshops/google-adk-agentcli python m01_spec_driven_scaffolding/l01_1_skills_and_environment/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Module 01 Overview](../README.md) and [Lecture 01](../../lectures/01_spec_driven_scaffolding_skills_and_inner_loop.md)
- **Next lesson:** [Lesson l01_2: Spec-Driven Scaffolding & Prototype](../l01_2_spec_and_scaffold_prototype/README.md)
- **Companion hubs:** [Architecture 01](../../architectures/01_spec_skills_and_inner_loop_topology.md) · [Cheatsheet 01](../../cheatsheets/01_agents_cli_command_matrix.md)

## Official Documentation

- [Agents CLI Getting Started](https://adk.dev/get-started/agents-cli/)
- [ADK Agent Skills Guide](https://adk.dev/skills/)
- [Agent Skills Home](https://agentskills.io/home)
- [Agent Skills Specification](https://agentskills.io/specification)
- [Agent Skills Creation Best Practices](https://agentskills.io/skill-creation/best-practices)
- [Google Cloud Application Default Credentials](https://docs.cloud.google.com/docs/authentication/application-default-credentials)

## Go Deeper

- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)
- [Context Engineering Fundamentals](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (Apache-2.0).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
