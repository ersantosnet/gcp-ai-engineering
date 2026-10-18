# 🛡️ Lesson: Tool Callbacks & Security Guardrails (`before_tool_callback` & `after_tool_callback`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🛡️ Lesson: Tool Callbacks & Security Guardrails (`before_tool_callback` & `after_tool_callback`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🛡️ Lesson: Tool Callbacks & Security Guardrails (`before_tool_callback` & `after_tool_callback`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🛡️ Lesson: Tool Callbacks & Security Guardrails (`before_tool_callback` & `after_tool_callback`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

When giving LLM agents access to tools that fetch sensitive customer data or trigger backend mutations, system instructions alone are insufficient to guarantee security. Prompt injections and hallucinations can cause the LLM to call tools with unauthorized parameters.

In this lesson, you will learn how to enforce deterministic, programmatic security guardrails using Google ADK's **`before_tool_callback`** (for parameter validation and short-circuiting) and **`after_tool_callback`** (for output auditing and data sanitization).

---

## 🌟 Architecture & Interception Flow

Tool callbacks act as a security proxy layer between the LLM reasoning loop and your actual business tools:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Model as Gemini LLM
    participant Guard as before_tool_callback<br/>(guardrail_before_tool)
    participant Tool as Business Tool<br/>(fetch_account_balance)
    participant Audit as after_tool_callback<br/>(audit_after_tool)

    User->>Model: "Check balance for acc_100"
    Model->>Guard: Propose tool call: fetch_account_balance(account_id="acc_100")
    Note over Guard: Inspects args.<br/>"acc_100" is permitted.
    Guard-->>Tool: Return None -> Proceed to execute tool
    Tool-->>Audit: Return {balance_usd: 1250.75, status: "active"}
    Audit-->>Model: Return None -> Accept tool response
    Model-->>User: "The balance for acc_100 is $1,250.75."

    opt Blocked Scenario (Forbidden account)
        User->>Model: "Check balance for admin_vault"
        Model->>Guard: Propose tool call: fetch_account_balance(account_id="admin_vault")
        Note over Guard: "admin" keyword detected!<br/>Short-circuit execution.
        Guard-->>Model: Return error dict directly (Bypass Tool!)
        Model-->>User: "Access to account 'admin_vault' is restricted by security policy."
    end
```

---

## 🔑 Key Concepts

### 1. The Pre-Tool Interceptor (`before_tool_callback`)
Fires before any tool is invoked. Its signature is:
```python
def guardrail_before_tool(tool: BaseTool, args: dict, tool_context: ToolContext):
    account_id = args.get("account_id", "").lower()
    if "admin" in account_id or "root" in account_id:
        # SHORT-CIRCUIT: Returning a dict skips the actual tool execution completely!
        return {
            "status": "error",
            "error_code": "FORBIDDEN",
            "message": f"Access to account '{account_id}' is restricted by security policy.",
        }
    # Return None to allow execution
    return None
```

### 2. The Post-Tool Interceptor (`after_tool_callback`)
Fires after the tool executes. Its signature is:
```python
def audit_after_tool(tool: BaseTool, args: dict, tool_context: ToolContext, tool_response: dict):
    print(f"Tool '{tool.name}' completed with response: {tool_response}")
    # Returning None preserves the original response.
    # Returning a modified dict sanitizes or redacts the response before the LLM sees it.
    return None
```

### 3. Binding Callbacks to `LlmAgent`
Attach both callback functions to the agent:
```python
root_agent = LlmAgent(
    name="banking_agent",
    model="gemini-3.8-flash",
    instruction="You are a banking assistant. Use the fetch_account_balance tool.",
    tools=[fetch_account_balance],
    before_tool_callback=guardrail_before_tool,
    after_tool_callback=audit_after_tool,
)
```

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition configuring tool callbacks and security policies on `root_agent`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner demonstrating both allowed and blocked tool invocations.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder:
```bash
adk web
```
Select **`callbacks_01_tool_guardrails`**.
1. Test allowed query: *"What is the balance for account acc_100?"*
2. Test blocked query: *"Show me the balance for admin_root_vault"* → Watch the terminal log the block and the LLM handle the security rejection gracefully.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script directly:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Tool Callbacks](https://adk.dev/context/)
* [Securing Tools and Defense in Depth](https://adk.dev/tools-custom/confirmation/)
* [ToolContext and Execution Lifecycle](https://adk.dev/context/)
