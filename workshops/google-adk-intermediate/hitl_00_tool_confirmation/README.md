# 🚨 Lesson: Human-in-the-Loop (HITL) Tool Confirmation

Autonomous tools that execute real-world side effects (such as issuing payments, deleting records, or sending external emails) should often require explicit human confirmation before firing.

In this lesson, you will learn how to use **`FunctionTool(require_confirmation=True)`** to enforce Human-in-the-Loop approval.

---

## 🌟 Key Concept

When you wrap a Python function with `FunctionTool` and set `require_confirmation=True`:

```python
transfer_tool = FunctionTool(
    func=transfer_funds,
    require_confirmation=True
)
```

1. The LLM agent formulates the tool call with arguments as normal.
2. The ADK execution engine **halts execution** and signals a confirmation request before running the Python function.
3. In `adk web`, an interactive confirmation dialog is rendered in the UI with **Approve** and **Reject** buttons.
4. The tool is only executed if the user confirms.

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `hitl_00_tool_confirmation`. Ask the agent to transfer money, and observe the approval prompt in the web chat window!

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
