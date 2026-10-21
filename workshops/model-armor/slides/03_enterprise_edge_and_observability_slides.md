---
marp: true
theme: default
paginate: true
---

# 🛡️ Google Cloud Model Armor — Deck 3: Enterprise Edge, MCP & Observability

- **Gemini Enterprise & Agentspace:** Bidirectional assistant screening (region-aligned)
- **Agent Gateway & Google Cloud MCP Servers:** `IntegratedService.GOOGLE_MCP_SERVER` (`bigquery.googleapis.com`)
- **Apigee & GKE Inference Gateway:** `<SanitizeUserPrompt>` XML policies & Envoy `ext_proc`

---

## Observability, Compliance & Capstone CTF

- **Cloud Logging & Audit Logs:** `log_sanitize_operations=True` + `cloudaudit.googleapis.com/{activity,data_access}`
- **Data Residency:** Regional `rep.googleapis.com` jurisdiction isolation
- **Capstone CTF (`grade.py`):** 100/100 score across 30 Red-Team scenarios and 15 Benign prompts

- Reference: [https://docs.cloud.google.com/model-armor/model-armor-mcp-google-cloud-integration](https://docs.cloud.google.com/model-armor/model-armor-mcp-google-cloud-integration)
