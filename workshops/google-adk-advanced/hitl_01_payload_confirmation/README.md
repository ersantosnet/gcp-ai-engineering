# Advanced Human-in-the-Loop with Payload Confirmation


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **Advanced Human-in-the-Loop with Payload Confirmation** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **Advanced Human-in-the-Loop with Payload Confirmation**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **Advanced Human-in-the-Loop with Payload Confirmation**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

> **ADK Architecture Pillar:** **Govern** — Moving beyond simple Yes/No confirmations by enforcing structured, two-stage data-payload handshakes (`ToolContext.request_confirmation`) for high-consequence enterprise actions.

---

## 🎯 Architectural Purpose

In enterprise environments, executing sensitive mutations (e.g. financial wire transfers, deleting database tables, granting administrative IAM roles) requires more than a boolean approval:
1. **Interactive Data Capture**: Requesting user-supplied data at pause time (e.g. One-Time Password/PIN, spending justification code, multi-factor tokens).
2. **Schema-Constrained Payloads**: Specifying exact dictionary keys expected from the user before the tool can resume execution.
3. **Audit Trail**: Storing the approval metadata and entered payload alongside the tool execution event in durable session storage.

Google ADK provides `ToolContext.request_confirmation(hint=..., payload=...)` to create a structured two-stage handshake.

---

## 🏗️ Architecture & Handshake Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Human as Human Operator
    participant Runner as ADK Runner
    participant Agent as Financial Operations Agent
    participant Tool as execute_wire_transfer Tool

    Human->>Runner: "Transfer $10,000 to Account-9912"
    Runner->>Agent: Prompt Agent
    Agent->>Tool: execute_wire_transfer(amount=10000, recipient="Account-9912")
    
    Note over Tool: Stage 1: Inspect confirmation context
    Tool->>Runner: request_confirmation(hint="Enter 4-digit authorization PIN", payload={"pin": ""})
    Runner-->>Human: Suspends turn and renders input form for payload fields
    
    Human->>Runner: Submits payload: {"pin": "4921"}
    Runner->>Tool: Re-invokes tool with tool_confirmation.payload
    
    Note over Tool: Stage 2: Validate PIN and complete transfer
    Tool-->>Runner: {"status": "SUCCESS", "transfer_id": "tx_991238"}
    Runner-->>Human: "Wire transfer of $10,000 completed successfully!"
```

---

## 🔍 Core Component Breakdown

| Component | Class / Property | Purpose |
|---|---|---|
| **Confirmation Request** | `tool_context.request_confirmation(...)` | Signals ADK to suspend tool execution and solicit data from the human operator. |
| **Payload Schema** | `payload={"pin": "", "justification": ""}` | Template defining data fields requested from the human. |
| **Inspection Property** | `tool_context.tool_confirmation` | Context object containing user response, approved flag, and submitted payload values. |
| **UI Rendering** | `adk web` Form Generator | Automatically renders form inputs matching the keys in `payload`. |

---

## 💻 Code Walkthrough

### 1. Tool Implementation with Payload Handshake (`agent.py`)

```python
from google.adk.tools import ToolContext
from google.adk.agents import Agent


def execute_wire_transfer(
    amount: float, recipient: str, tool_context: ToolContext
) -> dict:
    confirmation = tool_context.tool_confirmation

    # Stage 1: Initial invocation - Request human payload
    if not confirmation:
        tool_context.request_confirmation(
            hint=f"Please enter your 4-digit authorization PIN to transfer ${amount} to {recipient}.",
            payload={"pin": "", "spending_code": ""},
        )
        return {"status": "PENDING_CONFIRMATION"}

    # Stage 2: Resumed invocation - Validate submitted payload
    pin = confirmation.payload.get("pin")
    if pin == "4921":
        return {
            "status": "SUCCESS",
            "transfer_id": "tx-88192",
            "amount": amount,
            "recipient": recipient,
        }
    return {"status": "REJECTED_INVALID_PIN"}
```

---

## 🚀 How to Run

### Dual-Entry Standard Execution:

```bash
# Option A: Standalone testable offline runner (Two-stage programmatic simulation)
uv run python agent_noweb.py

# Option B: Run in ADK Web UI (Interactive form rendering)
adk web
```

---

## 🔗 Official Documentation Links

- [Google ADK Tool Confirmation Guide](https://adk.dev/tools-custom/confirmation/)
- [Human-in-the-Loop Governance Patterns](https://adk.dev/tools-custom/confirmation/)
- [ToolContext API Reference](https://adk.dev/context/)
