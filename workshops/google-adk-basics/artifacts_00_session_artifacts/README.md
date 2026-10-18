# 📁 Lesson 17: Session Artifacts & Document Grounding (load_artifacts)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **📁 Lesson 17: Session Artifacts & Document Grounding (load_artifacts)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **📁 Lesson 17: Session Artifacts & Document Grounding (load_artifacts)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **📁 Lesson 17: Session Artifacts & Document Grounding (load_artifacts)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-basics`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

Stuffing large PDF reports, legal contracts, or log files directly into system prompts wastes tokens, slows down inference, and risks context-window overflow. In this lesson, you will master **Session Artifacts** using **`LoadArtifactsTool`** and **`InMemoryArtifactService`**.

---

## 🌟 Concept & Motivation

As detailed in your Theme guide (*"14. How to handle Large Files using Artifacts Effectively"*, *"15. Artifacts - Code walkthrough"*):
- **Artifacts**: Session-scoped documents (text, PDFs, images, data files) stored outside the conversation token history.
- **`load_artifacts`**: A built-in ADK tool that advertises the names of all uploaded session artifacts to the agent.
- When the user asks a question about a file, Gemini autonomously invokes `load_artifacts(artifact_names=[...])` to pull only the required document text into context on demand!

---

## 🏗️ Architecture Diagram

```mermaid
sequenceDiagram
    autonumber
    participant User as User Query
    participant Runner as ADK Runner
    participant ArtSvc as InMemoryArtifactService
    participant Agent as root_agent (load_artifacts)
    participant Gemini as Gemini 2.5 Flash

    Note over ArtSvc: Stores 'sample_contract.txt' (SLA terms)
    User->>Runner: "What is the penalty if uptime drops below 95%?"
    Runner->>Agent: Passes query + list of artifact names ['sample_contract.txt']
    Agent->>Gemini: Gemini sees query and available document name
    Gemini-->>Agent: FunctionCall: load_artifacts(['sample_contract.txt'])
    Agent->>ArtSvc: load_artifact('sample_contract.txt')
    ArtSvc-->>Agent: Returns full document text
    Agent->>Gemini: FunctionResponse: Contract text
    Gemini-->>Agent: "According to Section 2, Acme Corp is entitled to a 50% credit..."
    Agent-->>User: Grounded Final Answer
```

---

## 🔍 Code Walkthrough

### 1. Enabling Artifact Loading on Agent (`agent.py`)
```python
from google.adk.agents import LlmAgent
from google.adk.tools import load_artifacts

root_agent = LlmAgent(
    name="artifact_reader_agent",
    model="gemini-3.8-flash",
    description="An agent that inspects and answers questions about session artifacts and uploaded documents.",
    instruction=(
        "You are an analytical assistant with access to session artifacts. "
        "When the user asks questions about documents or files, ALWAYS use the `load_artifacts` "
        "tool to inspect the relevant artifact and base your response on its exact contents."
    ),
    tools=[load_artifacts],  # Built-in artifact inspection tool
)
```

### 2. Saving Files to the Artifact Service (`agent_noweb.py`)
```python
artifact_service = InMemoryArtifactService()

# Pre-populate session storage with document
await artifact_service.save_artifact(
    app_name=APP_NAME,
    user_id=USER_ID,
    session_id=SESSION_ID,
    filename="sample_contract.txt",
    artifact=types.Part.from_text(text=contract_text),
)

# Connect runner with artifact service
runner = Runner(
    app_name=APP_NAME,
    agent=root_agent,
    session_service=session_service,
    artifact_service=artifact_service,
)
```

---

## 🚀 How to Run

### Option A: Interactive Web UI
```bash
adk web
```
In the Web UI, use the paperclip icon to upload files; they are automatically committed as session artifacts!

### Option B: Standalone Terminal Runner
```bash
uv run python agent_noweb.py
```

Expected Output:
```text
User Query: According to the SLA contract, what is the penalty if uptime drops below 95%?

Agent Response:
According to Section 2 (PENALTIES FOR DOWNTIME) of the SLA contract, 
if monthly uptime drops below 95.0%, Acme Corp is entitled to a 50% credit on the monthly service fee.
```

---

## 💡 Key Takeaways & Best Practices
- Use artifacts instead of prompt stuffing when dealing with long documents, PDFs, or user-uploaded files.
- ADK supports `FileArtifactService`, `InMemoryArtifactService`, and `GcsArtifactService` (Cloud Storage) interchangeably.
- Artifacts can be versioned and shared across turns or scoped to individual users using `user:filename` prefixes.

---

## 📚 Official Documentation Links
- [Google ADK Artifacts Documentation](https://adk.dev/artifacts/)
- [Gemini File API & Document Grounding](https://ai.google.dev/gemini-api/docs/document-processing)
