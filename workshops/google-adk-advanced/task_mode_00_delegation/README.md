# 📋 Lesson: Task Mode Delegation (`request_task` & `finish_task`)

In standard chat mode (`mode="chat"`), agents delegate conversations via conversational transfers (`transfer_to_agent`). While natural for dialogue, enterprise workflows require **type-safe, schema-validated task delegation**.

In this lesson, you will learn how to use **Task Mode** (`mode="task"`).

---

## 🌟 Key Concept

When you define a sub-agent with `mode="task"`, `input_schema`, and `output_schema`:
1. **On Coordinator**: ADK automatically synthesizes a tool named `request_task_{worker_name}` with parameters validated against the worker's `input_schema`.
2. **On Worker**: ADK automatically attaches a tool named `finish_task` with parameters validated against the worker's `output_schema`.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant W as Task Worker

    C->>W: request_task_CodeReviewWorker(code_snippet=..., language="python")
    Note over W: Worker executes review
    W->>C: finish_task(issues_found=[...], quality_score=4, recommendation=...)
    Note over C: Coordinator receives validated schema
```

This guarantees that sub-agents cannot exit or respond with unstructured chit-chat; they must satisfy the Pydantic schema contract.

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `task_mode_00_delegation`.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
