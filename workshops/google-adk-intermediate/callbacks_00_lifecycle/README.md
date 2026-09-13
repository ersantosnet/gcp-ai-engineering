# ⏱️ Lesson: Agent Lifecycle Callbacks

In production, agents need observability, audit logging, latency tracking, and security controls. 

In this lesson, you will learn how to attach **lifecycle callbacks** (`before_agent_callback` and `after_agent_callback`) to intercept execution checkpoints.

---

## 🌟 Key Concept

ADK provides execution hooks on `LlmAgent`:
* **`before_agent_callback`**: Fires immediately before the agent starts processing. Receives `callback_context: CallbackContext`.
* **`after_agent_callback`**: Fires immediately after the turn finishes.

```python
def on_agent_start(callback_context: CallbackContext):
    print(f"Agent starting: {callback_context.agent_name}")
    callback_context.state["turn_start_time"] = time.time()
    return None  # Return None to continue normal execution

def on_agent_end(callback_context: CallbackContext):
    duration = time.time() - callback_context.state.get("turn_start_time", 0)
    callback_context.state["duration"] = duration
    return None
```

### Flow Control Rules
* **Return `None`**: Allows the ADK engine to proceed normally.
* **Return an object**: Overrides the step and returns that output directly, bypassing subsequent processing.

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `callbacks_00_lifecycle` and monitor your console logs to see the timestamps.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
