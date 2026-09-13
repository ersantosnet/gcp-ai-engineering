# 📄 Lesson 15: No-Code Declarative Agent Config (root_agent.yaml)

Did you know you can build, configure, and orchestrate Google ADK agents without writing any Python execution code? In this lesson, you will master **Declarative Agent Config** using **`root_agent.yaml`**.

---

## 🌟 Concept & Motivation

As highlighted in your NotebookLM guide (*"08. Google's ADK : Building Agents only using Config [ NO CODE]"*), ADK provides native support for declarative YAML specifications:
- **`root_agent.yaml`**: A declarative manifest describing the agent class, name, Gemini model, multi-line instructions, and assigned tools.
- **Native Discovery**: ADK's `adk web`, `adk run`, and `adk api_server` CLI commands automatically locate and execute `root_agent.yaml` without needing an `agent.py` script.
- **`AgentLoader` / `config_agent_utils`**: Under the hood, ADK dynamically validates the YAML file against the agent schema and instantiates the proper `LlmAgent` object.

---

## 🏗️ Architecture Diagram

```mermaid
flowchart TD
    subgraph DECLARATIVE["root_agent.yaml (No-Code Manifest)"]
        CLASS["agent_class: llm_agent"]
        NAME["name: declarative_support_agent"]
        MODEL["model: gemini-2.5-flash"]
        PROMPT["instructions: multi-line prompt"]
    end

    subgraph RUNTIME["ADK Runtime Discovery"]
        LOADER["AgentLoader / config_agent_utils"]
    end

    subgraph INTERFACES["Zero-Code Execution"]
        WEB["adk web (Interactive UI)"]
        CLI["adk run (Terminal Chat)"]
        API["adk api_server (REST Endpoints)"]
        PY["Python: agent_noweb.py"]
    end

    DECLARATIVE --> LOADER
    LOADER --> WEB
    LOADER --> CLI
    LOADER --> API
    LOADER --> PY
```

---

## 🔍 Code Walkthrough

### 1. The Declarative Manifest (`root_agent.yaml`)
```yaml
agent_class: LlmAgent
name: declarative_support_agent
description: A declarative no-code agent configured purely via YAML.
model: gemini-2.5-flash
instruction: |
  You are an expert technical support assistant.
  Provide clear, step-by-step troubleshooting recommendations.
  Always format your response with structured headings and concise bullet points.
```
- **`agent_class`**: Supported values include `LlmAgent`, `Workflow`, etc.
- **`instruction: |`**: The YAML pipe operator allows multi-line formatting while preserving whitespace.

### 2. Loading Declarative Agents in Python (`agent_noweb.py`)
```python
from google.adk.agents import config_agent_utils

config_path = os.path.join(os.path.dirname(__file__), "root_agent.yaml")
root_agent = config_agent_utils.from_config(config_path)

runner = Runner(app_name=APP_NAME, agent=root_agent, session_service=session_service)
```

---

## 🚀 How to Run

### Option A: Interactive Web UI (Zero Python Code!)
```bash
adk web
```
ADK detects `root_agent.yaml` and launches the playground immediately.

### Option B: Interactive Terminal Chat
```bash
adk run
```

### Option C: Standalone Python Runner
```bash
uv run python agent_noweb.py
```

---

## 💡 Key Takeaways & Best Practices
- Declarative YAML files allow non-programmers and prompt engineers to create and tweak agents safely.
- Sub-agents can be referenced inside YAML using `- config_path: child_agent.yaml`.
- Perfect for GitOps workflows where agent configurations are reviewed and deployed independently of application code.

---

## 📚 Official Documentation Links
- [Google ADK Agent Config Documentation](https://adk.dev/agents/config/)
- [YAML Specification](https://yaml.org/)
