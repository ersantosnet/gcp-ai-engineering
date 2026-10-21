# Architecture 02 — SDP Basic vs. Advanced De-Identification Pipeline

```mermaid
flowchart LR
    U["User Prompt with SSN & Card"] --> MA{{"Model Armor Template<br/>(SdpAdvancedConfig)"}}
    MA --> DLP["Cloud DLP InspectTemplate + DeidentifyTemplate"]
    DLP --> RED["sdp_filter_result.deidentify_result.data.text<br/>('[US_SSN]', '[CREDIT_CARD_NUMBER]')"]
    RED --> LLM["Vertex AI Gemini (Never Sees Raw PII)"]
```

- **Reference:** [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
