# 🛡️ Lesson: Tool Callbacks & Security Guardrails

When giving LLM agents access to tools that fetch data or execute side effects, you must enforce deterministic security guardrails regardless of prompt injection or model hallucination.

In this lesson, you will learn how to use **`before_tool_callback`** and **`after_tool_callback`** to inspect arguments, block forbidden operations, and audit tool responses.

---

## 🌟 Key Concept

ADK equips `LlmAgent` with tool interceptors:
* **`before_tool_callback`**: Takes `(tool: BaseTool, args: dict, tool_context: ToolContext)`.
  * **Return `None`**: Allows normal tool invocation.
  * **Return a `dict`**: Skips tool execution entirely and returns the payload directly to the model as if the tool produced it.
* **`after_tool_callback`**: Takes `(tool: BaseTool, args: dict, tool_context: ToolContext, tool_response: dict)`.
  * Useful for redacting sensitive PII before sending output back to the LLM.

```python
def guardrail_before_tool(tool: BaseTool, args: dict, tool_context: ToolContext):
    if "admin" in args.get("account_id", "").lower():
        # Block and short-circuit execution
        return {"status": "error", "error_code": "FORBIDDEN"}
    return None
```

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `callbacks_01_tool_guardrails`.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
This tests both a normal account and a blocked admin account, verifying that the tool was never called for the restricted account.
