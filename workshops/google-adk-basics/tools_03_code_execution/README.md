# 💻 Lesson 08: Built-in Code Execution (Sandboxed Python Problem Solving)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **💻 Lesson 08: Built-in Code Execution (Sandboxed Python Problem Solving)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **💻 Lesson 08: Built-in Code Execution (Sandboxed Python Problem Solving)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **💻 Lesson 08: Built-in Code Execution (Sandboxed Python Problem Solving)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Language models are notoriously prone to math and arithmetic errors when relying on next-token prediction alone. In this lesson, you will empower your agent to write and execute real Python code using ADK's **`BuiltInCodeExecutor`**.

---

## 🌟 Concept & Motivation

Instead of expecting the LLM to mentally compute factorial calculations, matrix multiplications, or regex parsings:
- **`BuiltInCodeExecutor`**: Equips the agent with Gemini's server-side sandboxed Python environment.
- The model writes a Python script on the fly, executes it in an isolated container, captures the stdout/stderr, and uses the exact computed output to ground its response.
- Requires zero custom tool declarations or local docker containers.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant Agent as root_agent (code_executor)
    participant Gemini as Gemini 2.5 Flash
    participant Sandbox as Google Code Execution Sandbox

    User->>Agent: "Compute the 30th Fibonacci number and check if prime."
    Agent->>Gemini: User query + Code Execution Enabled
    Gemini->>Gemini: Generates Python code block
    Gemini->>Sandbox: Execute code in isolated container
    Sandbox-->>Gemini: stdout: "832040 (composite, divisible by 2)"
    Gemini-->>Agent: Natural language answer grounded in exact code output
    Agent-->>User: "The 30th Fibonacci number is 832,040, which is composite."
```

---

## 🔍 Code Walkthrough

### 1. Enabling Code Execution on LlmAgent (`agent.py`)
```python
from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor

root_agent = LlmAgent(
    name="code_execution_agent",
    model="gemini-3.8-flash",
    description="An agent that solves math, data analysis, and algorithmic problems using Python code execution.",
    instruction=(
        "You are an analytical assistant. When asked complex mathematical, data processing, "
        "or algorithmic questions, ALWAYS use Python code execution to calculate the exact answer."
    ),
    code_executor=BuiltInCodeExecutor(),
)
```
- **`code_executor=BuiltInCodeExecutor()`**: Activates the sandboxed execution environment on Gemini's infrastructure.

### 2. Running Offline (`agent_noweb.py`)
```python
query = "Calculate the 30th Fibonacci number and check if it is prime."
content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
The Web UI shows the executed Python script and container stdout alongside the assistant's reply.

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Use `BuiltInCodeExecutor` for financial math, string manipulation, date math, or data transformation.
- Combine with explicit instructions: *"Always verify calculations using Python code execution."*
- Code execution runs in a secure, sandboxed container with no network access, making it safe for arbitrary user inputs.

---

## 📚 Official Documentation Links
- [Google ADK Code Execution](https://adk.dev/tools-custom/)
- [Gemini Code Execution Guide](https://ai.google.dev/gemini-api/docs/code-execution)
