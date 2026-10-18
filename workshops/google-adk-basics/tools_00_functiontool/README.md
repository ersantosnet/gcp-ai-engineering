# 🛠️ Lesson 05: Python Function Tools (Automatic Schema Extraction)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🛠️ Lesson 05: Python Function Tools (Automatic Schema Extraction)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🛠️ Lesson 05: Python Function Tools (Automatic Schema Extraction)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🛠️ Lesson 05: Python Function Tools (Automatic Schema Extraction)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

LLMs alone are isolated reasoning engines. In this lesson, you will give your agent "hands" to interact with Python code using **`FunctionTool`** (or passing native Python functions into `tools=[...]`).

---

## 🌟 Concept & Motivation

In Google ADK, you don't need to manually write complex JSON function declarations. ADK uses Python type hints, function signatures, and docstrings to automatically synthesize tool schemas for Gemini:
- **Docstring = Tool Description**: Gemini reads your function docstring to understand *when* and *why* to call your tool.
- **Type Annotations = Tool Parameters**: Argument types (`str`, `int`, `float`, `list`) are automatically converted into OpenAPI-compliant JSON schemas.
- **Return Value**: Functions return Python dictionaries or values, which are fed back to Gemini as tool execution outputs so the model can formulate its answer.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant Agent as root_agent (LlmAgent)
    participant Gemini as Gemini 2.5 Flash
    participant Tool as get_stock_quote (Python Function)

    User->>Agent: "What is the stock price of GOOGL?"
    Agent->>Gemini: Sends prompt + tool declaration (get_stock_quote schema)
    Gemini-->>Agent: FunctionCall(name="get_stock_quote", args={"ticker": "GOOGL"})
    Note over Agent, Tool: ADK detects tool call & executes local Python function
    Agent->>Tool: get_stock_quote(ticker="GOOGL")
    Tool-->>Agent: Returns {"ticker": "GOOGL", "price": 182.50, "currency": "USD"}
    Agent->>Gemini: FunctionResponse(result={"price": 182.50, ...})
    Gemini-->>Agent: "The current stock price of GOOGL is $182.50 USD."
    Agent-->>User: Final Answer
```

---

## 🔍 Code Walkthrough

### 1. Defining Function Tools (`agent.py`)
```python
from google.adk.agents import LlmAgent

def get_stock_quote(ticker: str) -> dict:
    """Fetches the latest trading price and currency for a publicly traded stock symbol.
    
    Args:
        ticker: The stock market ticker (e.g. GOOGL, MSFT, AAPL).
    """
    # Mock data lookup (in real life, call an API)
    prices = {
        "GOOGL": 182.50,
        "MSFT": 445.20,
        "AAPL": 224.30,
    }
    price = prices.get(ticker.upper(), 100.0)
    return {"ticker": ticker.upper(), "price": price, "currency": "USD"}

root_agent = LlmAgent(
    name="stock_analyst_agent",
    model="gemini-3.8-flash",
    description="An agent capable of looking up real-time stock quotes using Python tools.",
    instruction="You are a financial assistant. Use get_stock_quote to retrieve accurate stock data.",
    tools=[get_stock_quote],  # ADK automatically converts this into a FunctionTool
)
```

### 2. Standalone Runner Execution (`agent_noweb.py`)
```python
content = types.Content(role="user", parts=[types.Part.from_text(text="What is the price of GOOGL?")])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
```
- The ADK `Runner` automatically executes the function call, feeds the return dictionary back into the event loop, and yields the final natural language answer!

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
The Web UI displays the tool call badge and return payload in real-time!

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- **Docstrings are prompts**: Be extremely descriptive in your docstrings. Ambiguous docstrings lead to hallucinated function arguments.
- **Return Dictionaries**: Always return a `dict`. If you return a primitive (like a string or int), ADK wraps it in `{"result": ...}`.
- Async functions (`async def`) are fully supported by ADK out of the box.

---

## 📚 Official Documentation Links
- [Google ADK Function Tools Guide](https://adk.dev/tools-custom/function-tools/)
- [Gemini Function Calling API Reference](https://ai.google.dev/gemini-api/docs/function-calling)
