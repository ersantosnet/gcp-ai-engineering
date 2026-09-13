# 🔄 Lesson 04: Full Schema Contracts (Input & Output Guarantees)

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
    model="gemini-2.5-flash",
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
- [Google ADK Schema Guide](https://adk.dev/agents/schemas/)
- [Pydantic Models Documentation](https://docs.pydantic.dev/latest/concepts/models/)
- [Gemini Constrained Generation Reference](https://ai.google.dev/gemini-api/docs/structured-output)
