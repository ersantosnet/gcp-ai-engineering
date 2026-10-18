# 🌿 Lesson: Advanced Graph Workflows & Node Suspension (`RequestInput`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🌿 Lesson: Advanced Graph Workflows & Node Suspension (`RequestInput`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🌿 Lesson: Advanced Graph Workflows & Node Suspension (`RequestInput`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🌿 Lesson: Advanced Graph Workflows & Node Suspension (`RequestInput`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

While basic workflows support linear edge sequences or simple binary splits, real-world enterprise architectures demand **complex directed graphs**: multi-category routing, distinct business process automation pipelines, and **Human-in-the-Loop workflow suspensions** that interrupt a node, pause execution, and safely wait for human sign-off without dropping session context.

In this lesson, you will learn how to build advanced graph workflows in Google ADK using **`Workflow`**, classifier nodes, and **`RequestInput`** for node suspension.

---

## 🌟 Architecture & Suspension Flow

The workflow is modeled as a directed graph where an LLM classifier categorizes inbound requests, a router node evaluates the classification output and dispatches execution, and specialized handler nodes process the work. When critical operations are encountered, the handler yields `RequestInput`, suspending the entire workflow until an operator intervenes:

```mermaid
flowchart TD
    Start(["START"]) --> Classifier["classifier<br/><i>(LLM Intent Classification)</i>"]
    Classifier --> Router{"router<br/><i>(Dispatches to Category)</i>"}

    Router -- "route: 'BUG'" --> Bug["bug_handler<br/><i>(Yields RequestInput if not approved)</i>"]
    Router -- "route: 'CUSTOMER_SUPPORT'" --> Support["customer_support_handler<br/><i>(Dispatches support queue)</i>"]
    Router -- "route: 'LOGISTICS'" --> Logistics["logistics_handler<br/><i>(Dispatches warehouse lookup)</i>"]

    Bug -- "Yields RequestInput" --> Suspended(["⏸️ Workflow Suspended<br/>(Awaiting Human Input)"])
    Suspended -- "Operator submits 'YES'" --> Resumed["bug_handler resumes<br/><i>(Deploys hotfix patch)</i>"]
    
    Support --> Finish(["FINISH"])
    Logistics --> Finish
    Resumed --> Finish

    style Start fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style Classifier fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
    style Router fill:#fffde7,stroke:#fbc02d,stroke-width:2px
    style Bug fill:#ffebee,stroke:#c62828,stroke-width:2px
    style Suspended fill:#fce4ec,stroke:#ad1457,stroke-width:2px,stroke-dasharray: 5 5
    style Resumed fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
```

```mermaid
sequenceDiagram
    autonumber
    actor User as Automated Alert / User
    participant WF as Workflow Engine
    participant Classifier as classifier
    participant Handler as bug_handler
    actor Operator as Human Incident Commander

    User->>WF: "Critical payment gateway crash bug"
    WF->>Classifier: Classify request
    Classifier-->>WF: "BUG"
    WF->>Handler: Dispatch to bug_handler
    Note over Handler: Detects high-severity bug.<br/>No prior approval in ctx.resume_inputs.
    Handler-->>WF: Yield RequestInput(interrupt_id="bug_approval", message="Authorize hotfix?")
    Note over WF: Node marked interrupted.<br/>Workflow transitions to SUSPENDED.
    WF-->>Operator: Render approval prompt in UI / API
    
    Operator->>WF: Submit resume input: "YES"
    Note over WF: Populates ctx.resume_inputs.<br/>Wakes up bug_handler.
    WF->>Handler: Resume execution with operator input
    Handler-->>WF: "Hotfix authorized and deployed!"
    WF-->>Operator: Final confirmation
```

---

## 🔑 Key Concepts

### 1. Nodes and Edges in `Workflow`
As illustrated in Google's ADK Graph architecture:
* **Nodes**: Can be `BaseAgent` instances, `BaseTool` instances, or custom Python callable functions.
* **Edges**: Connect nodes deterministically or conditionally via router dictionaries.

### 2. The `RequestInput` Primitive
To pause a workflow node, yield a `google.adk.events.RequestInput` object:
```python
from google.adk.events import RequestInput

def bug_handler(node_input: str, ctx: Context):
    resume_input = ctx.resume_inputs.get("bug_approval") if ctx.resume_inputs else None

    if resume_input is None:
        # Halt execution and wait for human response
        yield RequestInput(
            interrupt_id="bug_approval",
            message="Critical bug detected: Authorize hotfix deployment? (YES/NO)",
        )
        return

    # Process human operator input upon resumption
    if "YES" in str(resume_input).upper():
        yield Event(output="Hotfix deployed successfully!")
```

### 3. Workflow State Resumability
When `RequestInput` is emitted, ADK checkpoints the node state into session storage. When resumed, ADK skips previously completed nodes and resumes execution directly at the interrupted node.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition of the graph workflow, classifier agent, router, and `bug_handler` with `RequestInput`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner showing the suspension lifecycle and subsequent human resumption offline.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-advanced` folder:
```bash
adk web
```
Select **`workflow_01_complex_graph_suspension`**. Enter:
```text
Critical memory leak bug in auth service!
```
Watch the workflow pause and display the interactive human approval challenge directly in the browser!

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script directly:
```bash
cd workflow_01_complex_graph_suspension
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Graph Workflows](https://adk.dev/workflows/)
* [Workflow HITL & Node Interruption](https://adk.dev/workflows/#human-in-the-loop)
* [Events and RequestInput Reference](https://adk.dev/events/)
