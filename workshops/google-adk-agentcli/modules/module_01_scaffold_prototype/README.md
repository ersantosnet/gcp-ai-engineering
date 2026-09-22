# Module 01: Spec-Driven Design & Prototype Scaffolding


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Module 01: Spec-Driven Design & Prototype Scaffolding** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Module 01: Spec-Driven Design & Prototype Scaffolding**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 01: Spec-Driven Design & Prototype Scaffolding**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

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
2. **Prototype-First Scaffolding (`agents-cli create`)**:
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
agents-cli create invoice-auditor --prototype --yes
```

### 2. Inspect the Specification
Read [.agents-cli-spec.md](file://.agents-cli-spec.md) to see how requirements are documented for both human teams and AI coding assistants.

### 3. Run the Prototype
- Standalone runner: `uv run python agent_noweb.py`
- Web playground: `agents-cli playground`
