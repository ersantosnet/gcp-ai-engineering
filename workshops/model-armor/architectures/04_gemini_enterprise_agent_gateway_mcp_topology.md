# Architecture 04 — Gemini Enterprise, Agent Gateway & Google Cloud MCP Topology

```mermaid
flowchart LR
    EMP["Employee"] --> GE["Gemini Enterprise / Agentspace (us)"]
    GE <--> MA_US{{"Model Armor Template (us)"}}
    GE --> AGW["Agent Gateway"]
    AGW --> MCP["Google Cloud BigQuery MCP Server<br/>(McpServerFloorSetting)"]
```

- **References:**
  - [https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration](https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration)
  - [https://docs.cloud.google.com/model-armor/model-armor-mcp-google-cloud-integration](https://docs.cloud.google.com/model-armor/model-armor-mcp-google-cloud-integration)
