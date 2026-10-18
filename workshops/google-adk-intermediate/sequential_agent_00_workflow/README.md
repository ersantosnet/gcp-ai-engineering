# 📐 Lesson: Directed Workflow Pipelines (`google.adk.Workflow`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **📐 Lesson: Directed Workflow Pipelines (`google.adk.Workflow`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **📐 Lesson: Directed Workflow Pipelines (`google.adk.Workflow`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **📐 Lesson: Directed Workflow Pipelines (`google.adk.Workflow`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

While `SequentialAgent` provides a simple linear list of sub-agents, enterprise architectures often require graph-based representations where stages can be linked, branched, or extended into non-linear topologies.

In this lesson, you will learn how to use **`google.adk.Workflow`** to define a directed execution graph using explicit edges, and how state flows from writer nodes to consumer nodes.

---

## 🌟 Architecture & Directed Graph

The workflow is modeled as a Directed Acyclic Graph (DAG). Execution begins at the special `"START"` symbol and flows along defined edge chains.

```mermaid
flowchart LR
    Start(["START"]) --> Create["create_essay_agent<br/><i>(Generates draft)</i>"]
    Create -->|"output_key: essay_output"| Review["review_essay_agent<br/><i>(Critiques {essay_output})</i>"]
    Review --> Complete(["FINISH"])

    style Start fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style Create fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
    style Review fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Complete fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Runner as ADK Runner / Web UI
    participant WF as Workflow (root_agent)
    participant Writer as create_essay_agent
    participant State as Session State
    participant Reviewer as review_essay_agent

    User->>Runner: "Write an essay on Quantum Computing"
    Runner->>WF: Execute graph from START
    WF->>Writer: Run create_essay_agent
    Writer-->>WF: Essay content
    WF->>State: Store output_key "essay_output"
    WF->>Reviewer: Run review_essay_agent with {essay_output}
    Reviewer-->>WF: Feedback & recommendations
    WF-->>Runner: Stream final critique
    Runner-->>User: Display critique
```

---

## 🔑 Key Concepts

### 1. The `Workflow` Class
A `Workflow` coordinates graph-based execution by traversing edges declared in `edges`:
```python
from google.adk import Agent, Workflow

root_agent = Workflow(
    name="root_agent",
    edges=[("START", create_essay_agent, review_essay_agent)],
)
```

### 2. Tuple Edge Chaining
ADK allows you to chain multiple linear nodes conveniently in a single tuple:
* `("START", node_a, node_b)` is equivalent to:
  * `("START", node_a)`
  * `(node_a, node_b)`

### 3. State Propagation via `output_key`
Just like with `SequentialAgent`, `Agent` nodes can persist their output to shared state:
```python
create_essay_agent = Agent(
    name="create_essay_agent",
    instruction="Write an essay about the topic given by the user.",
    output_key="essay_output",
)
```
The downstream node references it in its instruction:
```python
review_essay_agent = Agent(
    name="review_essay_agent",
    instruction="Review the given essay {essay_output} and provide feedback.",
)
```

### 4. `SequentialAgent` vs `Workflow`

| Dimension | `SequentialAgent` | `Workflow` |
| :--- | :--- | :--- |
| **Topology** | Strictly linear (array of sub-agents) | Arbitrary graph (linear, branched, cyclic) |
| **Node Types** | Sub-agents (`LlmAgent`, `SequentialAgent`) | Agents, custom Python functions, router nodes |
| **Flexibility** | Best for quick, simple sequences | Best for production systems requiring conditional paths or loops |

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative `Workflow` definition exporting `root_agent` for `adk web`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone script running the workflow offline via `Runner` and `SessionService`.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` directory:
```bash
adk web
```
Select **`sequential_agent_00_workflow`** in the web interface and enter:
```text
The impact of artificial intelligence on renewable energy.
```
Watch the UI transition from essay generation directly to the reviewer critique.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the headless script in your console:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Workflows Documentation](https://adk.dev/workflows/)
* [Graph Edge Definitions and Nodes](https://adk.dev/workflows/#edges)
* [Session State & Context in Workflows](https://adk.dev/sessions/state/)
