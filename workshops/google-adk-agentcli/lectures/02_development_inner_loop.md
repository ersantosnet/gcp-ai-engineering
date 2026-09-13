# Lecture 02: The Development Inner Loop & Local Validation

In Lecture 02, we focus on **Phase 2 (Build)**: authoring type-safe tools, configuring the ADK agent, and leveraging local feedback loops to validate agent behavior before moving to evaluations.

---

## 1. Writing Enterprise-Grade Tools in `app/agent.py`

In Google ADK, tools are plain Python functions decorated by their type annotations and docstrings. ADK automatically parses these at runtime into OpenAPI-compliant JSON Schemas passed to Gemini function calling.

### Best Practices for Tool Authoring:
1. **Type Annotations**: Always annotate every parameter and return value with Python primitive or Pydantic types.
2. **Google-Style Docstrings**: Clearly articulate what the tool does, every parameter's meaning, and what the return dictionary represents. The LLM reads this docstring to decide *when* and *how* to call the tool.
3. **Session Context Injection**: If a tool needs access to the active user ID, session state, or authentication credentials, add `tool_context: ToolContext` to the function signature. ADK injects this context automatically at runtime without exposing it to the LLM.

```python
from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext

def audit_invoice(invoice_id: str, tool_context: ToolContext) -> dict:
    """Audits a vendor invoice against the database.

    Args:
        invoice_id: The unique identifier of the invoice (e.g. 'INV-1092').
        tool_context: Runtime context injected by ADK.

    Returns:
        dict: Audit verification status and calculated discrepancy.
    """
    user = tool_context.user_id
    # Access session state
    account_tier = tool_context.state.get("account_tier", "standard")
    
    return {
        "invoice_id": invoice_id,
        "audited_by": user,
        "status": "APPROVED",
        "discrepancy_usd": 0.00
    }
```

---

## 2. Interactive Testing with `agents-cli playground`

The fastest way to test your agent interactively is the local web playground:
```bash
agents-cli playground
```
* **Hot Reloading**: The playground automatically watches `app/agent.py`. Edits to tool docstrings or instructions take effect immediately without restarting the server.
* **Trace Inspection**: The browser interface (`http://localhost:8080`) provides a visual split-pane showing conversational messages alongside step-by-step model reasoning, raw tool inputs/outputs, and latency watermarks.

---

## 3. Fast Terminal Smoke Testing with `agents-cli run`

When you want to test a quick turn or automate scripted smoke tests from bash:
```bash
# Basic single-turn query
agents-cli run "Audit invoice INV-1092"

# Verbose mode: prints streaming JSON events
agents-cli run -v "Audit invoice INV-1092"
```

In verbose mode (`-v`), `agents-cli run` outputs the raw event stream:
- `FunctionCall` events containing parsed arguments.
- `FunctionResponse` events containing return dictionaries.
- `Content` chunks showing partial token generation.

---

## 4. Code Quality Gates with `agents-cli lint`

Before running evals or committing code, run the built-in linting suite:
```bash
agents-cli lint
```
This single command runs:
* **Ruff**: High-speed Python linter and code formatter.
* **Ty Check**: Static type checker verifying parameter matches.
* **Codespell**: Spell-checker catching typos in docstrings that might mislead LLM function calling.

To automatically fix formatting and lint errors:
```bash
agents-cli lint --fix
```
