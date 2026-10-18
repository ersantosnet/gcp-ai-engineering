# 🤖 Lesson 06: Agents as Tools (Hierarchical AgentTool Composition)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🤖 Lesson 06: Agents as Tools (Hierarchical AgentTool Composition)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🤖 Lesson 06: Agents as Tools (Hierarchical AgentTool Composition)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🤖 Lesson 06: Agents as Tools (Hierarchical AgentTool Composition)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Why limit tools to simple Python functions? In this lesson, you will learn how to wrap an entire specialized AI agent into an **`AgentTool`**, allowing a coordinator agent to invoke sub-agents as callable tools.

---

## 🌟 Concept & Motivation

As agent architectures grow, single "monolithic" agents struggle with prompt clutter, tool confusion, and conflicting instructions.

The **Agent-as-a-Tool** pattern solves this:
- Specialized agents (e.g., a Database Query Agent, a Code Review Agent, or an Essay Writer) are created with their own models and instructions.
- The coordinator agent wraps these specialists using **`AgentTool(agent=specialist_agent)`**.
- When the coordinator needs specialized work done, it calls the sub-agent just like a standard function tool, inspects the returned text, and synthesizes the final user answer.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart TD
    subgraph USER_LAYER["User Interaction"]
        QUERY["User Query: 'Analyze TSMC chip manufacturing risks'"]
    end

    subgraph COORDINATOR["Coordinator Agent"]
        COORD["root_agent (StrategyCoordinator)"]
        TOOL_WRAPPER["AgentTool(agent=chip_specialist)"]
    end

    subgraph SPECIALIST["Sub-Agent"]
        SPECIALIST_AGENT["chip_specialist (LlmAgent)"]
        SPECIALIST_PROMPT["Expert Hardware & Supply Chain Instructions"]
    end

    QUERY --> COORD
    COORD --> TOOL_WRAPPER
    TOOL_WRAPPER -->|"Invokes sub-agent"| SPECIALIST_AGENT
    SPECIALIST_AGENT --> SPECIALIST_PROMPT
    SPECIALIST_AGENT -->|"Returns specialized report"| TOOL_WRAPPER
    TOOL_WRAPPER -->|"Tool output"| COORD
    COORD -->|"Final Synthesized Answer"| USER_LAYER
```

---

## 🔍 Code Walkthrough

### 1. Wrapping an Agent with AgentTool (`agent.py`)
```python
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool

# 1. Define the specialized expert agent
researcher_agent = LlmAgent(
    name="hardware_specialist",
    model="gemini-3.8-flash",
    description="Specialist in semiconductor manufacturing and supply chain analysis.",
    instruction="You are a deep-tech semiconductor analyst. Provide rigorous, concise supply-chain breakdowns.",
)

# 2. Wrap the specialist inside an AgentTool
researcher_tool = AgentTool(agent=researcher_agent)

# 3. Supply the wrapped agent as a tool to the coordinator
root_agent = LlmAgent(
    name="executive_coordinator",
    model="gemini-3.8-flash",
    description="Executive briefing assistant that delegates technical research to specialist agents.",
    instruction="When asked technical hardware questions, use the hardware_specialist tool to gather facts, then synthesize.",
    tools=[researcher_tool],
)
```

### 2. Executing the Coordinator Offline (`agent_noweb.py`)
```python
content = types.Content(role="user", parts=[types.Part.from_text(text="What are TSMC's geopolitical risks?")])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
```
- ADK handles the sub-agent execution lifecycle automatically within the same session.

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
In the Web UI, you will see the coordinator trigger an `AgentTool` invocation and display the sub-agent's reasoning chain.

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Use `AgentTool` when a sub-task requires its own persona, prompt space, or dedicated model tier (e.g. coordinator on Flash, specialist on Pro).
- Ensure the specialist agent has a clear `description`, as the coordinator uses it to decide when to call the tool.
- Sub-agents wrapped in `AgentTool` can themselves have tools!

---

## 📚 Official Documentation Links
- [Google ADK AgentTool Guide](https://adk.dev/tools-custom/)
- [Multi-Agent Design Patterns](https://adk.dev/workflows/)
