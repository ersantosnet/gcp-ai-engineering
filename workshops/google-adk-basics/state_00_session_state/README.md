# 💾 Lesson: Session State & Dynamic Prompt Templating

In this lesson, you will learn how **session state** enables conversational personalization and data continuity in ADK.

---

## 🌟 Key Concepts

### 1. Dynamic Prompt Templating (`{key}`)
You can reference any variable stored in `session.state` directly within the agent's `instruction` using curly braces `{variable_name}`:

```python
root_agent = LlmAgent(
    name="personalized_agent",
    model="gemini-2.5-flash",
    instruction="You are assisting {user_name}. Preferred language: {preferred_language}."
)
```
Whenever the runner executes a turn, ADK dynamically resolves `{user_name}` and `{preferred_language}` from `session.state` into the prompt.

### 2. Modifying State via Tools (`ToolContext`)
Tools can access and modify `session.state` atomically by receiving a `tool_context: ToolContext` argument:

```python
def update_language_preference(language: str, tool_context: ToolContext) -> dict:
    tool_context.state["preferred_language"] = language
    return {"status": "success", "new_language": language}
```

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `state_00_session_state`. In the web UI, you can inspect real-time state values in the **State** tab.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner to observe initial state interpolation and tool-driven state changes:
```bash
uv run python agent_noweb.py
```
