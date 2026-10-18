# ⚡ Google Agents CLI (`agents-cli`) Command Cheatsheet

A concise, high-speed command reference for all `agents-cli` commands, subcommands, and flags.

---

## 🛠️ 1. Setup & Environment

```bash
# Install CLI and inject skills into all detected coding agents
agents-cli setup

# Target specific agents or install locally in workspace scope
agents-cli setup --workspace --agent claude-code --agent antigravity-cli

# Preview setup changes without executing
agents-cli setup --dry-run

# Force update all installed skills to latest versions
agents-cli update -y

# Display project configuration, CLI version, and install paths
agents-cli info
```

---

## 🏗️ 2. Project Scaffolding

```bash
# Create minimal local prototype (skips heavy cloud infra setup)
agents-cli scaffold create <project-name> --prototype --yes

# Create with explicit template and deployment target
agents-cli scaffold create <project-name> \
  --agent adk \
  --deployment-target cloud_run \
  --region us-central1

# Enhance existing project in-place with cloud deployment & CI/CD
agents-cli scaffold enhance . --deployment-target agent_runtime
agents-cli scaffold enhance . --cicd-runner github_actions

# Upgrade project to newer CLI version (preserves customized business logic)
agents-cli scaffold upgrade --auto-approve
```

---

## 💻 3. Development Inner Loop

```bash
# Launch hot-reload visual web playground
agents-cli playground
agents-cli playground --port 8081

# Run single-turn terminal smoke test
agents-cli run "What is the status of invoice #48291?"

# Run with verbose streaming JSON events
agents-cli run -v "Check system health"

# Format and lint code quality (Ruff, type checks, codespell)
agents-cli lint
agents-cli lint --fix
agents-cli lint --mypy
```

---

## 📊 4. Evaluation & The Quality Flywheel

```bash
# Synthesize dynamic multi-turn conversation cases
agents-cli eval dataset synthesize --count 10

# Execute agent inference over dataset and grade traces (chained shortcut)
agents-cli eval run

# Separate inference generation from grading
agents-cli eval generate --dataset tests/eval/datasets/custom.json
agents-cli eval grade --traces artifacts/traces/traces_latest.json

# Diff candidate evaluation scorecards against a baseline
agents-cli eval compare artifacts/grade_results/baseline.json artifacts/grade_results/new.json

# Cluster failure modes using LLM analysis
agents-cli eval analyze --eval-result artifacts/grade_results/latest.json

# Auto-tune agent system prompt using evaluation feedback (ADK GEPA)
agents-cli eval optimize
```

---

## ☁️ 5. Infrastructure, Deployment & Publishing

```bash
# Provision single-project Terraform infrastructure (telemetry, buckets, SA)
agents-cli infra single-project --project $PROJECT_ID

# Deploy agent to target
agents-cli deploy --dry-run
agents-cli deploy
agents-cli deploy --status

# Register deployed agent with Gemini Enterprise (Native ADK mode)
agents-cli publish gemini-enterprise \
  --registration-type adk \
  --agent-runtime-id projects/123/locations/us-central1/reasoningEngines/456 \
  --gemini-enterprise-app-id projects/123/locations/global/collections/default_collection/engines/my-app

# Register deployed agent with Gemini Enterprise (A2A Protocol mode)
agents-cli publish gemini-enterprise \
  --agent-card-url https://my-service.run.app/a2a/app/.well-known/agent-card.json \
  --gemini-enterprise-app-id projects/123/locations/global/collections/default_collection/engines/my-app
```
