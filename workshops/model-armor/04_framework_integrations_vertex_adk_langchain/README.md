# Module 04 — Framework Integrations: Vertex AI Gemini, Google ADK & LangChain

| Lesson | Topic | Key APIs & Concepts |
| :--- | :--- | :--- |
| [`04_01_vertex_ai_inline_config_and_floor_enforcement`](./04_01_vertex_ai_inline_config_and_floor_enforcement/README.md) | Vertex AI Inline Config & Floor Settings | `types.ModelArmorConfig`, `AiPlatformFloorSetting`, `finish_reason == 'MODEL_ARMOR'` |
| [`04_02_google_adk_builtin_model_armor_plugin`](./04_02_google_adk_builtin_model_armor_plugin/README.md) | Built-In Google ADK `ModelArmorPlugin` | `google.adk.integrations.model_armor.ModelArmorPlugin`, `custom_metadata={'model_armor_blocked': True}` |
| [`04_03_langchain_runnables_and_middleware`](./04_03_langchain_runnables_and_middleware/README.md) | LangChain Runnables & Middleware | `ModelArmorSanitizePromptRunnable`, `ModelArmorSanitizeResponseRunnable`, `ModelArmorMiddleware` |
| [`04_04_closing_adk_plugin_gaps_after_tool_and_sdp`](./04_04_closing_adk_plugin_gaps_after_tool_and_sdp/README.md) | Closing the 3 Built-In ADK Plugin Gaps | `after_tool_callback` indirect injection defense, SDP prompt rewriting, multimodal `ByteDataItem` |

## Official Model Armor Documentation References

| Topic | Official Link |
| :--- | :--- |
| Vertex AI Integration | [https://docs.cloud.google.com/model-armor/model-armor-vertex-integration](https://docs.cloud.google.com/model-armor/model-armor-vertex-integration) |
| LangChain Integration | [https://docs.cloud.google.com/model-armor/model-armor-langchain-integration](https://docs.cloud.google.com/model-armor/model-armor-langchain-integration) |
| Integrations Overview | [https://docs.cloud.google.com/model-armor/integrations](https://docs.cloud.google.com/model-armor/integrations) |
