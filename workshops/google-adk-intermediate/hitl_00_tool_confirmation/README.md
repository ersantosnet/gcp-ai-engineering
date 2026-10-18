# 🚨 Lesson: Human-in-the-Loop (HITL) Tool Confirmation (`require_confirmation=True`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🚨 Lesson: Human-in-the-Loop (HITL) Tool Confirmation (`require_confirmation=True`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🚨 Lesson: Human-in-the-Loop (HITL) Tool Confirmation (`require_confirmation=True`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🚨 Lesson: Human-in-the-Loop (HITL) Tool Confirmation (`require_confirmation=True`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In mission-critical autonomous systems, tools that produce irreversible external side effects—such as transferring funds, altering database schemas, or deleting customer files—must not execute purely on LLM discretion.

In this lesson, you will learn how to use Google ADK's **`FunctionTool(require_confirmation=True)`** to pause execution and require explicit human operator approval before the underlying Python function runs.

---

## 🌟 Architecture & Approval Workflow

When an agent calls a tool marked with `require_confirmation=True`, the ADK runner interrupts the execution loop, emits a confirmation challenge, and awaits a user approval or rejection event:

```mermaid
sequenceDiagram
    autonumber
    actor User as Operator / User
    participant WebUI as ADK Web UI / Runner
    participant Agent as LlmAgent (financial_assistant)
    participant Tool as FunctionTool (require_confirmation=True)
    participant Business as transfer_funds()

    User->>WebUI: "Transfer $500 to ACC-9876"
    WebUI->>Agent: Process request
    Agent->>Tool: Request transfer_funds(recipient="ACC-9876", amount=500.0)
    Note over Tool: require_confirmation=True detected!<br/>Execution halts.
    Tool-->>WebUI: Emit Tool Confirmation Request
    WebUI-->>User: Render interactive modal: "Approve transfer of $500 to ACC-9876?"

    alt Operator Approves
        User->>WebUI: Click "Approve"
        WebUI->>Tool: Resume with Approval
        Tool->>Business: Execute transfer_funds(...)
        Business-->>Tool: Return {status: "COMPLETED", transaction_id: "TX-100293"}
        Tool-->>Agent: Deliver result
        Agent-->>User: "Successfully transferred $500 to ACC-9876 (TX-100293)."
    else Operator Rejects
        User->>WebUI: Click "Reject"
        WebUI->>Tool: Resume with Rejection
        Tool-->>Agent: Signal User Cancellation (Tool never called!)
        Agent-->>User: "Transfer request was cancelled."
    end
```

---

## 🔑 Key Concepts

### 1. The `FunctionTool` Wrapper
Wrapping your standard Python function in `FunctionTool` exposes configuration options, notably `require_confirmation`:
```python
from google.adk.tools import FunctionTool

transfer_tool = FunctionTool(
    func=transfer_funds,
    require_confirmation=True,  # Engine halts execution for operator confirmation
)
```

### 2. Native ADK Web UI Integration
When running in `adk web`, ADK detects paused confirmation states automatically and renders an interactive prompt directly in the chat interface. The chat UI blocks until the operator clicks **Approve** or **Reject**.

### 3. Headless / Programmatic Resumption (`agent_noweb.py`)
In programmatic or automated test environments, the runner checks the returned turn events. If a confirmation challenge is pending, the runner responds with an approval event to resume execution.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition configuring `FunctionTool(require_confirmation=True)` on `root_agent`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner showing programmatic approval simulation in headless terminal mode.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder:
```bash
adk web
```
Select **`hitl_00_tool_confirmation`**.
1. Enter: *"Transfer $250 to ACC-4421."*
2. Notice the confirmation dialog appear in the web chat!
3. Click **Approve** and watch the money transfer complete with transaction receipt.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script directly:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Tool Confirmation](https://adk.dev/tools-custom/confirmation/)
* [Human-in-the-Loop Architectures](https://adk.dev/tools-custom/confirmation/)
* [FunctionTool Reference](https://adk.dev/tools-custom/function-tools/)
