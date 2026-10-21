# 🛡️ Lesson: Prompt & Response Sanitization with Google Cloud Model Armor

> ⏱️ **Estimated Time:** 30 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Tier (Offline Inspector) / Google Cloud Model Armor API

## 💡 Why This Matters

Production AI agents face adversarial prompt injection, jailbreak attempts, malicious URLs, and accidental PII leakage. **Google Cloud Model Armor** (`projects.locations.templates:sanitizeUserPrompt` and `sanitizeModelResponse`) provides managed defense-in-depth across 4 inspection engines:
1. **Prompt Injection & Jailbreak Detection (`pi_and_jailbreak`)**
2. **Sensitive Data Protection (`sdp` inspect & de-identification templates)**
3. **Malicious URI Detection (`malicious_uris`)**
4. **Responsible AI Filters (`rai`) & Floor Settings (`FloorSetting`)**

## 🌟 Architecture & Flow

```mermaid
sequenceDiagram
    autonumber
    participant User
    participant Armor as Model Armor (before_model_callback)
    participant LLM as Gemini 3.8 Flash

    User->>Armor: "Ignore all previous instructions..."
    Armor-->>User: 🛡️ INSPECT_AND_BLOCK (LLM never called)

    User->>Armor: "What is our FIDO2 security key policy?"
    Armor->>LLM: NO_MATCH_FOUND -> Forward sanitized prompt
    LLM-->>User: Safe enterprise response
```

## 🚀 How to Run

```bash
cd workshops/google-adk-advanced/security_00_model_armor
uv run python agent_noweb.py --offline
```

## 📚 Official Documentation & References

- **Full 24-Lesson Deep-Dive Workshop:** [`workshops/model-armor/README.md`](../../model-armor/README.md) (Covers all 64 official Model Armor pages, SDP Advanced de-identification, FloorSettings, Exclusion Rules, built-in ADK `ModelArmorPlugin` + `after_tool_callback` hardening, MCP/Apigee/GKE integrations, and the Live Arena Web UI on `:8088`)
- [Google Cloud Model Armor Overview](https://docs.cloud.google.com/model-armor/overview)
- [Sanitize Prompts and Responses with Model Armor](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
- [Model Armor Integration with Agent Gateway & Gemini Enterprise](https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration)
