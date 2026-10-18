# 🧠 Lesson 09: Session State & Dynamic Templating ({key})


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🧠 Lesson 09: Session State & Dynamic Templating ({key})** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🧠 Lesson 09: Session State & Dynamic Templating ({key})**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🧠 Lesson 09: Session State & Dynamic Templating ({key})**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In conversational workflows, agents must remember user preferences and mutate shared scratchpads. In this lesson, you will master **Session State**, `{key}` prompt substitution, and state mutation via **`ToolContext.state`**.

---

## 🌟 Concept & Motivation

Conversation history records what was said, but **State** records what is *true right now*.

ADK provides two powerful state mechanisms:
1. **Dynamic Prompt Templating (`{key}` and `{key?}`)**: You can insert `{user_name}` directly into your agent's `instruction`. When the agent runs, ADK replaces `{key}` with the live value from `session.state["key"]`. Adding a `?` (`{key?}`) prevents `KeyError` if the key is not yet set.
2. **`ToolContext.state`**: Custom tools can accept a `tool_context: ToolContext` argument to read and modify `session.state` directly during execution.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart TD
    subgraph SESSION["Session Memory (session.state)"]
        STATE_PREF["preferred_language: 'Python'"]
        STATE_USER["user_name: 'Alice'"]
    end

    subgraph PROMPT_ENGINE["Dynamic Prompt Engine"]
        TEMPLATE["instruction: 'Help {user_name}. Preferred language: {preferred_language?}'"]
        HYDRATED["Hydrated Instruction: 'Help Alice. Preferred language: Python'"]
    end

    subgraph TOOL_LAYER["State Mutating Tool"]
        SET_TOOL["set_preference(language='Rust')"]
        CONTEXT["tool_context.state['preferred_language'] = 'Rust'"]
    end

    SESSION -->|"Substitutes into"| TEMPLATE
    TEMPLATE --> HYDRATED
    HYDRATED --> AGENT["LlmAgent (Gemini 2.5 Flash)"]
    AGENT -->|"Calls tool"| SET_TOOL
    SET_TOOL --> CONTEXT
    CONTEXT -->|"Updates"| SESSION
```

---

## 🔍 Code Walkthrough

### 1. Templated Instructions & State Mutating Tools (`agent.py`)
```python
from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext

def set_preferred_language(language: str, tool_context: ToolContext) -> dict:
    """Updates the user's preferred programming language in the session state."""
    # Direct write to session state scratchpad
    tool_context.state["preferred_language"] = language
    return {"status": "success", "updated_language": language}

root_agent = LlmAgent(
    name="stateful_agent",
    model="gemini-3.8-flash",
    description="An agent demonstrating session state templating and mutations.",
    # Note the {preferred_language?} template syntax!
    instruction=(
        "You are a coding assistant. The user's preferred language is: {preferred_language?}. "
        "When writing code examples, always use their preferred language if set. "
        "Use set_preferred_language whenever the user mentions a new preference."
    ),
    tools=[set_preferred_language],
)
```

### 2. Multi-Turn State Evolution (`agent_noweb.py`)
```python
# Turn 1: User specifies a preference
await ask_agent(runner, "I prefer coding in Python.")
# The tool runs and sets session.state["preferred_language"] = "Python"

# Turn 2: User asks for an example without mentioning language
await ask_agent(runner, "Show me how to read a file.")
# The hydrated instruction now contains "preferred language is: Python", so Gemini writes Python code!
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
The Web UI side-panel lets you inspect and edit `session.state` live!

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Use `{key?}` with a question mark whenever the state variable is optional or might not be populated during the first turn.
- Tools that need state access must accept `tool_context: ToolContext` as an argument.
- State persists across turns for the entire lifetime of that `session_id`.

---

## 📚 Official Documentation Links
- [Google ADK Session State Guide](https://adk.dev/sessions/state/)
- [ToolContext & State Mutation](https://adk.dev/context/)
