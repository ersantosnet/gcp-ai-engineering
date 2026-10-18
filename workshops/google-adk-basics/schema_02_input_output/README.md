# 🔄 Lesson 04: Full Schema Contracts (Input & Output Guarantees)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **🔄 Lesson 04: Full Schema Contracts (Input & Output Guarantees)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **🔄 Lesson 04: Full Schema Contracts (Input & Output Guarantees)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **🔄 Lesson 04: Full Schema Contracts (Input & Output Guarantees)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In this lesson, you will combine **`input_schema`** and **`output_schema`** to create completely deterministic, contract-driven AI microservices.

---

## 🌟 Concept & Motivation

In enterprise software engineering, robust services are defined by strong interfaces: typed inputs and typed outputs. 

By combining:
- **`input_schema`**: Validating client-provided data before inference
- **`output_schema`**: Constraining model generation to valid structured output
- **`output_key`**: Saving the verified result directly into session state

You transform non-deterministic generative models into reliable, typed software functions that can be chained together without defensive type-checking or parsing code.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart LR
    subgraph INTAKE["1. Typed Ingestion"]
        INPUT_DATA["Raw Request"] --> IN_SCHEMA["input_schema (CandidateProfile)"]
    end

    subgraph REASONING["2. Model Processing"]
        IN_SCHEMA -->|"Validated Schema"| AGENT["LlmAgent"]
        AGENT --> GEMINI["Gemini 2.5 Flash"]
    end

    subgraph DELIVERY["3. Structured Delivery"]
        GEMINI -->|"Constrained Decoding"| OUT_SCHEMA["output_schema (HiringEvaluation)"]
        OUT_SCHEMA --> STATE["session.state['evaluation_result']"]
    end
```

---

## 🔍 Code Walkthrough

### 1. Defining Input and Output Contracts (`agent.py`)
```python
from pydantic import BaseModel, Field
from google.adk.agents import LlmAgent

# Strict Input Contract
class CandidateProfile(BaseModel):
    name: str
    years_of_experience: int = Field(ge=0)
    primary_skills: list[str]
    target_role: str

# Strict Output Contract
class HiringEvaluation(BaseModel):
    candidate_name: str
    seniority_level: str = Field(description="Junior, Mid, Senior, or Staff")
    fit_score: int = Field(ge=1, le=10, description="Role fit score from 1 to 10")
    reasoning: str = Field(description="Evaluation justification")
    recommendation: str = Field(description="Hire, Reject, or Further Interview")

root_agent = LlmAgent(
    name="hiring_screener_agent",
    model="gemini-3.8-flash",
    description="Evaluates job candidates based on structured profile inputs.",
    instruction="Analyze the candidate's skills and experience against their target role. Produce a rigorous evaluation.",
    input_schema=CandidateProfile,
    output_schema=HiringEvaluation,
    output_key="evaluation_result",
)
```

### 2. Running the Typed Contract Pipeline (`agent_noweb.py`)
```python
candidate = CandidateProfile(
    name="Bob Vance",
    years_of_experience=8,
    primary_skills=["Python", "Google Cloud", "Kubernetes", "ADK"],
    target_role="Lead AI Systems Engineer",
)

content = types.Content(role="user", parts=[types.Part.from_text(text=candidate.model_dump_json())])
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

Expected Output:
```json
{
  "candidate_name": "Bob Vance",
  "seniority_level": "Senior",
  "fit_score": 9,
  "reasoning": "Candidate possesses strong cloud and modern agent orchestration skills with 8 years of relevant systems experience.",
  "recommendation": "Hire"
}
```

---

## 💡 Key Takeaways & Best Practices
- Full-schema agents are the ideal building blocks for complex DAGs and multi-agent workflows.
- `output_key` turns every agent into an automated state contributor.
- You can unit test full-schema agents deterministically using standard Pydantic assertions!

---

## 📚 Official Documentation Links
- [Google ADK Schema Guide](https://adk.dev/agents/models/)
- [Pydantic Models Documentation](https://docs.pydantic.dev/latest/concepts/models/)
- [Gemini Constrained Generation Reference](https://ai.google.dev/gemini-api/docs/structured-output)
