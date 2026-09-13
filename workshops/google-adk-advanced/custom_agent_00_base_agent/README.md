# Bespoke Orchestration via `BaseAgent` Subclassing

> **ADK Architecture Pillar:** **Build** — Taking full control over execution loops, fallback pyramids, and custom streaming pipelines by subclassing `google.adk.agents.BaseAgent` and implementing `_run_async_impl`.

---

## 🎯 Architectural Purpose

While ADK provides built-in orchestrators (`SequentialAgent`, `ParallelAgent`, `Workflow`), enterprise production systems often demand:
1. **Model Fallback Pyramids**: Attempting inference with a fast/inexpensive model (e.g., `gemini-2.5-flash`), catching rate limits or validation errors, and dynamically falling back to a reasoning model (e.g., `gemini-2.5-pro`).
2. **Deterministic Algorithmic Control**: Interleaving heuristic business algorithms with LLM invocations without relying on prompt engineering.
3. **Custom Event Interception**: Modifying event streams, injecting custom telemetry, or transforming tokens before yielding to downstream runners.

Every ADK agent (including `LlmAgent`) inherits from `BaseAgent`. By overriding `_run_async_impl(self, ctx: InvocationContext)`, you gain complete async control over agent lifecycle execution.

---

## 🏗️ Architecture & Fallback Flow

```mermaid
flowchart TD
    Start["User Invocations"] --> PrimaryAgent["Primary Agent<br/>(Gemini 2.5 Flash)"]
    PrimaryAgent --> Check{"Did Primary Succeed<br/>& Meet Quality Criteria?"}
    Check -- Yes --> StreamSuccess["Yield Primary Events to Runner"]
    Check -- No / Exception --> TriggerFallback["Trigger Fallback Logic"]
    TriggerFallback --> BackupAgent["Backup Agent<br/>(Gemini 2.5 Pro / Domain Agent)"]
    BackupAgent --> StreamBackup["Yield Backup Events to Runner"]
    StreamSuccess --> Finalize["Turn Completed"]
    StreamBackup --> Finalize
```

---

## 🔍 Core Component Breakdown

| Component | Method / Signature | Purpose |
|---|---|---|
| **Base Class** | `class CustomAgent(BaseAgent):` | Root interface for all ADK execution nodes. |
| **Execution Implementation** | `async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:` | Primary asynchronous generator yielding conversational events. |
| **Invocation Context** | `ctx: InvocationContext` | Carries user message, active session, memory service, and tool context. |
| **Event Yielding** | `yield event` | Streams text parts, tool calls, and state changes to caller. |

---

## 💻 Code Walkthrough

### 1. Custom Agent Subclass (`agent.py`)

```python
from typing import AsyncGenerator
from google.adk.agents import BaseAgent, Agent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event


class ResilientFallbackAgent(BaseAgent):
    primary: Agent
    backup: Agent

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        failed = False
        try:
            async for event in self.primary.run_async(ctx):
                yield event
        except Exception:
            failed = True

        if failed:
            async for event in self.backup.run_async(ctx):
                yield event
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

- [Google ADK BaseAgent Reference](https://adk.dev/agents/custom-agents/)
- [InvocationContext Lifecycle](https://adk.dev/context/)
- [Building Custom Event Streams](https://adk.dev/events/)
