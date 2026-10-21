# 🛡️ OWASP Top 10 for LLM Applications (2025) → Model Armor Mapping

| OWASP LLM 2025 Risk | Model Armor Filter / Feature | Workshop Lessons |
| :--- | :--- | :--- |
| **LLM01: Prompt Injection** | `PiAndJailbreakFilterSettings` + `MultiLanguageDetectionMetadata` + `after_tool_callback` | `01.1`, `02.1`, `04.4`, `05.3` |
| **LLM02: Sensitive Information Disclosure** | `SdpBasicConfig` & `SdpAdvancedConfig` (`deidentify_result.data.text` + Image `redact_result`) | `02.3`, `02.4`, `04.4` |
| **LLM04: Data and Model Poisoning** | `ByteDataItem` PDF/Office scanning + `VirusScanFilterResult` (Antivirus) | `02.4` |
| **LLM05: Improper Output Handling** | `MaliciousUriFilterSettings` + `sanitizeModelResponse` | `01.4`, `02.4`, `04.3` |
| **LLM06: Excessive Agency** | `McpServerFloorSetting` (`GOOGLE_MCP_SERVER`) + `HardenedModelArmorADKGuard.after_tool_callback` | `04.4`, `05.3` |
| **LLM07: System Prompt Leakage** | `LOW_AND_ABOVE` confidence threshold (`ma-ws-strict`) + response SDP custom InfoTypes | `01.3`, `02.3` |
| **LLM09: Misinformation & Harmful Output** | `RaiFilterSettings` (`HATE_SPEECH`, `HARASSMENT`, `DANGEROUS`, `SEXUALLY_EXPLICIT`) + CSAM | `02.2` |

- **Reference:** [https://docs.cloud.google.com/model-armor/best-practices](https://docs.cloud.google.com/model-armor/best-practices)
