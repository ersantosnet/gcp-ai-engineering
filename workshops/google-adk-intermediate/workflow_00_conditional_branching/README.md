# 🌿 Lesson: Graph Workflow Conditional Branching (Router Node)

In earlier workflow lessons, edges executed sequentially (`("START", A, B)`). 

In this lesson, you will learn how to create **conditional branching** in `google.adk.workflow.Workflow`, where a router node dynamically steers execution down one of several alternative paths.

---

## 🌟 Key Concept

In ADK Workflows, a routing edge maps string routes to target agent nodes:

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

The router node is a standard Python function that inspects the input and returns an `Event` specifying `route`:

```python
def triage_router(node_input: str, ctx: Context) -> Event:
    if "urgent" in str(node_input).lower():
        return Event(output=node_input, route="urgent")
    return Event(output=node_input, route="standard")
```

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `workflow_00_conditional_branching`.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
