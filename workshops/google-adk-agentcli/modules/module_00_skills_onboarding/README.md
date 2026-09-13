# Module 00: Skills Onboarding & Environment Verification

This foundational module introduces the **Google Agent Skills** standard and guides you through installing and verifying the skills toolkit in your local AI coding assistants.

---

## 🎯 Concepts Covered

1. **What is an Agent Skill?**:
   An open format standard that equips AI coding assistants (Antigravity CLI, Claude Code, Cursor, Windsurf, Codex) with specialized domain capabilities.
2. **The `agents-cli setup` Command**:
   Installs the `google-agents-cli` Python package via `uv tool` and runs `npx skills add google/agents-cli` to register the 7 core skills into your coding agent's configuration.
3. **The 7 Core Skills**:
   - `google-agents-cli-workflow`: Lifecycle conventions & Phase 0 spec templates.
   - `google-agents-cli-scaffold`: Project bootstrapping (`create`, `enhance`, `upgrade`).
   - `google-agents-cli-adk-code`: Google ADK Python API syntax, tools, callbacks, and state.
   - `google-agents-cli-eval`: The Quality Flywheel, datasets, and LLM-as-judge scoring.
   - `google-agents-cli-deploy`: Deployment to Agent Runtime, Cloud Run, and GKE.
   - `google-agents-cli-publish`: Registering in Gemini Enterprise & A2A agent cards.
   - `google-agents-cli-observability`: Distributed Cloud Trace & BigQuery Agent Analytics.

---

## 🚀 Hands-On Exercise

### 1. Run Diagnostic Verification
Execute the verification script to inspect your installed tools and registered skills:
```bash
uv run python verify_environment.py
```

### 2. Install / Refresh Skills
If skills are missing, run:
```bash
agents-cli setup
```

### 3. Run the Onboarding Agent
Test the onboarding verification agent:
- Standalone runner: `uv run python agent_noweb.py`
- Web playground: `adk web .` or `agents-cli playground`
