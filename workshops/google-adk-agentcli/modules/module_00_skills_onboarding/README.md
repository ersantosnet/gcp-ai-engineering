# Module 00: Skills Onboarding & Environment Verification


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Module 00: Skills Onboarding & Environment Verification** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Module 00: Skills Onboarding & Environment Verification**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 00: Skills Onboarding & Environment Verification**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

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
