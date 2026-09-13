# 🎛️ Lesson 14: Model Generation Parameters & Guardrails (GenerateContentConfig)

Default LLM generation parameters are optimized for creative conversation. However, classification, legal extraction, and structured tasks demand deterministic, tightly bounded responses. In this lesson, you will master **`GenerateContentConfig`**.

---

## 🌟 Concept & Motivation

In Google ADK, you can pass a **`types.GenerateContentConfig`** directly to the `LlmAgent` to control the underlying sampling math:
- **`temperature` (0.0 to 2.0)**: Lower values (0.0 - 0.2) collapse the probability distribution onto the highest-likelihood tokens, producing deterministic, factual answers. High values (0.8 - 1.2) introduce randomness for creative brainstorming.
- **`top_p`**: Nucleus sampling cutoff. Restricts the candidate tokens to the cumulative probability mass `top_p`.
- **`max_output_tokens`**: A hard ceiling preventing verbose or runaway responses, saving token costs and reducing latency.
- **`stop_sequences`**: Strings that immediately halt generation upon appearance.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart TD
    subgraph INPUT["User Prompt"]
        PROMPT["'Explain quantum entanglement.'"]
    end

    subgraph AGENT["LlmAgent Configuration"]
        CFG["generate_content_config (GenerateContentConfig)"]
        TEMP["temperature: 0.1 (Factual & Consistent)"]
        TOPP["top_p: 0.9 (Nucleus Filtering)"]
        TOKENS["max_output_tokens: 200 (Cost & Length Bound)"]
    end

    subgraph GEMINI["Gemini 2.5 Flash"]
        SAMPLER["Constrained Sampling Math"]
    end

    INPUT --> AGENT
    AGENT --> CFG
    CFG --> TEMP
    CFG --> TOPP
    CFG --> TOKENS
    CFG -->|"Enforced on"| SAMPLER
    SAMPLER -->|"Deterministic 2-Sentence Reply"| RESP["Output"]
```

---

## 🔍 Code Walkthrough

### 1. Configuring Generation Parameters (`agent.py`)
```python
from google.adk.agents import LlmAgent
from google.genai import types

generation_config = types.GenerateContentConfig(
    temperature=0.1,        # Deterministic, concise, low hallucination
    top_p=0.9,              # Nucleus probability threshold
    max_output_tokens=200,  # Enforce strict length limits
)

root_agent = LlmAgent(
    name="generation_config_agent",
    model="gemini-2.5-flash",
    description="An agent configured with strict generation parameters for deterministic, concise output.",
    instruction="You are a factual summarization agent. Answer user questions concisely in 2 sentences or less.",
    generate_content_config=generation_config,
)
```

### 2. Standalone Execution (`agent_noweb.py`)
```python
content = types.Content(role="user", parts=[types.Part.from_text(text="Explain quantum entanglement.")])
responses = runner.run_async(user_id=USER_ID, session_id=SESSION_ID, new_message=content)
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

---

## 💡 Key Takeaways & Best Practices
- Always set `temperature=0.0` or `0.1` for data extraction, coding, math, and JSON generation.
- Use `max_output_tokens` as a defensive guardrail to cap your Gemini API bill and enforce conciseness.
- For creative storytelling or brainstorming, tune `temperature` between `0.8` and `1.2`.

---

## 📚 Official Documentation Links
- [Google ADK Model Configurations](https://adk.dev/agents/models/)
- [Gemini Parameter Tuning Guide](https://ai.google.dev/gemini-api/docs/models/generative-models#model-parameters)
