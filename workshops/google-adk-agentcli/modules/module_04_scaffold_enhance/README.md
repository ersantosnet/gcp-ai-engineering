# Module 04: Project Evolution — Scaffold Enhancement & 3-Way Upgrade


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Module 04: Project Evolution — Scaffold Enhancement & 3-Way Upgrade** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Module 04: Project Evolution — Scaffold Enhancement & 3-Way Upgrade**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Module 04: Project Evolution — Scaffold Enhancement & 3-Way Upgrade**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

This module demonstrates upgrading a local prototype into an enterprise cloud service using `agents-cli scaffold enhance` and keeping code up-to-date with `agents-cli scaffold upgrade`.

---

## 🎯 Concepts Covered

1. **In-Place Enhancement (`scaffold enhance`)**:
   - Injects production Dockerfile, Terraform configs, and CI/CD pipelines without touching your custom code in `app/agent.py`.
2. **The 3-Way AST Merge (`scaffold upgrade`)**:
   - Automatically merges newer CLI features and framework updates into boilerplate files while protecting your business logic from regressions.
3. **Enterprise CI/CD Automation**:
   - GitHub Actions or Google Cloud Build workflow executing `lint`, `eval run`, and conditional `deploy`.

---

## 🚀 Hands-On Commands

### 1. Enhance an Existing Prototype for Cloud Run
```bash
agents-cli scaffold enhance . --deployment-target cloud_run --cicd-runner github_actions
```

### 2. Preview 3-Way AST Upgrade
```bash
agents-cli scaffold upgrade --dry-run
```

### 3. Verify Enhanced Structure
Run the offline enhancement verification runner:
```bash
uv run python agent_noweb.py
```
