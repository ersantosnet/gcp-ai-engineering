# 🔐 Lesson: Advanced Human-in-the-Loop with Payload Confirmation

In the intermediate workshop, you learned simple boolean confirmation (`require_confirmation=True`). However, many enterprise workflows need **data input** from the user before taking action (e.g. entering a one-time password, providing a spending code, or writing a justification).

In this lesson, you will learn how to use **`tool_context.request_confirmation(hint=..., payload=...)`**.

---

## 🌟 Key Concept

`ToolContext.request_confirmation` creates a structured two-stage handshake inside a tool:

```python
def execute_wire_transfer(amount: float, recipient: str, tool_context: ToolContext) -> dict:
    confirmation = tool_context.tool_confirmation
    
    # 1. First invocation: halt and specify what user data is needed
    if not confirmation:
        tool_context.request_confirmation(
            hint=f"Please enter your 4-digit PIN to authorize ${amount} transfer.",
            payload={"pin": ""}  # Expecting 'pin' field from human
        )
        return {"status": "PENDING_CONFIRMATION"}

    # 2. Resumed invocation: read user-submitted payload
    pin = confirmation.payload.get("pin")
    if pin == "1234":
        return {"status": "SUCCESS"}
    return {"status": "REJECTED"}
```

In `adk web`, this automatically renders form input fields corresponding to the keys in `payload`.

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `hitl_01_payload_confirmation`. When prompted, fill in the PIN in the web UI.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
