---
marp: true
theme: default
paginate: true
---

# 🛡️ Google Cloud Model Armor — Deck 2: Governance & Framework Integrations

- **Hierarchical Floor Settings:** `Organization` → `Folder` → `Project` minimum baselines
- **Exclusion Rules:** `WordList` & `RegexRule` (max 50 rules, first 512 KB)
- **Streaming Modes:** `STREAMING_MODE_BUFFERED` vs. `STREAMING_MODE_REALTIME`
- **FinOps:** First 2M tokens/month FREE, then `$0.10 / 1M tokens`

---

## Vertex AI, Google ADK & LangChain

- **Vertex AI:** `types.ModelArmorConfig` (mutually exclusive with `safety_settings`)
- **Google ADK:** `ModelArmorPlugin` + closing the 3 gaps (`after_tool_callback`, SDP rewrite, `ByteDataItem`)
- **LangChain:** `ModelArmorSanitizePromptRunnable` & `ModelArmorMiddleware` (`fail_open=False`)

- Reference: [https://docs.cloud.google.com/model-armor/model-armor-vertex-integration](https://docs.cloud.google.com/model-armor/model-armor-vertex-integration)
