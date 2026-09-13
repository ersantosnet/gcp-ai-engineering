# 🤝 Lesson: Agent2Agent (A2A) Protocol - Client

In lesson `a2a_00_server`, you learned how to expose an agent as an A2A service. In this lesson, you will learn how to consume that remote service from a local coordinator agent using **`RemoteA2aAgent`**.

---

## 🌟 Key Concept

The **`RemoteA2aAgent`** acts as a client-side proxy. When you initialize it with an `agent_card` URL:
1. It fetches the remote `agent-card.json`.
2. It adopts the advertised capabilities, name, and description.
3. When added to a local coordinator's `sub_agents`, the coordinator can seamlessly transfer tasks to it over the network.

```python
from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent

# Connect to the remote A2A microservice
remote_agent = RemoteA2aAgent(
    name="RemoteCurrencyAgent",
    agent_card="http://localhost:8001/.well-known/agent-card.json",
    description="Remote currency conversion microservice"
)

# Attach to local coordinator
root_agent = LlmAgent(
    name="TravelCoordinator",
    model="gemini-2.5-flash",
    instruction="Delegate currency questions to RemoteCurrencyAgent.",
    sub_agents=[remote_agent]
)
```

---

## 🚀 How to Run

### Step 1: Start the Remote A2A Server
In one terminal window, run the server from `a2a_00_server`:
```bash
cd ../a2a_00_server
uv run python -m uvicorn agent:a2a_app --port 8001
```

### Step 2: Run the Client Agent
In a second terminal window, run the client:
```bash
# Via Web UI:
adk web

# Or via CLI runner:
uv run python agent_noweb.py
```
