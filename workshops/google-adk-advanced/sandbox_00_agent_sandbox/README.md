# 🛡️ Lesson: Isolated Code & Action Execution (`Agent Sandbox`)

> ⏱️ **Estimated Time:** 30 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Tier (Offline Plan) / Vertex AI Agent Sandbox

## 💡 Why This Matters

Never execute LLM-generated code, shell commands, or browser automation directly on the host process (`UnsafeLocalCodeExecutor`). Google Cloud's **Gemini Enterprise Agent Platform Sandbox** provides hardware-isolated microVMs and ephemeral containers across three specialized profiles:
1. **`PYTHON_DATA_SCIENCE` (`VertexAiCodeExecutor`):** Stateful Python kernel with `numpy`, `pandas`, `scikit-learn`, and `matplotlib` with network egress disabled by default.
2. **`SHELL`:** Ephemeral Linux container restricted by VPC Service Controls for CLI diagnostics.
3. **`COMPUTER_USE`:** Isolated headless browser environment (`1280x800` viewport) for UI action loops.

## 🌟 Architecture & Flow

```mermaid
flowchart LR
    Agent["SandboxedExecutionAgent"] --> Gate["Sandbox Dispatcher"]
    Gate --> Py["PYTHON_DATA_SCIENCE<br/>(MicroVM / No Egress)"]
    Gate --> Sh["SHELL<br/>(VPC-SC Restricted)"]
    Gate --> CU["COMPUTER_USE<br/>(Headless Browser)"]
```

## 🚀 How to Run

```bash
cd workshops/google-adk-advanced/sandbox_00_agent_sandbox
uv run python agent_noweb.py --offline
```

## 📚 Official Documentation & References

- [Gemini Enterprise Agent Platform — Agent Sandbox Overview](https://docs.cloud.google.com/agent-builder/agent-engine/code-execution/overview)
- [Google ADK Code Execution Tools](https://adk.dev/tools/google-cloud/code-execution/)
