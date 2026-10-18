# Module 02: The Development Inner Loop & Local Validation


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Module 02: The Development Inner Loop & Local Validation** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Module 02: The Development Inner Loop & Local Validation**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Module 02: The Development Inner Loop & Local Validation**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-agentcli`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

This module explores the high-velocity feedback loop for developing, testing, and formatting agents locally using `agents-cli playground`, `run`, and `lint`.

---

## 🎯 Concepts Covered

1. **The Web Playground (`agents-cli playground`)**:
   - Launches a local browser interface at `http://localhost:8080`.
   - Supports **hot reloading**: edit tools or prompts in `agent.py` and test instantly without restarting.
   - Provides split-pane inspection of raw LLM prompts, tool execution arguments, and latency traces.
2. **Terminal Smoke Testing (`agents-cli run`)**:
   - Run one-shot queries directly from your bash shell.
   - Use the `-v` flag to inspect raw streaming JSON events (partial tokens, function calls, function responses).
3. **Code Quality & Linting (`agents-cli lint`)**:
   - Enforces Ruff formatting, type safety (`ty check`), and docstring spell-checking (`codespell`) to prevent LLM tool hallucinations.

---

## 🚀 Hands-On Commands

### 1. Launch the Visual Playground
```bash
agents-cli playground
```
Open `http://localhost:8080` in Chrome to test your agent.

### 2. Run a Terminal Query
```bash
agents-cli run "Calculate tax on $250 for Miami, FL"
```

### 3. Run Verbose Event Stream
```bash
agents-cli run -v "Calculate tax on $250 for Miami, FL"
```

### 4. Format & Lint
```bash
agents-cli lint --fix
```
