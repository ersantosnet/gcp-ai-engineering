---
marp: true
theme: default
paginate: true
header: "Google ADK + Agents CLI Workshop | Lecture 1"
footer: "Google Cloud AI Engineering"
---

# Google ADK + Agents CLI & Agent Skills
## Part 1: Foundations, Scaffolding, & The Inner Dev Loop
### From Zero to Tested Prototype

---

# The Problem: AI Engineering Fragmentation

Building enterprise agents is no longer just writing prompts:
- Managing multiple disparate SDKs (`google-adk`, `vertexai`, `fastapi`)
- Hand-crafting Dockerfiles, Terraform configs, and CI/CD pipelines
- **Context Overload**: Flooding coding agents with 50-page documentation dumps causes hallucinated APIs and token waste.

---

# The Solution: Google Agents CLI (`agents-cli`)

A unified **AI engineering assembly line** on Google Cloud:
1. **Toolchain for Coding Assistants**: Supercharges Antigravity CLI, Claude Code, Cursor, and Codex.
2. **The Skills Standard**: 7 bundled domain skills installed via `npx skills`.
3. **Progressive Disclosure**: Loads exact instructions on-demand when needed.
4. **4-Verb Lifecycle**: `scaffold` → `eval` → `deploy` → `observe`.

---

# The 7 Core Agent Skills

| Skill | What Your Coding Assistant Learns |
|---|---|
| `workflow` | Life-cycle rules, Phase 0 spec writing, model selection |
| `scaffold` | `create`, `enhance`, `upgrade`, and template layouts |
| `adk-code` | ADK Python API: `LlmAgent`, tools, callbacks, state |
| `eval` | The Quality Flywheel: datasets, LLM-as-judge scoring |
| `deploy` | Hosting targets: Agent Runtime vs Cloud Run vs GKE |
| `publish` | Gemini Enterprise registration and A2A agent cards |
| `observability` | OpenTelemetry Cloud Trace & BigQuery Analytics |

---

# Phase 0: The Spec Gate (`.agents-cli-spec.md`)

Before writing a single line of code, align on requirements:
- **Core Purpose**: What exact problem does the agent solve?
- **Tools Needed**: What external APIs or databases will it call?
- **Safety Constraints**: What must the agent *never* do?
- **Deployment Target**: Prototype first or full cloud deployment?

> *"A 5-minute spec saves 5 hours of debugging."*

---

# Phase 1: Prototype Scaffolding

Start fast with the prototype-first workflow:
```bash
agents-cli scaffold create customer-agent --prototype --yes
```

**Why Prototype First?**
- Zero cloud resources provisioned upfront
- Rapid local tool development & prompt tuning
- In-place enhancement to Cloud Run or Agent Runtime later via `scaffold enhance`

---

# Generated Project Architecture

```text
my-agent/
├── app/
│   ├── __init__.py        # Exports root application
│   └── agent.py           # Core agent definition & tools
├── tests/
│   └── eval/datasets/     # Canonical eval datasets (JSON)
├── pyproject.toml         # Dependencies managed via uv
└── GEMINI.md              # Coding agent context file
```

---

# Phase 2: The Development Inner Loop

Develop and validate locally with immediate feedback:
- **Web Playground**: `agents-cli playground`
  - Hot reload on code changes
  - Visual reasoning traces, tool inputs, and outputs
- **Terminal Smoke Tests**: `agents-cli run "prompt"`
  - Fast single-turn queries
  - `-v` flag outputs raw streaming JSON events
- **Code Hygiene**: `agents-cli lint --fix`
  - Ruff linter, type checks, and docstring spell-checking

---

# Phase 3: The Quality Flywheel (Evals)

Why vibe-checking fails: empirical benchmarks are required.

```text
Prepare Data ──> Run Inference ──> Grade Traces ──> Analyze ──> Optimize
```

1. **`agents-cli eval run`**: Executes test dataset & scores traces
2. **`agents-cli eval compare`**: Guarantees no regressions against baseline
3. **`agents-cli eval analyze`**: Clusters failure patterns with LLM
4. **`agents-cli eval optimize`**: Auto-tunes prompts using ADK GEPA

---

# Summary & Hands-On Lab

### In the hands-on lab, you will:
1. Run `agents-cli setup` and verify skills in your coding assistant.
2. Draft an agent specification in `.agents-cli-spec.md`.
3. Scaffold a prototype agent project.
4. Add a custom financial calculation tool.
5. Test your agent in the web playground and run evaluation datasets.
