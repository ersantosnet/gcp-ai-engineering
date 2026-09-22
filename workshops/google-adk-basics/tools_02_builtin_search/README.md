# 🌐 Lesson 07: Live Web Grounding (Built-in Google Search)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson 07: Live Web Grounding (Built-in Google Search)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson 07: Live Web Grounding (Built-in Google Search)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 07: Live Web Grounding (Built-in Google Search)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Static LLMs suffer from knowledge cutoff limits and hallucinations on recent world events. In this lesson, you will ground your agent in real-time world knowledge using ADK's built-in **`google_search`** tool.

---

## 🌟 Concept & Motivation

Instead of signing up for third-party SERP APIs, writing scraping code, or chunking web pages into vector databases:
- **`google_search`**: A built-in ADK tool that natively connects Gemini to Google's search index.
- Requires zero API boilerplate or scraper infrastructure.
- Gemini automatically determines whether a user query requires web grounding, formulates effective search queries, inspects the top results, and cites verifiable sources.

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant Agent as root_agent
    participant Gemini as Gemini 2.5 Flash
    participant Search as Google Search Engine

    User->>Agent: "What were yesterday's major AI tech announcements?"
    Agent->>Gemini: Prompt + google_search tool definition
    Gemini-->>Agent: FunctionCall: google_search(query="AI announcements September 2026")
    Agent->>Search: Dispatches query to Google index
    Search-->>Agent: Returns live web snippets & URLs
    Agent->>Gemini: FunctionResponse: Web grounding data
    Gemini-->>Agent: Grounded response with markdown citations
    Agent-->>User: "Yesterday, Google announced..."
```

---

## 🔍 Code Walkthrough

### 1. Equipping the Agent with Search (`agent.py`)
```python
from google.adk.agents import LlmAgent
from google.adk.tools import google_search

# Built-in google_search tool provides zero-code grounding
root_agent = LlmAgent(
    name="search_grounded_agent",
    model="gemini-2.5-flash",
    description="An agent grounded in real-time information via Google Search.",
    instruction=(
        "You are a factual research assistant. When answering questions about recent events, "
        "current facts, or dynamic news, ALWAYS use the google_search tool to ground your response."
    ),
    tools=[google_search],
)
```

### 2. Running the Grounded Agent Offline (`agent_noweb.py`)
```python
content = types.Content(role="user", parts=[types.Part.from_text(text="What is the current status of the Artemis space missions?")])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
The Web UI will display the Google Search grounding chips and cited links.

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Use `google_search` whenever fresh knowledge or external verification is required.
- Encourage grounding in the agent's instructions: *"When answering questions about current facts, verify using google_search."*
- Gemini handles query expansion and multi-query search passes automatically.

---

## 📚 Official Documentation Links
- [Google ADK Built-in Search Tool](https://adk.dev/tools-builtin/google-search/)
- [Gemini Grounding with Google Search](https://ai.google.dev/gemini-api/docs/grounding)
