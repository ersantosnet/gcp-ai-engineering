# 🚀 Google ADK + Agents CLI & Skills Workshop: Zero to Hero


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🚀 Google ADK + Agents CLI & Skills Workshop: Zero to Hero** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🚀 Google ADK + Agents CLI & Skills Workshop: Zero to Hero**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🚀 Google ADK + Agents CLI & Skills Workshop: Zero to Hero**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to the **Google ADK + Agents CLI & Agent Skills Workshop**. This curriculum is designed to take software engineers, cloud architects, and AI practitioners from **Zero to Hero** in building, evaluating, deploying, and governing production-grade AI agents on Google Cloud.

Unlike traditional coding where developers write repetitive boilerplate, configure raw Dockerfiles, and wrestle with IAM roles, the **Google Agents CLI (`agents-cli`)** and **Agent Skills** introduce an **assembly line for AI engineering** where your AI coding assistant (Antigravity CLI, Claude Code, Cursor, Windsurf, Codex) works alongside you as an expert pair programmer.

---

## 🗺️ Curriculum Map

```mermaid
graph TD
    subgraph "Phase 1: Foundations & Skills"
        M0["Module 00: Skills Onboarding<br/>(agents-cli setup & npx skills)"]
        M1["Module 01: Spec & Scaffolding<br/>(Phase 0 Spec & Prototype Scaffolding)"]
    end

    subgraph "Phase 2: Inner Dev Loop & Quality"
        M2["Module 02: Dev Inner Loop<br/>(Playground, Run, & Ruff Linting)"]
        M3["Module 03: The Quality Flywheel<br/>(Eval Datasets, Grading & Prompt Optimization)"]
    end

    subgraph "Phase 3: Productionizing & Evolution"
        M4["Module 04: Scaffold Enhancement<br/>(In-place CI/CD, Docker & Terraform Upgrade)"]
        M5A["Module 05A: Agent Runtime Deploy<br/>(Vertex AI Serverless Managed)"]
        M5B["Module 05B: Cloud Run Deploy<br/>(Containerized Auto-scaling)"]
    end

    subgraph "Phase 4: Governance & Scale"
        M6["Module 06: Gemini Enterprise<br/>(Publishing & A2A Agent Card Federation)"]
        M7["Module 07: Observability<br/>(Cloud Trace & BigQuery Agent Analytics)"]
    end

    M0 --> M1 --> M2 --> M3 --> M4
    M4 --> M5A
    M4 --> M5B
    M5A & M5B --> M6 --> M7
```

---

## 📂 Repository Layout

```text
google-adk-agentcli/
├── README.md                            # You are here: Master Portal & Workshop Index
├── lectures/                            # Comprehensive theoretical lecture markdown guides
│   ├── 00_agent_engineering_skills.md  # The Skills Paradigm & coding assistant integration
│   ├── 01_spec_and_scaffolding.md       # Phase 0 Spec-Driven Design & Scaffold templates
│   ├── 02_development_inner_loop.md     # Web playground, one-shot testing & linting
│   ├── 03_quality_flywheel_evals.md     # Datasets, LLM-as-judge & prompt optimization
│   ├── 04_scaffold_enhancement.md       # Prototype-first philosophy & 3-way AST upgrade
│   ├── 05_cloud_deployment_targets.md   # Agent Runtime vs Cloud Run vs GKE
│   ├── 06_gemini_enterprise_publish.md  # Enterprise discovery, registry & A2A cards
│   └── 07_observability_and_tracing.md  # Distributed Cloud Trace & BigQuery Analytics
├── slides/                              # Presentation-ready slide decks (Marp / Markdown)
│   ├── deck_01_intro_and_skills.md      # Foundations: Skills, Spec, Scaffolding & Dev Loop
│   └── deck_02_eval_to_production.md    # Production: Evals, Deployments & Observability
├── architectures/                       # Visual Mermaid diagrams & system blueprints
│   ├── lifecycle_flow.md                # The 8-phase Agent Development Lifecycle
│   ├── skills_injection.md              # How npx skills binds into coding assistants
│   ├── eval_flywheel.md                 # 5-stage Quality Flywheel diagram
│   └── deployment_topologies.md         # Architecture blueprints of deployment targets
├── cheatsheets/                         # Fast reference cards
│   ├── agents_cli_cheatsheet.md         # Full CLI commands, subcommands, and flags
│   ├── dataset_schema_cheatsheet.md     # EvaluationDataset JSON schema specifications
│   └── deployment_matrix.md             # Decision matrix for hosting targets
└── modules/                             # 8 Runnable, hands-on agent projects
    ├── module_00_skills_onboarding/     # Setup verification & skills discovery
    ├── module_01_scaffold_prototype/    # Scaffold a prototype agent project
    ├── module_02_dev_inner_loop/        # Custom tools, playground web UI & test runner
    ├── module_03_eval_quality_flywheel/ # Eval cases, LLM-as-judge & failure clustering
    ├── module_04_scaffold_enhance/      # In-place addition of Dockerfile, CI/CD & Terraform
    ├── module_05_deploy_agent_runtime/  # Deploy to Vertex AI Agent Runtime
    ├── module_05_deploy_cloud_run/      # Deploy to Google Cloud Run
    ├── module_06_publish_enterprise/    # Register in Gemini Enterprise & A2A cards
    └── module_07_observability_telemetry/# Cloud Trace & BigQuery Analytics plugin
```

---

## ⚡ Quick Start

### 1. Prerequisites
- **Python 3.11+**
- **uv** (Fast Python package manager): `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **Node.js (v18+) & npx** (for Agent Skills): `node --version`
- **Google Cloud SDK (`gcloud`)**: `gcloud auth application-default login`

### 2. Install `agents-cli` and Skills
Run the setup command to install the CLI and automatically inject the 7 Google Agent Skills into your installed coding assistants:
```bash
# Global installation for all detected coding agents (Antigravity CLI, Claude Code, Cursor, etc.)
uv tool install google-agents-cli
agents-cli setup
```

Verify the installation:
```bash
agents-cli info
```

---

## 📚 Official Documentation & References
- **Google ADK Documentation**: [https://adk.dev/](https://adk.dev/)
- **Google Agents CLI Guide**: [https://adk.dev/deploy/agent-runtime/agents-cli/](https://adk.dev/deploy/agent-runtime/agents-cli/)
- **Agents CLI Open-Source Repository**: [https://github.com/google/agents-cli](https://github.com/google/agents-cli)
- **Official ADK Samples Catalog**: [https://github.com/google/adk-samples](https://github.com/google/adk-samples)
- **Open Agent Skills Specification**: [https://github.com/anthropics/anthropic-tools](https://github.com/anthropics/anthropic-tools)

---

## Verify This Workshop

Run the unified verification suite for `google-adk-agentcli` from the repository root:

```bash
uv run --project tools verify-workshop google-adk-agentcli
```
