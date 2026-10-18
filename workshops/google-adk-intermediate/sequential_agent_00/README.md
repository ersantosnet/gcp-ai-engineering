# 🔗 Lesson: Linear Pipeline Orchestration (`SequentialAgent`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

> [!WARNING]
> **Deprecated in ADK 2.0 (`@deprecated`):** `SequentialAgent` is deprecated in Google ADK 2.0+ in favor of graph-based [`Workflow`](../sequential_agent_00_workflow/README.md). The only remaining use case for `SequentialAgent` is when a sequential pipeline must be nested directly inside an `LlmAgent(sub_agents=[...])` list (until `Workflow` sub-agent nesting is supported).

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🔗 Lesson: Linear Pipeline Orchestration (`SequentialAgent`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🔗 Lesson: Linear Pipeline Orchestration (`SequentialAgent`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🔗 Lesson: Linear Pipeline Orchestration (`SequentialAgent`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In complex enterprise workflows, a single LLM prompt often struggles to perform multi-stage tasks accurately. **Linear pipeline orchestration** solves this problem by decomposing a composite workflow into specialized, single-purpose agents that run in a fixed sequence, passing data forward through shared session state.

In this lesson, you will learn how to use Google ADK's **`SequentialAgent`** and **`output_key`** to create a deterministic pipeline.

---

## 🌟 Architecture & Flow

In a `SequentialAgent`, sub-agents execute in strict order. The first agent writes its output to a specific key in the session state (`output_key="capital_city"`). The subsequent agent automatically consumes that value by referencing `{capital_city}` in its instruction prompt.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Runner as ADK Runner / Web UI
    participant Seq as SequentialAgent (root_agent)
    participant Capital as CapitalAgent
    participant Pop as PopulationAgent
    participant State as Session State

    User->>Runner: "What is the capital of France and its population?"
    Runner->>Seq: Execute pipeline
    Seq->>Capital: 1. Identify capital city
    Capital-->>Seq: "Paris"
    Seq->>State: Store output_key "capital_city" = "Paris"
    Seq->>Pop: 2. Resolve approx. population of {capital_city}
    Pop-->>Seq: "Approx. 2.1 million"
    Seq-->>Runner: Final aggregated response
    Runner-->>User: Deliver population response
```

---

## 🔑 Key Concepts

### 1. The `SequentialAgent` Orchestrator
A `SequentialAgent` accepts a list of `sub_agents` executed deterministically from first to last:
```python
from google.adk.agents import LlmAgent, SequentialAgent

root_agent = SequentialAgent(
    name="pipeline_agent",
    sub_agents=[capital_agent, population_agent],
)
```

### 2. State Passing with `output_key`
ADK agents share a session state dictionary. Setting `output_key` instructs the agent to persist its final text response directly to the session state:
```python
capital_agent = LlmAgent(
    name="capital_agent",
    model="gemini-3.8-flash",
    instruction="You are an agent that provides the capital city of a country.",
    output_key="capital_city",
)
```

### 3. Prompt Template Interpolation
Downstream agents can reference any state variable by enclosing the key in curly braces `{key_name}` inside their `instruction`:
```python
population_agent = LlmAgent(
    name="population_agent",
    model="gemini-3.8-flash",
    instruction="You are an agent that provides the approx. population of a given {capital_city}.",
)
```
When `population_agent` is invoked, ADK automatically renders `{capital_city}` with the value produced by `capital_agent`.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition exposing `root_agent = SequentialAgent(...)` for `adk web`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner script utilizing `Runner` and `SessionService` to run offline without a web browser.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder:
```bash
adk web
```
Open your browser, select **`sequential_agent_00`**, and enter:
```text
Japan
```
Watch the UI execute `capital_agent` (Tokyo) followed by `population_agent` (approx. 14 million).

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the headless script directly:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Multi-Agent Orchestration](https://adk.dev/workflows/)
* [Google ADK Sequential Pipelines](https://adk.dev/workflows/)
* [Google ADK Session State & Template Variables](https://adk.dev/sessions/state/)
