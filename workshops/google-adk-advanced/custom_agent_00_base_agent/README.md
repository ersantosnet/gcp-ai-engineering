# 🛠️ Lesson: Custom Agents via `BaseAgent` Subclassing

While ADK provides built-in orchestrators (`SequentialAgent`, `ParallelAgent`, `Workflow`), enterprise production systems often demand custom state-machine transitions, model fallback pyramids, or bespoke retry logic.

In this lesson, you will learn how to build a **Custom Agent** by inheriting directly from `google.adk.agents.BaseAgent` and implementing `_run_async_impl`.

---

## 🌟 Key Concept

Every ADK agent (including `LlmAgent` itself) inherits from `BaseAgent`. By overriding `_run_async_impl(self, ctx: InvocationContext)`:
1. You gain complete async control over how sub-agents are called.
2. You can inspect events yielded by one sub-agent and decide programmatically whether to invoke another.
3. You can implement custom state management, telemetry, or algorithmic decision trees.

```python
class CustomFallbackAgent(BaseAgent):
    primary: LlmAgent
    backup: LlmAgent

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        async for event in self.primary.run_async(ctx):
            yield event
        
        # Check condition to trigger backup
        if should_fallback:
            async for event in self.backup.run_async(ctx):
                yield event
```

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `custom_agent_00_base_agent`.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
