# 🔄 Educational Reference: Iterative Loops (`LoopAgent` [Deprecated])


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

> [!WARNING]
> **Deprecated in ADK 2.0 (`@deprecated`):** `LoopAgent` and `SequentialAgent` are deprecated in Google ADK 2.0+ in favor of graph-based [`Workflow` cyclic edges](../loop_agent_01_workflow/README.md). The only remaining use case for `LoopAgent` is when an iterative loop must be nested directly inside an `LlmAgent(sub_agents=[...])` list.

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🔄 Educational Reference: Iterative Loops (`LoopAgent` [Deprecated])** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🔄 Educational Reference: Iterative Loops (`LoopAgent` [Deprecated])**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🔄 Educational Reference: Iterative Loops (`LoopAgent` [Deprecated])**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> [!NOTE]
> **Educational & Migration Context**
> In early versions of Google ADK, repetitive agent interactions were implemented using the `LoopAgent` class. In modern ADK, iterative refinement loops are modeled as **Cyclic Graphs using `google.adk.workflow.Workflow`** (as demonstrated in [`loop_agent_01_workflow`](../loop_agent_01_workflow/README.md)).
> This lesson is preserved as an educational reference to illustrate the evolution of loop semantics in agentic engineering.

---

## 🌟 Architecture & Conceptual Flow

The iterative refinement pattern uses three agent roles:
1. **Generator (`BasicArchagent`)**: Proposes the initial solution.
2. **Critique Agent (`critique_agent`)**: Analyzes the solution for defects, security risks, or scalability bottlenecks.
3. **Refiner Agent (`refine_agent`)**: Modifies the design incorporating the critique.

```mermaid
flowchart TD
    Start([User Request]) --> Gen["BasicArchagent<br/><i>(Generates Initial Architecture)</i>"]
    Gen -->|"basic_arch_output"| LoopSubGraph

    subgraph LoopSubGraph["LoopAgent (Repeats up to max_iterations = 3)"]
        direction TB
        Critique["critique_agent<br/><i>Evaluates design</i>"] -->|"critique_output"| Refine["refine_agent<br/><i>Improves design or emits 'The design is good'</i>"]
        Refine -.->|"Iterate if needed"| Critique
    end

    LoopSubGraph --> Output([Final Architecture Design])

    style Gen fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
    style LoopSubGraph fill:#fff8e1,stroke:#fbc02d,stroke-width:2px,stroke-dasharray: 5 5
    style Critique fill:#ffebee,stroke:#c62828
    style Refine fill:#e8f5e9,stroke:#2e7d32
```

---

## 🔑 Key Concepts in `LoopAgent`

### 1. The `LoopAgent` Construct
The `LoopAgent` took an ordered list of `sub_agents` and re-executed them in order for up to `max_iterations`:
```python
from google.adk.agents import LoopAgent

loop_agent = LoopAgent(
    name="loop_agent",
    sub_agents=[critique_design_agent, refine_design_agent],
    max_iterations=3,
)
```

### 2. Composition with `SequentialAgent`
Because the generator should run only once before the loop begins, `BasicArchagent` and `LoopAgent` were combined inside a `SequentialAgent`:
```python
root_agent = SequentialAgent(
    name="sequential_agent",
    sub_agents=[basic_agent, loop_agent],
)
```

---

## ⚖️ Why `LoopAgent` Was Deprecated in Favor of `Workflow`

While simple to write, `LoopAgent` had key architectural limitations in production:

| Limitation | `LoopAgent` (Deprecated) | `Workflow` Graph (Modern) |
| :--- | :--- | :--- |
| **Exit Conditions** | Relied heavily on fixed iteration count or unprompted termination | Deterministic Python router nodes (`check_refinement`) returning explicit routes |
| **State Counters** | Opaque internal iteration loop | Explicit session state mutations (`ctx.state["iterations"] += 1`) |
| **Branching Topologies** | Rigid linear loop (A → B → A) | Full arbitrary cyclic graphs with branching routes |
| **Auditability** | Difficult to pinpoint early-exit decisions | Every transition emits a discrete, inspectable `Event` |

For the recommended modern approach, see [`loop_agent_01_workflow`](../loop_agent_01_workflow/README.md).

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition exposing `root_agent` using `LoopAgent`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner script testing the loop offline.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
```bash
adk web
```
Select **`loop_agent_00_deprecated`** and request a design:
```text
Design a scalable real-time notification service for 10 million users.
```

### 2. Standalone Terminal Runner (`agent_noweb.py`)
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Modern Cyclic Workflows in ADK](https://adk.dev/workflows/)
* [Agent Iteration & Control Patterns](https://adk.dev/workflows/)
