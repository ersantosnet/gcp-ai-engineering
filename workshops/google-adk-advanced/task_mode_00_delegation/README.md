# Type-Safe Task Delegation with Task Mode (`mode="task"`)

> **ADK Architecture Pillar:** **Build** — Enforcing strict, schema-validated Pydantic contracts between coordinator and worker agents (`request_task` & `finish_task`) rather than open-ended conversational routing.

---

## 🎯 Architectural Purpose

In standard conversational routing (`mode="chat"`), agents transfer control using natural dialogue (`transfer_to_agent`). While intuitive for open customer support, enterprise pipelines require:
1. **Schema Validation**: Inputs provided to worker agents must strictly adhere to validated Pydantic models.
2. **Determinism**: The worker agent must terminate its turn by producing structured output matching an `output_schema`.
3. **Prevention of Unbounded Chit-Chat**: The worker agent is restricted from making unnecessary conversational digressions and must invoke its generated `finish_task` tool.

In Google ADK, setting `mode="task"` on an agent automatically synthesizes:
- **`request_task_{worker_name}`**: Injected into the coordinator's available tools.
- **`finish_task`**: Injected into the worker's available tools to commit results back to the coordinator.

---

## 🏗️ Architecture & Delegation Sequence

```mermaid
sequenceDiagram
    autonumber
    actor User as Engineer
    participant C as Architecture Coordinator
    participant W as Code Review Worker (mode="task")

    User->>C: "Review this Python caching function."
    Note over C: Coordinator selects synthesized task tool
    C->>W: request_task_CodeReviewWorker(code_snippet=..., language="python")
    Note over W: Worker executes focused code review
    W->>C: finish_task(issues_found=[...], quality_score=4, recommendation=...)
    Note over C: Coordinator receives validated Pydantic output
    C-->>User: Synthesizes final architectural assessment
```

---

## 🔍 Core Component Breakdown

| Component | Setting / Parameter | Description |
|---|---|---|
| **Delegation Mode** | `mode="task"` | Restricts agent to single-turn task execution with explicit input/output contracts. |
| **Input Schema** | `input_schema=CodeReviewRequest` | Pydantic model defining typed arguments expected by the worker. |
| **Output Schema** | `output_schema=CodeReviewResult` | Pydantic model defining structured fields required in `finish_task`. |
| **Coordinator Tool** | `request_task_{worker_name}` | Auto-generated tool allowing parent agents to dispatch tasks to workers. |
| **Worker Tool** | `finish_task` | Auto-generated tool used by the worker to conclude execution and return structured data. |

---

## 💻 Code Walkthrough

### 1. Pydantic Contracts & Worker Definition (`agent.py`)

```python
from pydantic import BaseModel, Field
from google.adk.agents import Agent


class CodeReviewRequest(BaseModel):
    code_snippet: str = Field(description="The Python source code to review")
    language: str = Field(default="python")


class CodeReviewResult(BaseModel):
    quality_score: int = Field(description="Score from 1 to 5")
    issues_found: list[str] = Field(description="List of bugs or code smells")
    recommendation: str = Field(description="Actionable refactoring suggestion")


worker = Agent(
    name="CodeReviewWorker",
    model="gemini-2.5-flash",
    mode="task",
    input_schema=CodeReviewRequest,
    output_schema=CodeReviewResult,
    instruction="Analyze code snippets and return findings via finish_task.",
)

root_agent = Agent(
    name="ArchitectureCoordinator",
    model="gemini-2.5-flash",
    instruction="Coordinate architectural tasks and delegate code reviews to CodeReviewWorker.",
    sub_agents=[worker],
)
```

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable offline runner
uv run python agent_noweb.py

# Option B: Run in ADK Web UI
adk web
```

---

## 🔗 Official Documentation Links

- [Google ADK Task Mode Delegation](https://adk.dev/agents/task-mode/)
- [Pydantic Validation in ADK Agents](https://adk.dev/agents/schemas/)
- [Multi-Agent Orchestration Patterns](https://adk.dev/agents/multi-agent/)
