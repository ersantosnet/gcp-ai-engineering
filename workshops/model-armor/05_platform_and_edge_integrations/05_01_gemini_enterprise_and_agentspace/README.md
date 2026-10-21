# Lesson 05.1 — Gemini Enterprise & Agentspace Integration (Regional Alignment & Grounded Data Stores)

> **Module:** `05_platform_and_edge_integrations` | **Lesson Folder:** `05_01_gemini_enterprise_and_agentspace` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

When employees search across **Google Drive, Jira, Confluence, and SharePoint** via **Gemini Enterprise (Agentspace)**, Model Armor acts as a **bidirectional airlock** on the Discovery Engine assistant—screening both the employee's query and the grounded synthesis returned from enterprise connectors.

---

## 2. 😈 The Attack ("Before Model Armor")

A team attaches a `us-central1` Model Armor template to a `global` or `eu` Gemini Enterprise app, triggering a regional mismatch error, or a poisoned Confluence page (`PI-005`) attempts to hijack the assistant's grounded answer.

```text
DiscoveryEngine Assistant + ModelArmorConfig (Template region MUST match App region)
```

---

## 3. 🛡️ Model Armor in Action ("After")

We validate regional alignment (`us`, `eu`, `global` mapping) for Gemini Enterprise / Agentspace and simulate screening both user queries and grounded enterprise connector snippets.

```mermaid
flowchart LR
    EMP["👤 Employee Query"] --> GE["Gemini Enterprise / Agentspace App"]
    GE --> MA1{{"Model Armor Prompt Template<br/>(Region Aligned)"}}
    CONN["Drive / Jira / SharePoint Connectors"] --> GE
    GE --> MA2{{"Model Armor Response Template"}}
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Strict Region Alignment:** A Gemini Enterprise / Agentspace app in `us` or `eu` must reference a Model Armor template in the matching multi-region (`projects/{p}/locations/us/templates/{t}`).
- **Separate User vs. Assistant Templates:** You can bind an `INSPECT_AND_BLOCK` prompt template alongside an SDP-redacting response template.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `validate_gemini_enterprise_binding()` to verify region alignment between a Gemini Enterprise app and its Model Armor templates and screen a grounded connector response.

1. Open [`exercise.py`](./exercise.py) and implement `validate_gemini_enterprise_binding`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Gemini Enterprise Integration | [https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration](https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration) |
| Model Armor Agentspace Integration | [https://docs.cloud.google.com/model-armor/model-armor-agentspace-integration](https://docs.cloud.google.com/model-armor/model-armor-agentspace-integration) |
| Locations & Multi-Regions | [https://docs.cloud.google.com/model-armor/locations](https://docs.cloud.google.com/model-armor/locations) |
