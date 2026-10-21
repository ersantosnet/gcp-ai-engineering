# Architecture 03 — Google ADK `ModelArmorPlugin` & `HardenedModelArmorADKGuard`

```mermaid
flowchart LR
    U["User Input + PDF/Image"] --> BMC["before_model_callback<br/>+ SDP Rewrite + ByteDataItem"]
    BMC --> AG["ADK LlmAgent"]
    AG --> TOOL["External Tool / MCP Call"]
    TOOL --> ATC["after_tool_callback<br/>(Screens FunctionResponse JSON)"]
    ATC --> AG
    AG --> AMC["after_model_callback"]
```

- **Reference:** [https://docs.cloud.google.com/model-armor/integrations](https://docs.cloud.google.com/model-armor/integrations)
