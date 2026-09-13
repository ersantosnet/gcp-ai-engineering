# 🔍 Lesson: Built-in Google Search Grounding

In previous lessons, you created custom Python function tools and wrapped agents as tools. In this lesson, you will learn how to use **ADK's built-in `google_search` tool** for real-time web search without writing any custom API integration or parsing code.

---

## 🌟 Key Concept

Google ADK provides pre-built tools for common capabilities. The `google_search` tool connects Gemini directly to live web grounding:

```python
from google.adk.agents import LlmAgent
from google.adk.tools import google_search

root_agent = LlmAgent(
    name="search_grounded_agent",
    model="gemini-2.5-flash",
    instruction="Ground all your answers with up-to-date facts using google_search.",
    tools=[google_search]
)
```

The underlying Gemini model autonomously decides when a question requires current real-world knowledge (e.g. current events, sports scores, recent releases) and invokes Google Search automatically.

---

## 🚀 How to Run

### 1. Web UI (`adk web`)
Run the ADK development web UI:
```bash
adk web
```
Select `tools_02_builtin_search` in the browser interface.

### 2. Standalone Terminal (`agent_noweb.py`)
Run the self-contained runner script directly:
```bash
uv run python agent_noweb.py
```
