# 👑 Google ADK: Advanced Agent Engineering & Protocols

Welcome to the **Advanced Workshop**! In this tier, you will explore production-grade architectures: type-safe Task Mode delegation contracts, custom orchestrators extending `BaseAgent`, advanced payload-driven Human-in-the-Loop approval, and distributed multi-agent systems powered by the **Agent2Agent (A2A) Protocol**.

---

## 🌟 Advanced Architecture Overview

```mermaid
flowchart TD
    subgraph CONTRACTS["Type-Safe Contracts"]
        TASK["Task Mode (request_task / finish_task)"]
    end

    subgraph ORCHESTRATION["Custom Orchestration"]
        BASE["BaseAgent Subclass (_run_async_impl)"]
    end

    subgraph PROTOCOLS["Distributed Protocols"]
        A2A_S["A2A Server (to_a2a)"] <-->|"agent-card.json"| A2A_C["RemoteA2aAgent Client"]
    end

    subgraph GOVERNANCE["Advanced Governance"]
        HITL["Payload Confirmation (tool_context.request_confirmation)"]
    end
```

---

## 🗺️ The Learning Journey

Every lesson follows the **dual-entry pattern**:
* **`agent.py`**: Declarative definition exposing `root_agent` for the interactive Web UI (`adk web`).
* **`agent_noweb.py`**: Self-contained offline runner script using `Runner` + `SessionService` to test directly via terminal (`uv run python agent_noweb.py`).

| Step | Lesson | Folder | Focus |
| :---: | :--- | :--- | :--- |
| **0** | **Task Mode Contracts** | [`task_mode_00_delegation`](./task_mode_00_delegation/README.md) | Enforcing strict Pydantic schemas via auto-generated `request_task` and `finish_task`. |
| **1** | **Custom BaseAgent** | [`custom_agent_00_base_agent`](./custom_agent_00_base_agent/README.md) | Subclassing `BaseAgent` and implementing `_run_async_impl` for bespoke control flow. |
| **2** | **Payload Confirmation** | [`hitl_01_payload_confirmation`](./hitl_01_payload_confirmation/README.md) | Structured two-stage HITL requesting specific user inputs (PINs, codes) before execution. |
| **3** | **A2A Server Microservice** | [`a2a_00_server`](./a2a_00_server/README.md) | Converting an agent into an A2A service via `to_a2a()` with `agent-card.json`. |
| **4** | **A2A Distributed Client** | [`a2a_01_client`](./a2a_01_client/README.md) | Consuming remote A2A microservices via `RemoteA2aAgent` within a coordinator. |

---

## 🛠️ Prerequisites

* Python 3.12+ (managed via `uv`).
* Install workspace dependencies:
  ```bash
  uv sync
  ```
* Ensure your Google Cloud authentication is active:
  ```bash
  gcloud auth application-default login
  ```

---

## 🚀 Running Any Lesson

### Option A: Interactive Web UI
From the `google-adk-advanced` directory:
```bash
adk web
```
Select any lesson from the web dashboard.

### Option B: Standalone Terminal Runner
Navigate into any lesson folder and run its `agent_noweb.py`:
```bash
cd task_mode_00_delegation
uv run python agent_noweb.py
```
