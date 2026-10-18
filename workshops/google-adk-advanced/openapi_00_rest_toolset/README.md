# 📑 Lesson: Automated REST Tool Generation (`OpenAPIToolset`)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Production AI agent systems require deterministic orchestration, structured tool contracts, and auditable session state. **📑 Lesson: Automated REST Tool Generation (`OpenAPIToolset`)** provides a core building block in the Google Agent Development Kit (`google-adk 2.x`) for designing reliable, testable agentic workflows that run both locally in deterministic `--offline` mode and against live Gemini models.

## 🎯 Learning Objectives

By completing **📑 Lesson: Automated REST Tool Generation (`OpenAPIToolset`)**, you will be able to:
1. **Understand the Agentic Architecture:** Explain the control flow, state lifecycle, and production trade-offs behind **📑 Lesson: Automated REST Tool Generation (`OpenAPIToolset`)**.
2. **Write Production-Grade ADK Code:** Implement and execute the complete working agent via `agent.py` (`adk web`) and headless `agent_noweb.py --offline`.
3. **Enforce Operational Safety & Verification:** Avoid fragile prompt-only guardrails, validate tool/schema contracts deterministically, and verify event traces.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-advanced`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

In enterprise engineering, integrating an agent with dozens or hundreds of backend microservice endpoints by manually writing `@tool` Python wrappers is tedious, fragile, and difficult to maintain as API schemas change.

Google ADK's **`OpenAPIToolset`** automates this entirely: it accepts an **OpenAPI 3.0 specification** (JSON or YAML), resolves `$ref` schemas, parses path/query/body parameters, and synthesizes callable **`RestApiTool`** instances on the fly.

---

## 🌟 Architecture & Synthesis Flow

`OpenAPIToolset` acts as an automated bridge between standard REST contracts and Gemini function declarations:

```mermaid
sequenceDiagram
    autonumber
    participant Spec as OpenAPI Spec (openapi_spec.json)
    participant Toolset as OpenAPIToolset
    participant Agent as WarehouseInventoryAgent
    participant Model as Gemini LLM
    participant API as Remote REST Endpoint

    Spec->>Toolset: Parse OpenAPI 3.0 document
    Toolset->>Toolset: Resolve paths, methods & parameters
    Toolset->>Agent: Expose synthesized tools: [getProductCatalogItem, checkWarehouseStock]
    
    Agent->>Model: Register tools with auto-derived parameter schemas
    Model-->>Agent: Propose call: getProductCatalogItem(product_id="PROD-100")
    Agent->>Toolset: Execute tool
    Toolset->>API: HTTP GET /products/PROD-100
    API-->>Toolset: HTTP 200 {name: "Ergonomic Chair", price_usd: 199.99}
    Toolset-->>Agent: JSON Result
    Agent-->>Model: Feed response into conversation context
```

---

## 🔑 Key Concepts

### 1. `OpenAPIToolset` Initialization
You can initialize `OpenAPIToolset` from a Python dictionary or raw JSON/YAML string:
```python
from google.adk.tools.openapi_tool.openapi_spec_parser.openapi_toolset import OpenAPIToolset

openapi_toolset = OpenAPIToolset(spec_dict=openapi_spec_dict)
```

### 2. Native Toolset Protocol
Because `OpenAPIToolset` implements ADK's `BaseToolset` protocol, it can be passed directly into an `LlmAgent`'s `tools` array:
```python
root_agent = LlmAgent(
    name="WarehouseInventoryAgent",
    model="gemini-3.8-flash",
    instruction="Use the OpenAPI REST tools to check catalogs and stock.",
    tools=[openapi_toolset],
)
```

### 3. Authentication & Headers
`OpenAPIToolset` supports pluggable security schemes:
* **API Key Auth**: Injected via headers or query parameters.
* **OAuth2 / Bearer Tokens**: Configured with `auth_scheme` and `auth_credential`.
* **Dynamic Headers**: Customized via `header_provider`.

---

## 📂 Code Structure

* [`openapi_spec.json`](./openapi_spec.json): OpenAPI 3.0 document defining warehouse catalog and stock check endpoints.
* [`agent.py`](./agent.py): Declarative definition configuring `OpenAPIToolset` on `root_agent`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner inspecting the synthesized tool schemas and executing an agent turn.

---

## 🚀 How to Run

### 1. Standalone Terminal Runner (`agent_noweb.py`)
Run the script to inspect the generated tools and test execution:
```bash
cd openapi_00_rest_toolset
uv run python agent_noweb.py
```

### 2. Interactive Web UI (`adk web`)
From the `workshops/google-adk-advanced` folder:
```bash
adk web
```
Select **`openapi_00_rest_toolset`** and ask:
```text
Look up product PROD-100 and check its stock in the us-central warehouse.
```

---

## 📚 Official Documentation & References

* [Google ADK OpenAPI Toolset](https://adk.dev/tools-custom/)
* [OpenAPI 3.0 Specification Standard](https://swagger.io/specification/)
* [Apigee API Hub Toolset Integration](https://adk.dev/tools-custom/)
