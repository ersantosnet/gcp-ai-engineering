# Module 00: Skills Onboarding & Environment Verification


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Module 00: Skills Onboarding & Environment Verification** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Module 00: Skills Onboarding & Environment Verification**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Module 00: Skills Onboarding & Environment Verification**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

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
