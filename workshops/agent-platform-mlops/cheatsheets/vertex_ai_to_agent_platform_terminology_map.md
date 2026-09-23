# 🔄 Official Terminology Map: Vertex AI to Gemini Enterprise Agent Platform (`vertex-ai-name-changes`)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference | **Theme:** Gemini Enterprise Agent Platform — P2: Agent, Session, Memory, Sandbox & RAG REST API Reference

> ⏱️ **Estimated Time:** 30–45 mins | 📊 **Level:** Intermediate to Advanced | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Use this quick-reference decision card during architecture reviews and design interviews to select the optimal **Gemini Enterprise Agent Platform** pattern based on quantitative SLAs and cost constraints.

---

| Former Name (`Vertex AI`) | Current Name (`Gemini Enterprise Agent Platform`) | Python SDK Namespace (`google.cloud.aiplatform`) | Documentation Path |
|---|---|---|---|
| **Vertex AI Platform** | **Gemini Enterprise Agent Platform** | `google.cloud.aiplatform` / `vertexai` | `/gemini-enterprise-agent-platform/overview` |
| **Vertex AI Pipelines** | **Agent Platform Pipelines** | `aiplatform.PipelineJob` / `kfp.dsl` | `/gemini-enterprise-agent-platform/machine-learning/pipelines` |
| **Vertex AI Feature Store** | **Agent Platform Feature Store** | `aiplatform.FeatureOnlineStore` / `FeatureGroup` | `/gemini-enterprise-agent-platform/reference/rest/v1/projects.locations.featureOnlineStores` |
| **Vertex AI Vector Search 2.0** | **Agent Retrieval** | `vectorsearch_v1beta` (`Collection` / `DataObject`) | `/gemini-enterprise-agent-platform/build/vector-search-2` |
| **Vertex AI Vector Search (1.0)** | **Vector Search (ScaNN)** | `aiplatform.MatchingEngineIndex` | `/gemini-enterprise-agent-platform/build/vector-search` |
| **Vertex AI Agent Engine** | **Agent Runtime** | `vertexai.agent_engines` / `reasoningEngines` | `/gemini-enterprise-agent-platform/scale/runtime` |
| **Vertex AI Workbench** | **Agent Platform Workbench** | `notebooks_v1` / `NotebookExecutionJob` | `/gemini-enterprise-agent-platform/notebooks/workbench` |

---

## 📚 Official Gemini Enterprise Agent Platform Documentation References

- [Vertex AI to Gemini Enterprise Agent Platform Name Changes](https://docs.cloud.google.com/gemini-enterprise-agent-platform/vertex-ai-name-changes)
- [Machine Learning Python SDK Reference](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/use-python-sdk-ref)
