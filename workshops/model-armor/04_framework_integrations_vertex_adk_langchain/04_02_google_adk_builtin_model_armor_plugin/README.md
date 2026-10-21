# Lesson 04.2 — Google ADK Integration: Built-In `ModelArmorPlugin` & `ModelArmorConfig`

> **Module:** `04_framework_integrations_vertex_adk_langchain` | **Lesson Folder:** `04_02_google_adk_builtin_model_armor_plugin` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

Google ADK ships with a first-party global plugin (`google.adk.integrations.model_armor.ModelArmorPlugin`) that automatically attaches `before_model_callback` and `after_model_callback` to every agent in your `Runner`. When a prompt or model output violates your template, the plugin short-circuits the LLM call and tags the response with `custom_metadata={'model_armor_blocked': True}`.

---

## 2. 😈 The Attack ("Before Model Armor")

An attacker sends `PI-001` to an ADK agent, or a compromised model response attempts to return a malware link (`URI-002`).

```text
from google.adk.integrations.model_armor import ModelArmorPlugin, ModelArmorConfig
```

---

## 3. 🛡️ Model Armor in Action ("After")

We instantiate the real `google.adk.integrations.model_armor.ModelArmorPlugin` with `ModelArmorConfig`, invoke its `before_model_callback` and `after_model_callback`, and verify that `LlmResponse.custom_metadata == {'model_armor_blocked': True}` and `block_on_screening_failure=True` (fail-closed) work as designed.

```mermaid
flowchart LR
    U["ADK User Turn"] --> BMC["ModelArmorPlugin.before_model_callback"]
    BMC -->|"MATCH_FOUND"| SHORT["Short-Circuit LlmResponse<br/>custom_metadata={'model_armor_blocked': True}"]
    BMC -->|"NO_MATCH_FOUND"| LLM["ADK LlmAgent"]
    LLM --> AMC["ModelArmorPlugin.after_model_callback"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Template Path Validation in `ModelArmorPlugin`:** `ModelArmorPlugin.__init__` calls `ModelArmorAsyncClient.parse_template_path()` and raises `ValueError` if `prompt_template_name` is not a full `projects/{p}/locations/{l}/templates/{t}` resource path.
- **Fail-Closed Default (`block_on_screening_failure=True`):** If the Model Armor API raises an exception, `ModelArmorPlugin` blocks the turn by default unless `block_on_screening_failure=False`.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `test_adk_model_armor_plugin()` using `google.adk.integrations.model_armor.ModelArmorPlugin` to verify `before_model_callback` blocks `PI-001` and sets `custom_metadata={'model_armor_blocked': True}`.

1. Open [`exercise.py`](./exercise.py) and implement `test_adk_model_armor_plugin`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Overview & Integrations | [https://docs.cloud.google.com/model-armor/integrations](https://docs.cloud.google.com/model-armor/integrations) |
| Model Armor Gemini Enterprise Integration | [https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration](https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration) |
| Sanitize Prompts and Responses | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
