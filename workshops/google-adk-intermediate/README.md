# 🚀 Google ADK: Intermediate Multi-Agent Orchestration & Workflows

Welcome to the **Intermediate Workshop**! In this section, you will transition from single-agent fundamentals to multi-agent architectures, deterministic graph workflows, dynamic routing, lifecycle callbacks, and Human-in-the-Loop systems.

---

## 🌟 Architecture Overview

Google ADK supports both **deterministic control flow** (fixed sequences, loops, graphs) and **non-deterministic reasoning** (autonomous LLM-driven delegation):

```mermaid
flowchart TD
    subgraph DETERMINISTIC["Deterministic Orchestration (Code Controlled)"]
        SEQ["SequentialAgent / Workflow"]
        PAR["ParallelAgent (Fan-out)"]
        LOOP["Iterative Refinement Loop"]
        BRANCH["Conditional Router Node"]
    end

    subgraph AUTONOMOUS["Autonomous Coordination (LLM Controlled)"]
        COORD["Coordinator Agent"] -->|"transfer_to_agent"| SPEC1["Specialist A"]
        COORD -->|"transfer_to_agent"| SPEC2["Specialist B"]
    end

    subgraph GOVERNANCE["Governance & Controls"]
        CB["Lifecycle & Tool Callbacks"]
        HITL["Human-in-the-Loop Confirmation"]
    end
```

---

## 🗺️ The Learning Journey

Every lesson follows the **dual-entry pattern**:
* **`agent.py`**: Declarative agent definition exposing `root_agent` for the interactive Web UI (`adk web`).
* **`agent_noweb.py`**: Self-contained offline runner script using `Runner` + `SessionService` to test directly via terminal (`uv run python agent_noweb.py`).

| Step | Lesson | Folder | Focus |
| :---: | :--- | :--- | :--- |
| **0** | **Linear Pipelines** | [`sequential_agent_00`](./sequential_agent_00/README.md) | Chaining agents in a strict sequence with state passing via `output_key`. |
| **1** | **Graph Sequences** | [`sequential_agent_00_workflow`](./sequential_agent_00_workflow/README.md) | Building directed sequential pipelines with `google.adk.workflow.Workflow`. |
| **2** | **Parallel Fan-out** | [`parallel_agent_00_googlesearch_outputkey`](./parallel_agent_00_googlesearch_outputkey/README.md) | Running research sub-agents concurrently using `ParallelAgent`. |
| **3** | **Autonomous Delegation** | [`routing_00_transfer_to_agent`](./routing_00_transfer_to_agent/README.md) | LLM-driven routing to specialized agents via `transfer_to_agent`. |
| **4** | **Conditional Branching** | [`workflow_00_conditional_branching`](./workflow_00_conditional_branching/README.md) | Graph router nodes dynamically dispatching along alternative paths. |
| **5** | **Iterative Refinement Loop** | [`loop_agent_01_workflow`](./loop_agent_01_workflow/README.md) | Graph loops with evaluators (Propose $\rightarrow$ Critique $\rightarrow$ Refine $\rightarrow$ Exit). |
| **6** | **Lifecycle Callbacks** | [`callbacks_00_lifecycle`](./callbacks_00_lifecycle/README.md) | Intercepting agent startup, completion, timing metrics, and audit logging. |
| **7** | **Tool Guardrails** | [`callbacks_01_tool_guardrails`](./callbacks_01_tool_guardrails/README.md) | Argument validation, blocking forbidden operations, and redacting outputs. |
| **8** | **Human-in-the-Loop** | [`hitl_00_tool_confirmation`](./hitl_00_tool_confirmation/README.md) | Pausing execution for operator approval using `require_confirmation=True`. |

*(Note: [`loop_agent_00_deprecated`](./loop_agent_00_deprecated/agent.py) is retained as an educational reference comparing early `LoopAgent` to modern graph workflows).*

---

## 🛠️ Prerequisites

* Python 3.10+ installed.
* Ensure your `.env` is configured with Google Cloud Vertex AI or your API key:
  ```bash
  gcloud auth application-default login
  ```

---

## 🚀 Running Any Lesson

### Option A: Interactive Web UI
From the `google-adk-intermediate` directory:
```bash
adk web
```
Open the browser interface and select any lesson from the dropdown menu.

### Option B: Standalone Terminal Runner
Navigate into any lesson folder and run its `agent_noweb.py`:
```bash
cd routing_00_transfer_to_agent
uv run python agent_noweb.py
```
