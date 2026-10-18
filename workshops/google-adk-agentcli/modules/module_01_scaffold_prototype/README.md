# Module 01: Spec-Driven Design & Prototype Scaffolding


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Module 01: Spec-Driven Design & Prototype Scaffolding** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Module 01: Spec-Driven Design & Prototype Scaffolding**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Module 01: Spec-Driven Design & Prototype Scaffolding**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

This module covers **Phase 0 (Understand & Spec)** and **Phase 1 (Scaffold)** using the Google Agents CLI.

---

## 🎯 Concepts Covered

1. **The Spec Gate (`.agents-cli-spec.md`)**:
   Before generating code, define the agent's core goal, tool dependencies, security constraints, and deployment preferences.
2. **Prototype-First Scaffolding (`agents-cli scaffold create`)**:
   - Starting with `--prototype` creates a lightweight, zero-cloud project for rapid local iteration.
   - Eliminates upfront cloud resource creation, Terraform complexity, and premature cost commitments.
3. **Generated Layout**:
   - `app/agent.py`: Agent logic, tool definitions, and `root_agent` export.
   - `tests/eval/`: Default evaluation datasets and metrics.
   - `GEMINI.md`: Coding assistant instructions automatically discovered by Antigravity CLI.

---

## 🚀 Hands-On Commands

### 1. Scaffold a New Prototype Agent
```bash
agents-cli scaffold create invoice-auditor --prototype --yes
```

### 2. Inspect the Specification
Read `.agents-cli-spec.md` to see how requirements are documented for both human teams and AI coding assistants.

### 3. Run the Prototype
- Standalone runner: `uv run python agent_noweb.py`
- Web playground: `agents-cli playground`
