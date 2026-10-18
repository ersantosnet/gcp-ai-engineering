# 💎 Lesson 02: Structured Output (Pydantic Schema & output_key)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **💎 Lesson 02: Structured Output (Pydantic Schema & output_key)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **💎 Lesson 02: Structured Output (Pydantic Schema & output_key)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **💎 Lesson 02: Structured Output (Pydantic Schema & output_key)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Unstructured natural language responses can break downstream software pipelines. In this lesson, you will learn how to enforce deterministic, machine-readable JSON responses using **`output_schema`** and store the structured data into session memory using **`output_key`**.

---

## 🌟 Concept & Motivation

When integrating LLM agents into backend APIs, mobile apps, or databases, you need guaranteed data contracts:
- **`output_schema`**: A Pydantic `BaseModel` class passed to `LlmAgent`. Gemini uses constrained decoding to guarantee that its output strictly conforms to the JSON schema of your model.
- **`output_key`**: An optional string identifier. When defined, ADK automatically parses the validated response and saves it into `session.state[output_key]`, allowing other agents or pipeline steps to immediately consume the structured payload.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart LR
    subgraph INPUT["User Prompt"]
        PROMPT["'Analyze: Apple Inc. (AAPL)'"]
    end

    subgraph AGENT["LlmAgent"]
        SCHEMA["output_schema: CompanyAnalysis"]
        OUT_KEY["output_key: 'company_data'"]
    end

    subgraph GEMINI["Gemini 2.5 Flash"]
        CONSTRAINED["Constrained Decoding / JSON Mode"]
    end

    subgraph OUTPUT["Results & Storage"]
        JSON_OUT["Strict JSON: {name, ticker, industry, sentiment}"]
        STATE["session.state['company_data']"]
    end

    INPUT --> AGENT
    AGENT -->|"Enforces Schema"| GEMINI
    GEMINI -->|"Validates"| SCHEMA
    SCHEMA --> JSON_OUT
    JSON_OUT -->|"Persisted to"| STATE
```

---

## 🔍 Code Walkthrough

### 1. Defining the Schema & Agent (`agent.py`)
```python
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent

class CompanyAnalysis(BaseModel):
    name: str = Field(description="Full legal name of the company")
    ticker: str = Field(description="Stock ticker symbol")
    industry: str = Field(description="Primary industry vertical")
    summary: str = Field(description="Executive summary of operations")
    sentiment: str = Field(description="Market sentiment: Bullish, Bearish, or Neutral")

root_agent = LlmAgent(
    name="structured_output_agent",
    model="gemini-3.8-flash",
    description="Analyzes companies and outputs structured JSON data.",
    instruction="Extract factual company metrics according to the requested schema.",
    output_schema=CompanyAnalysis,
    output_key="company_data",
)
```
- **`Field(description=...)`**: Provides schema metadata directly to Gemini, acting as field-level prompting.
- **`output_schema=CompanyAnalysis`**: Constrains the model's token sampling to output only valid JSON matching this class.
- **`output_key="company_data"`**: Automatically saves the resulting object to `session.state["company_data"]`.

### 2. Validating the Output Programmatically (`agent_noweb.py`)
```python
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
async for response in responses:
    if response.is_final_response:
        print("Raw JSON Response:", response.content.parts[0].text)

# Inspect session state
session = await session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID)
print("Persisted State:", session.state.get("company_data"))
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

Expected JSON Output:
```json
{
  "name": "Apple Inc.",
  "ticker": "AAPL",
  "industry": "Consumer Electronics & Software",
  "summary": "Apple designs, manufactures, and markets smartphones, personal computers, tablets, wearables, and accessories.",
  "sentiment": "Bullish"
}
```

---

## 💡 Key Takeaways & Best Practices
- Never parse markdown backticks (` ```json `) manually when you can use `output_schema`.
- Always provide clear `Field(description=...)` annotations to guide the model on tricky fields (like dates, enums, or nested objects).
- Pair `output_schema` with `output_key` to build stateful pipelines where each agent populates a piece of the session state.

---

## 📚 Official Documentation Links
- [Google ADK Structured Output Guide](https://adk.dev/agents/models/)
- [Gemini Structured Outputs with Pydantic](https://ai.google.dev/gemini-api/docs/structured-output)
- [Pydantic Official Documentation](https://docs.pydantic.dev/latest/)
