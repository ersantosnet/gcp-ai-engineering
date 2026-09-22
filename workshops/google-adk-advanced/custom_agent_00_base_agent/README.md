# Bespoke Orchestration via `BaseAgent` Subclassing


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Bespoke Orchestration via `BaseAgent` Subclassing** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Bespoke Orchestration via `BaseAgent` Subclassing**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Bespoke Orchestration via `BaseAgent` Subclassing**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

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
