# 🔀 Lesson: LLM-Driven Dynamic Sub-Agent Routing (`transfer_to_agent`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🔀 Lesson: LLM-Driven Dynamic Sub-Agent Routing (`transfer_to_agent`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🔀 Lesson: LLM-Driven Dynamic Sub-Agent Routing (`transfer_to_agent`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🔀 Lesson: LLM-Driven Dynamic Sub-Agent Routing (`transfer_to_agent`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In deterministic graph orchestrators like `Workflow` (or legacy `@deprecated` `SequentialAgent` / `ParallelAgent`), the execution sequence is hardcoded. However, in modern customer-facing systems, you need **autonomous intent-based routing**: a coordinator agent evaluates user queries in natural language and dynamically hands off control to specialized domain agents.

In this lesson, you will learn how Google ADK equips an `LlmAgent` with automatic delegation capabilities via **`sub_agents`** and the built-in **`transfer_to_agent`** mechanism.

---

## 🌟 Architecture & Routing Flow

When an `LlmAgent` is configured with `sub_agents`, ADK automatically injects the built-in `transfer_to_agent` tool into the coordinator. The coordinator examines each sub-agent's `name` and `description` to decide whether to answer directly or delegate.

```mermaid
flowchart TD
    User([User Inbound Message]) --> Coord["CustomerSupportCoordinator<br/><i>(Triage Desk LLM Agent)</i>"]
    
    Coord -- "Evaluates description:<br/>'payments, invoices, refunds'" --> Transfer1["transfer_to_agent<br/>(BillingSpecialist)"]
    Coord -- "Evaluates description:<br/>'technical software issues, bugs'" --> Transfer2["transfer_to_agent<br/>(TechSupportSpecialist)"]
    
    Transfer1 --> Billing["BillingSpecialist<br/><i>(Handles invoice/refund queries)</i>"]
    Transfer2 --> Tech["TechSupportSpecialist<br/><i>(Handles debugging/API errors)</i>"]
    
    Billing --> Response([Response to User])
    Tech --> Response

    style Coord fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
    style Transfer1 fill:#fff3e0,stroke:#e65100,stroke-dasharray: 5 5
    style Transfer2 fill:#fff3e0,stroke:#e65100,stroke-dasharray: 5 5
    style Billing fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style Tech fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Runner as ADK Runner / Web UI
    participant Coord as CustomerSupportCoordinator
    participant Tool as transfer_to_agent
    participant Billing as BillingSpecialist

    User->>Runner: "I was charged twice for invoice #4928!"
    Runner->>Coord: Forward user prompt
    Note over Coord: Analyzes intent vs sub-agent descriptions.<br/>Matches BillingSpecialist description.
    Coord->>Tool: Call transfer_to_agent(agent_name="BillingSpecialist")
    Tool-->>Runner: Emit Transfer Event
    Runner->>Billing: Activate BillingSpecialist with full conversation context
    Billing-->>Runner: "I apologize for the double charge on invoice #4928..."
    Runner-->>User: Display Billing Specialist response
```

---

## 🔑 Key Concepts

### 1. Automatic Tool Injection via `sub_agents`
You do not need to manually write routing code or declare custom transfer tools. Simply list the specialist agents in the `sub_agents` parameter:
```python
from google.adk.agents import LlmAgent

root_agent = LlmAgent(
    name="CustomerSupportCoordinator",
    model="gemini-3.8-flash",
    description="Main triage desk that routes customers to the appropriate department.",
    instruction="Analyze the request and route using transfer_to_agent.",
    sub_agents=[billing_agent, tech_agent],
)
```

### 2. The Critical Importance of Sub-Agent `description`
When generating tool definitions for the Gemini model, ADK generates a tool schema for `transfer_to_agent` whose documentation is dynamically built from each sub-agent's `description`:
```python
billing_agent = LlmAgent(
    name="BillingSpecialist",
    model="gemini-3.8-flash",
    description="Handles questions regarding payments, invoices, refunds, and subscription plans.",
    instruction="You are a billing specialist...",
)
```
> [!TIP]
> Always provide specific, distinct `description` attributes on your sub-agents so the coordinator model can make disambiguated routing decisions.

### 3. Context & History Preservation
When control is transferred to `BillingSpecialist`, the sub-agent receives the complete conversation history from the session, allowing it to immediately know the customer's issue without asking them to repeat themselves.

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative coordinator and specialist sub-agents exporting `root_agent` for `adk web`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone runner demonstrating multi-turn conversation with automated routing in the terminal.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder:
```bash
adk web
```
Select **`routing_00_transfer_to_agent`**. Test with different questions:
* *"Can I get a refund for my last bill?"* → routed to `BillingSpecialist`.
* *"My API returns error 500 when calling /auth"* → routed to `TechSupportSpecialist`.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the headless script:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Multi-Agent System & Routing](https://adk.dev/workflows/)
* [Sub-Agent Handoffs & Transfers](https://adk.dev/agents/routing/)
* [Agent Descriptions and Tool Generation](https://adk.dev/agents/)
