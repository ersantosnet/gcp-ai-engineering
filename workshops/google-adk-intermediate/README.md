# 🚀 Google ADK: Intermediate Multi-Agent Orchestration & Workflows


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🚀 Google ADK: Intermediate Multi-Agent Orchestration & Workflows** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🚀 Google ADK: Intermediate Multi-Agent Orchestration & Workflows**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🚀 Google ADK: Intermediate Multi-Agent Orchestration & Workflows**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Welcome to the **Intermediate Workshop**! In this module, you will transition from single-agent fundamentals to multi-agent architectures, deterministic graph workflows, dynamic routing, lifecycle and model callbacks, runtime event actions, asynchronous long-running tools, parallel tool execution, and Human-in-the-Loop governance.

---

## 🌟 Architectural Blueprint

Google ADK provides a unified foundation for both **deterministic control flow** (code-controlled sequences, branches, and loops) and **autonomous reasoning** (LLM-directed delegation and tool synthesis):

```mermaid
flowchart TD
    subgraph DETERMINISTIC["Deterministic Orchestration (Code Controlled)"]
        SEQ["SequentialAgent<br/>Linear Pipeline"]
        DAG["Workflow DAG<br/>Directed Graph"]
        PAR["ParallelAgent<br/>Concurrent Fan-Out"]
        BRANCH["Workflow Router<br/>Conditional Branching"]
        LOOP["Cyclic Workflow<br/>Iterative Refinement"]
    end

    subgraph AUTONOMOUS["Autonomous Coordination (LLM Controlled)"]
        COORD["Coordinator Agent"] -->|"transfer_to_agent"| SPEC1["Billing Specialist"]
        COORD -->|"transfer_to_agent"| SPEC2["Tech Support Specialist"]
    end

    subgraph INTERCEPTORS["Callbacks & Guardrails"]
        LIFECYCLE["Lifecycle Callbacks<br/>before/after agent"]
        TOOLCB["Tool Guardrails<br/>before/after tool"]
        MODELCB["Model Guardrails & Cache<br/>before/after model"]
    end

    subgraph RUNTIME_TOOLS["Runtime Control & Advanced Tools"]
        ACTIONS["EventActions<br/>skip_summarization / escalate"]
        HITL["Human-in-the-Loop<br/>require_confirmation=True"]
        ASYNC["LongRunningFunctionTool<br/>Async background jobs"]
        PARTOOL["Parallel Tool Calling<br/>Concurrent multi-tool turn"]
    end
```

---

## 🗺️ Complete 15-Lesson Curriculum

Every lesson follows the **dual-entry pattern**:
* **`agent.py`**: Declarative agent definition exposing `root_agent` for the interactive Web UI (`adk web`).
* **`agent_noweb.py`**: Self-contained offline runner script using `Runner` + `SessionService` to run and test directly in the terminal (`uv run python agent_noweb.py`).

| # | Lesson | Directory | Primary Pattern / Key Classes |
| :---: | :--- | :--- | :--- |
| **00** | **Linear Pipelines (Legacy `@deprecated`)** | [`sequential_agent_00`](./sequential_agent_00/README.md) | `SequentialAgent`, `output_key`, prompt interpolation `{key}` |
| **01** | **Graph Sequences** | [`sequential_agent_00_workflow`](./sequential_agent_00_workflow/README.md) | `google.adk.workflow.Workflow`, directed DAG edge tuples |
| **02** | **Parallel Fan-out & Merge (Legacy `@deprecated`)** | [`parallel_agent_00_googlesearch_outputkey`](./parallel_agent_00_googlesearch_outputkey/README.md) | `ParallelAgent`, `google_search` grounding, map-reduce synthesis |
| **02b** | **Graph Parallel Fan-out & `JoinNode` (ADK 2.0)** | [`parallel_agent_01_workflow`](./parallel_agent_01_workflow/README.md) | `Workflow` fan-out `("START", [a,b,c])`, `JoinNode` barrier synchronization |
| **03** | **Autonomous Routing** | [`routing_00_transfer_to_agent`](./routing_00_transfer_to_agent/README.md) | `transfer_to_agent`, `sub_agents`, description-guided LLM handoff |
| **04** | **Conditional Branching** | [`workflow_00_conditional_branching`](./workflow_00_conditional_branching/README.md) | `Workflow` router node, dictionary edge routing `{"urgent": A, "standard": B}` |
| **05** | **Iterative Refinement Loop** | [`loop_agent_01_workflow`](./loop_agent_01_workflow/README.md) | Cyclic `Workflow` graph, evaluator router node, state iteration counter |
| **06** | **Agent Lifecycle Callbacks** | [`callbacks_00_lifecycle`](./callbacks_00_lifecycle/README.md) | `before_agent_callback`, `after_agent_callback`, `CallbackContext` |
| **07** | **Tool Guardrails** | [`callbacks_01_tool_guardrails`](./callbacks_01_tool_guardrails/README.md) | `before_tool_callback` (short-circuiting), `after_tool_callback` (auditing) |
| **08** | **Model Guardrails & Cache** | [`callbacks_02_model_guardrails_cache`](./callbacks_02_model_guardrails_cache/README.md) | `before_model_callback` (cache hit bypass), `after_model_callback` (telemetry) |
| **09** | **Event Actions Control** | [`actions_00_event_actions`](./actions_00_event_actions/README.md) | `tool_context.actions`, `skip_summarization=True`, `escalate=True` |
| **10** | **Human-in-the-Loop Approval** | [`hitl_00_tool_confirmation`](./hitl_00_tool_confirmation/README.md) | `FunctionTool(require_confirmation=True)`, operator approval pauses |
| **11** | **Async Long-Running Tools** | [`tools_04_long_running_async`](./tools_04_long_running_async/README.md) | `LongRunningFunctionTool`, `long_running_tool_ids`, poll & resume |
| **12** | **Parallel Tool Calling** | [`tools_05_parallel_tool_calling`](./tools_05_parallel_tool_calling/README.md) | Multi-tool invocation in a single turn for latency reduction |
| **13** | **Iterative Loop (Deprecated)** | [`loop_agent_00_deprecated`](./loop_agent_00_deprecated/README.md) | `LoopAgent` [Deprecated] educational reference vs modern `Workflow` |

---

## 🛠️ Prerequisites & Setup

Ensure dependencies are installed and Google Cloud authentication is configured:

```bash
# In the root repository or intermediate directory
gcloud auth application-default login
```

Verify your environment contains your project ID or Gemini API key in `.env`:
```bash
GOOGLE_GENAI_USE_VERTEXAI=true
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=us-central1
```

---

## 🚀 Running Any Lesson

### Option A: Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder, launch the web server:
```bash
adk web
```
Navigate to the local browser URL (usually `http://127.0.0.1:8000`) and select any lesson from the agent dropdown.

### Option B: Headless Terminal Runner (`agent_noweb.py`)
Each lesson includes an independent offline test script. Navigate to any lesson folder and run:
```bash
cd callbacks_02_model_guardrails_cache
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & Resources

* [Google ADK Documentation Home](https://adk.dev/)
* [Multi-Agent Orchestration](https://adk.dev/workflows/)
* [Workflows & Directed Graphs](https://adk.dev/workflows/)
* [Agent & Tool Callbacks](https://adk.dev/context/)
* [Human-in-the-Loop Confirmation](https://adk.dev/tools-custom/confirmation/)
* [Custom Tools & Async Tools](https://adk.dev/tools-custom/)
* [Events and State Management](https://adk.dev/events/)

---

## Verify This Workshop

Run the unified verification suite for `google-adk-intermediate` from the repository root:

```bash
uv run --project tools verify-workshop google-adk-intermediate
```
