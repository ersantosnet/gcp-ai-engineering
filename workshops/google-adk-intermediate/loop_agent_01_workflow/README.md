# 🔁 Lesson: Cyclic Graph Workflows & Iterative Refinement


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🔁 Lesson: Cyclic Graph Workflows & Iterative Refinement** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🔁 Lesson: Cyclic Graph Workflows & Iterative Refinement**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🔁 Lesson: Cyclic Graph Workflows & Iterative Refinement**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

The most reliable way to achieve high-quality generative outputs is an **Iterative Refinement Loop**: an agent proposes a solution, an evaluation agent identifies flaws, and a refinement agent rewrites it until quality benchmarks are satisfied or a safety ceiling is reached.

In this lesson, you will learn how to build **cyclic graphs** in Google ADK using **`google.adk.workflow.Workflow`**, a Python router node (`check_refinement`), state iteration counters, and terminal event wrappers.

---

## 🌟 Architecture & Cyclic Graph

The workflow forms a directed graph with a feedback cycle:

```mermaid
flowchart TD
    Start(["START"]) --> Basic["basic_agent<br/><i>(Initial System Design)</i>"]
    Basic -->|"basic_arch_output"| Critique["critique_design_agent<br/><i>(Finds bottlenecks & flaws)</i>"]
    Critique -->|"critique_output"| Refine["refine_design_agent<br/><i>(Refines architecture)</i>"]
    Refine --> Router{"check_refinement<br/><i>(Python Router Node)</i>"}

    Router -- "route: 'refine'<br/>(iterations < 3 & not satisfied)" --> Critique
    Router -- "route: 'good'<br/>(Satisfied OR iterations >= 3)" --> Final["final_design<br/><i>(Terminal Node)</i>"]
    Final --> Complete(["FINISH"])

    style Start fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style Basic fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
    style Critique fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style Refine fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    style Router fill:#fffde7,stroke:#fbc02d,stroke-width:2px
    style Final fill:#e0f2f1,stroke:#00897b,stroke-width:2px
    style Complete fill:#eceff1,stroke:#607d8b,stroke-width:2px
```

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant WF as Workflow
    participant Basic as basic_agent
    participant Critique as critique_design_agent
    participant Refine as refine_design_agent
    participant Router as check_refinement
    participant State as Context.state

    User->>WF: "Design a high-throughput video transcoding pipeline"
    WF->>Basic: Generate initial design
    Basic-->>WF: Draft design (basic_arch_output)
    
    loop Refinement Cycle (Up to 3 iterations)
        WF->>Critique: Evaluate current design
        Critique-->>WF: Critique report (critique_output)
        WF->>Refine: Revise design based on critique
        Refine-->>WF: Revised design text
        WF->>Router: Inspect output & iteration count
        Router->>State: Increment iterations count
        alt Satisfied ("The design is good") OR max iterations reached
            Router-->>WF: route="good"
        else Needs improvement
            Router-->>WF: route="refine" (Loop back to critique)
        end
    end

    WF->>WF: Execute final_design terminal node
    WF-->>User: Return polished architecture
```

---

## 🔑 Key Concepts

### 1. Declaring Cyclic Edges
In `google.adk.workflow.Workflow`, an edge dictionary can target an earlier node in the execution graph, establishing a loop:
```python
workflow = Workflow(
    name="architecture_workflow",
    edges=[
        ("START", basic_agent),
        (basic_agent, critique_design_agent),
        (critique_design_agent, refine_design_agent),
        (refine_design_agent, check_refinement),
        (check_refinement, {
            "refine": critique_design_agent,  # Loop back edge
            "good": final_design,              # Exit path
        })
    ]
)
```

### 2. Python Router Function
Router nodes are ordinary Python functions that take `(node_input: str, ctx: Context)` and return a `google.adk.events.Event`:
```python
def check_refinement(node_input: str, ctx: Context) -> Event:
    # 1. Track iteration count in session state
    iterations = ctx.state.get("iterations", 0) + 1
    state_delta = {"iterations": iterations}
    
    # 2. Evaluate termination condition
    if "The design is good" in node_input or iterations >= 3:
        return Event(output=node_input, route="good", state=state_delta)
    else:
        return Event(output=node_input, route="refine", state=state_delta)
```

### 3. State Deltas (`state=state_delta`)
Returning `state=state_delta` in an `Event` seamlessly updates the shared session state dictionary across turns and loop iterations without mutating global variables.

### 4. Terminal Node Formatting
To ensure the final output renders cleanly in the ADK Web UI, the terminal node packages the final text inside a `types.Content(role="model")`:
```python
def final_design(node_input: str) -> Event:
    content = types.Content(role="model", parts=[types.Part(text=node_input)])
    return Event(content=content, output=node_input)
```

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition exposing `root_agent = workflow` for `adk web`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner script utilizing `Runner` and `SessionService` with step-by-step terminal output.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` directory:
```bash
adk web
```
Select **`loop_agent_01_workflow`** and prompt:
```text
Design a distributed order fulfillment system with inventory locking.
```
Observe the graph execution in the browser as the critique and refinement agents iterate before finalizing.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script in your terminal:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Graph Workflows](https://adk.dev/workflows/)
* [Workflow Router Nodes & Conditional Edges](https://adk.dev/workflows/#router-nodes)
* [Context and Session State Management](https://adk.dev/sessions/state/)
* [Events and State Deltas](https://adk.dev/events/)
