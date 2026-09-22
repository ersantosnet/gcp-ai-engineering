# 📁 Lesson 17: Session Artifacts & Document Grounding (load_artifacts)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson 17: Session Artifacts & Document Grounding (load_artifacts)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson 17: Session Artifacts & Document Grounding (load_artifacts)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 17: Session Artifacts & Document Grounding (load_artifacts)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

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
    model="gemini-2.5-flash",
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
