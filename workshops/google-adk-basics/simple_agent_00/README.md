# 🐣 Lesson 00: Hello, Agent! (The Minimal LlmAgent)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🐣 Lesson 00: Hello, Agent! (The Minimal LlmAgent)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🐣 Lesson 00: Hello, Agent! (The Minimal LlmAgent)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🐣 Lesson 00: Hello, Agent! (The Minimal LlmAgent)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to your very first step with the **Google Agent Development Kit (ADK)**! This lesson introduces the most fundamental building block in ADK: the **`LlmAgent`**.

---

## 🌟 Concept & Motivation

In traditional software, functions execute deterministic instructions. In agentic AI, an **Agent** is an entity powered by a Large Language Model (LLM) that combines:
1. **Identity & Scope**: A descriptive `name` and `description` defining what the agent does.
2. **Brain**: A specific model identifier (e.g. `gemini-3.8-flash`).
3. **Behavioral Boundary**: System `instruction` (the system prompt) establishing persona, role, tone, and operational rules.

`simple_agent_00` strips away all tools, states, and complex orchestration to show you the bare minimum code needed to define a functional AI agent.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart LR
    subgraph DUAL_ENTRY["Dual-Entry Interface"]
        WEB["ADK Web UI (adk web)"]
        CLI["CLI Runner (agent_noweb.py)"]
    end

    subgraph RUNTIME["ADK Runtime"]
        RUNNER["Runner"]
        SESSION["InMemorySessionService"]
    end

    subgraph AGENT_DEF["agent.py"]
        ROOT["root_agent (LlmAgent)"]
        SYS["instruction: Helpful Assistant"]
    end

    subgraph MODEL["Google Gemini"]
        GEMINI["gemini-3.8-flash"]
    end

    WEB -->|"Imports"| ROOT
    CLI -->|"Imports"| ROOT
    CLI --> RUNNER
    RUNNER <--> SESSION
    RUNNER --> ROOT
    ROOT <-->|"System Prompt + Query"| GEMINI
```

---

## 🔍 Code Walkthrough

### 1. Declarative Definition (`agent.py`)
```python
from google.adk.agents import LlmAgent

root_agent = LlmAgent(
    name="simple_agent",
    model="gemini-3.8-flash",
    description="a simple agent that responds to user requests",
    instruction="You are a helpful assistant.",
)
```
- **`name`**: The unique identifier for this agent. In multi-agent systems, parent agents and routers use this name to dispatch tasks.
- **`model`**: Specifies the underlying Gemini model. `gemini-3.8-flash` offers ultra-low latency and strong reasoning for general tasks.
- **`instruction`**: The foundational system prompt passed to Gemini on every interaction turn.
- **`root_agent`**: The mandatory variable name exported at module level so `adk web` can automatically discover and mount the agent.

### 2. Standalone Offline Runner (`agent_noweb.py`)
```python
session_service = InMemorySessionService()
await session_service.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)

runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=session_service)
content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)

async for response in responses:
    if response.is_final_response:
        print(response.content.parts[0].text)
```
- **`InMemorySessionService`**: Stores chat history and turn events in RAM for the duration of the script.
- **`Runner`**: The central orchestrator that coordinates between your agent, the session service, and the Gemini API.
- **`is_final_response`**: Filters out intermediate streaming chunks and tool calls to capture the completed answer.

---

## 🚀 How to Run

### Option A: Interactive Web UI
From inside this directory:
```bash
adk web
```
Open `http://localhost:8000` in your browser to chat with your agent.

### Option B: Standalone Terminal Runner
Run without a browser:
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Every agent file in ADK should export a `root_agent` so CLI and Web tools can load it effortlessly.
- Provide clear, descriptive instructions; the LLM uses them as its primary operational directive.
- Always use `gemini-3.8-flash` for fast, cost-effective prototyping before switching to `gemini-4-argon` for deep reasoning.

---

## 📚 Official Documentation Links
- [Google ADK Agents Overview](https://adk.dev/agents/)
- [Google ADK LlmAgent Class Reference](https://adk.dev/agents/models/)
- [Gemini Models Guide](https://ai.google.dev/gemini-api/docs/models/gemini)
- [Prompt Design Best Practices](https://ai.google.dev/gemini-api/docs/prompting-intro)
