# 🌿 Lesson: Graph Workflow Conditional Branching (Router Node)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🌿 Lesson: Graph Workflow Conditional Branching (Router Node)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🌿 Lesson: Graph Workflow Conditional Branching (Router Node)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🌿 Lesson: Graph Workflow Conditional Branching (Router Node)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In earlier workflow lessons, graph edges executed sequentially (`("START", A, B)`). In real-world enterprise architectures, you need **deterministic conditional branching**: routing user requests down completely different sub-graphs based on classification, intent, customer tier, or data payloads.

In this lesson, you will learn how to implement conditional branching in **`google.adk.workflow.Workflow`** using a Python router node and route-mapped edges.

---

## 🌟 Architecture & Branching Graph

The workflow starts at `"START"`, passes into a Python triage function (`triage_router`), which inspects the prompt and emits an `Event` with `route="urgent"` or `route="standard"`. The graph engine then dispatches exclusively to the chosen branch:

```mermaid
flowchart TD
    Start(["START"]) --> Router{"triage_router<br/><i>(Python Classification Node)</i>"}

    Router -- "route == 'urgent'<br/>(Outage / Sev-1 / Emergency)" --> Urgent["UrgentIncidentAgent<br/><i>(Emergency Triage Protocol)</i>"]
    Router -- "route == 'standard'<br/>(General inquiries)" --> Standard["StandardInquiryAgent<br/><i>(Helpful Standard Guidance)</i>"]

    Urgent --> Output([Incident Response])
    Standard --> Output

    style Start fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style Router fill:#fffde7,stroke:#fbc02d,stroke-width:2px
    style Urgent fill:#ffebee,stroke:#c62828,stroke-width:2px
    style Standard fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style Output fill:#eceff1,stroke:#607d8b,stroke-width:2px
```

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Runner as ADK Runner / Web UI
    participant WF as Workflow (root_agent)
    participant Router as triage_router
    participant Urgent as UrgentIncidentAgent

    User->>Runner: "CRITICAL: Database cluster is down in us-central1!"
    Runner->>WF: Start workflow
    WF->>Router: Forward node_input
    Note over Router: Checks urgent_keywords.<br/>Matches 'critical' and 'down'.
    Router-->>WF: Return Event(output=..., route="urgent")
    WF->>Urgent: Dispatch to UrgentIncidentAgent
    Urgent-->>WF: Immediate emergency protocol steps
    WF-->>Runner: Deliver incident response
    Runner-->>User: Display emergency triage guide
```

---

## 🔑 Key Concepts

### 1. Dictionary-Mapped Routing Edges
Instead of a single target node, an edge can be defined with a Python dictionary mapping string routes to target agent nodes:
```python
workflow = Workflow(
    name="triage_workflow",
    edges=[
        ("START", triage_router),
        (triage_router, {
            "urgent": urgent_incident_agent,    # Path A
            "standard": standard_inquiry_agent,  # Path B
        })
    ]
)
```

### 2. The Router Function Signature
The router node is a standard Python callable that accepts `(node_input: str, ctx: Context)` and returns a `google.adk.events.Event`:
```python
def triage_router(node_input: str, ctx: Context) -> Event:
    text = str(node_input).lower()
    urgent_keywords = ["outage", "production down", "urgent", "sev-1", "emergency", "critical"]
    
    if any(kw in text for kw in urgent_keywords):
        return Event(output=node_input, route="urgent")
    return Event(output=node_input, route="standard")
```

### 3. Separation of Concerns
By separating the deterministic rule-based router (`triage_router`) from the LLM prompt instructions, you eliminate non-deterministic routing hallucinations and drastically reduce prompt latency.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition of the workflow and agents exporting `root_agent` for `adk web`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner script testing both the urgent and standard branches offline.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder:
```bash
adk web
```
Select **`workflow_00_conditional_branching`**. Test with:
* *"The production database cluster crashed!"* → invokes `UrgentIncidentAgent`.
* *"How do I update my profile picture?"* → invokes `StandardInquiryAgent`.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script directly:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Graph Workflows](https://adk.dev/workflows/)
* [Conditional Routing & Branching Edges](https://adk.dev/workflows/#router-nodes)
* [Events and Output Routing](https://adk.dev/events/)
