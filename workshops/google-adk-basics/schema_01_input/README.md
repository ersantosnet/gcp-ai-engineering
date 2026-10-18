# 🛡️ Lesson 03: Structured Input Validation (Pydantic input_schema)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🛡️ Lesson 03: Structured Input Validation (Pydantic input_schema)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🛡️ Lesson 03: Structured Input Validation (Pydantic input_schema)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🛡️ Lesson 03: Structured Input Validation (Pydantic input_schema)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In Lesson 02, you mastered structured outputs. In this lesson, you will learn how to enforce typed input contracts on the client side using **`input_schema`**.

---

## 🌟 Concept & Motivation

In enterprise agent architectures, you cannot always accept arbitrary free-form text. For example, a financial calculator agent must receive a numerical amount, a target currency, and a duration—not ambiguous conversational prose.

- **`input_schema`**: A Pydantic `BaseModel` that strictly validates incoming user payloads before the agent processes them.
- If a client provides missing fields or invalid types, the validation layer intercepts the request early, preventing wasted LLM inference costs and hallucinated parameters.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart TD
    subgraph CLIENT["Client Request"]
        REQ["JSON Payload: {amount: 5000, interest_rate: 0.05, years: 3}"]
    end

    subgraph VALIDATION["Input Validation Gate"]
        SCHEMA["input_schema: LoanRequest (Pydantic)"]
        CHECK{"Valid Schema?"}
    end

    subgraph EXECUTION["Agent Processing"]
        AGENT["root_agent (LlmAgent)"]
        GEMINI["Gemini 2.5 Flash"]
        RESP["Calculated Financial Schedule"]
    end

    REQ --> SCHEMA
    SCHEMA --> CHECK
    CHECK -->|"Yes"| AGENT
    CHECK -->|"No"| ERR["Early Validation Error (No LLM Call)"]
    AGENT --> GEMINI
    GEMINI --> RESP
```

---

## 🔍 Code Walkthrough

### 1. Declaring Input Schema on Agent (`agent.py`)
```python
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent

class LoanCalculationInput(BaseModel):
    principal_amount: float = Field(gt=0, description="Principal loan amount in USD")
    annual_interest_rate: float = Field(ge=0, le=1.0, description="Interest rate as a decimal (e.g. 0.05 for 5%)")
    loan_term_years: int = Field(gt=0, description="Loan repayment duration in years")

root_agent = LlmAgent(
    name="loan_calculator_agent",
    model="gemini-3.8-flash",
    description="Calculates compound interest and amortization schedules based on structured input.",
    instruction="Calculate monthly payments and total interest based strictly on the provided input parameters.",
    input_schema=LoanCalculationInput,
)
```
- **Validation Constraints**: `gt=0` ensures positive numbers; `le=1.0` ensures the interest rate is a valid decimal.

### 2. Passing Structured Input in Runner (`agent_noweb.py`)
```python
# Create typed Pydantic object
loan_data = LoanCalculationInput(
    principal_amount=250000.0,
    annual_interest_rate=0.065,
    loan_term_years=30,
)

# Pass serialized JSON payload to runner
content = types.Content(role="user", parts=[types.Part.from_text(text=loan_data.model_dump_json())])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
The ADK Web UI automatically renders a structured form based on the Pydantic fields!

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Use `input_schema` whenever an agent is deployed as a backend microservice or API step in an automated workflow.
- Take full advantage of Pydantic validation rules (`gt`, `lt`, regex patterns) to catch bad data at the boundary.
- Web UIs can dynamically generate intuitive input forms directly from the agent's `input_schema`.

---

## 📚 Official Documentation Links
- [Google ADK Schema Guide](https://adk.dev/agents/models/)
- [Pydantic Field Constraints](https://docs.pydantic.dev/latest/concepts/fields/)
- [Gemini Structured Request API](https://ai.google.dev/gemini-api/docs/structured-output)
