# 🔀 Lesson: LLM-Driven Dynamic Sub-Agent Routing (`transfer_to_agent`)

In deterministic orchestrators like `SequentialAgent` or `ParallelAgent`, the execution flow is fixed in code. 

In this lesson, you will learn how to build an **LLM-driven dynamic router**: the coordinator agent dynamically analyzes user intent and delegates conversations to specialized sub-agents.

---

## 🌟 Key Concept

When you supply `sub_agents=[agent_a, agent_b]` to an `LlmAgent`:
1. ADK automatically injects the built-in **`transfer_to_agent`** tool into the root agent.
2. The root agent reviews each sub-agent's **`name`** and **`description`**.
3. When the user asks a specialized question, the LLM calls `transfer_to_agent(agent_name="...")` to transfer conversation control.

```python
root_agent = LlmAgent(
    name="CustomerSupportCoordinator",
    model="gemini-2.5-flash",
    instruction="Route billing questions to BillingSpecialist and tech questions to TechSupportSpecialist.",
    sub_agents=[billing_agent, tech_agent]
)
```

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `routing_00_transfer_to_agent`. Watch the UI switch between agents as you ask different questions.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the offline runner script:
```bash
uv run python agent_noweb.py
```
