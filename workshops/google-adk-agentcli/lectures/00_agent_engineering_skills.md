# Lecture 00: The Agentic Engineering Paradigm & The Skills Standard

Welcome to Lecture 00 of the Google ADK + Agents CLI Workshop. In this lecture, we explore the foundational paradigm shift in modern software development: **building AI agents with AI coding agents**.

---

## 1. The Friction of Manual Agent Building

As generative AI transitions from simple one-shot prompt engineering to multi-agent autonomous systems, software engineering complexity explodes:
* **API Fragmentation**: Developers must learn framework-specific APIs (`google-adk`), cloud deployment SDKs (`vertexai`), container specs (Dockerfiles), cloud runners (`gcloud run`, `kubectl`), and IAM role conventions.
* **Context Overload**: Providing an LLM with massive, thousand-page API documentation dumps floods the model's context window, increasing latency, inflating costs, and degrading reasoning quality.
* **Trial-and-Error Loops**: Without structured guidance, coding assistants frequently hallucinate deprecated SDK parameters, invalid directory structures, or broken authentication calls.

---

## 2. The Solution: Google Agents CLI & Agent Skills

To solve this friction, Google created the **Agents CLI (`agents-cli`)** and a suite of **7 specialized Agent Skills**.

### What is an Agent Skill?
An **Agent Skill** is a machine-readable directory containing a `SKILL.md` document that teaches AI coding assistants (such as Antigravity CLI, Claude Code, Cursor, Windsurf, or Codex) how to perform specific domain tasks.

```text
~/.agents/skills/google-agents-cli-adk-code/
├── SKILL.md                 # Core instructions with YAML frontmatter
└── references/              # Detailed API syntax, schemas, and gotchas
    ├── adk-python.md
    └── adk-workflows.md
```

### The Progressive Disclosure Principle
Skills adhere to the open Agent Skills specification (originally pioneered by Anthropic and adopted across the industry). Instead of loading all documentation at once:
1. **Discovery Phase**: Only short skill descriptions (~50 tokens each) are initially registered in the assistant's context.
2. **On-Demand Activation**: When you prompt your coding agent (e.g., *"Scaffold a billing agent with Cloud Run deployment"*), the assistant recognizes the need for `google-agents-cli-scaffold` and pulls the full instruction set into memory only for the duration of that task.

---

## 3. The 7 Bundled Google Agent Skills

Running `uvx google-agents-cli setup` installs 7 core skills:

| Skill Identifier | Capability Taught to Coding Assistant |
|---|---|
| `google-agents-cli-workflow` | Master development lifecycle, Phase 0 spec writing, code preservation rules, and model selection. |
| `google-agents-cli-scaffold` | Bootstrapping projects (`create`), adding cloud infra (`enhance`), and AST merges (`upgrade`). |
| `google-agents-cli-adk-code` | ADK Python API syntax (`LlmAgent`, tool type hints, callbacks, session state). |
| `google-agents-cli-eval` | The Quality Flywheel: datasets, LLM-as-judge scoring, failure clustering, and GEPA optimization. |
| `google-agents-cli-deploy` | Hosting targets: Agent Runtime vs Cloud Run vs GKE, Terraform IaC, and rollback. |
| `google-agents-cli-publish` | Registering agents in Gemini Enterprise and generating A2A agent cards. |
| `google-agents-cli-observability` | Distributed Cloud Tracing and BigQuery Agent Analytics plugin. |

---

## 4. Setting Up Your Environment

### Installation
```bash
# Install CLI tool globally via uv
uv tool install google-agents-cli

# Inject skills into all detected coding agents
agents-cli setup
```

### Verifying Setup
```bash
agents-cli info
```
This output prints your CLI version, Python environment, detected coding assistants, and the location of your global skills directory (`~/.agents/skills/`).
