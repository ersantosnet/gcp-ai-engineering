# Lesson 04.1 — Vertex AI Gemini Integration: Inline `ModelArmorConfig` vs. `AiPlatformFloorSetting`

> **Module:** `04_framework_integrations_vertex_adk_langchain` | **Lesson Folder:** `04_01_vertex_ai_inline_config_and_floor_enforcement` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

With **Vertex AI Gemini**, you get two layers of defense: **per-request inline `types.ModelArmorConfig`** (where the developer explicitly chooses a prompt and response template) and **Project-wide `AiPlatformFloorSetting`** (where the platform automatically screens Vertex AI calls even if a developer forgot to pass `model_armor_config`!).

---

## 2. 😈 The Attack ("Before Model Armor")

1. A developer supplies both `model_armor_config` and `safety_settings` in `GenerateContentConfig`, triggering a `400 INVALID_ARGUMENT`.
2. An unguarded microservice calls Vertex AI without specifying a template, relying on `AiPlatformFloorSetting(inspect_and_block=True)`.

```text
types.GenerateContentConfig(model_armor_config=types.ModelArmorConfig(prompt_template_name=..., response_template_name=...))
```

---

## 3. 🛡️ Model Armor in Action ("After")

We construct a valid `types.ModelArmorConfig`, verify the `safety_settings` mutual-exclusivity rule, inspect `finish_reason == 'MODEL_ARMOR'`, and configure `AiPlatformFloorSetting` (`inspect_only` vs `inspect_and_block`).

```mermaid
flowchart LR
    APP["google-genai Client"] -->|"GenerateContentConfig(model_armor_config=...)"| VAI["Vertex AI Gemini Endpoint"]
    FS["AiPlatformFloorSetting<br/>(inspect_and_block=True)"] -.->|"Project Baseline"| VAI
    VAI -->|"Blocked"| FR["finish_reason = MODEL_ARMOR"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Never Combine `model_armor_config` and `safety_settings`:** In `google-genai`, supplying both fields in `GenerateContentConfig` fails validation immediately.
- **`AiPlatformFloorSetting` Modes:** Set `inspect_only=True` during initial rollout to audit findings in Cloud Logging before flipping `inspect_and_block=True`.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `verify_vertex_inline_and_floor_config()` to test inline `ModelArmorConfig` blocking (`finish_reason == 'MODEL_ARMOR'`) and configure `AiPlatformFloorSetting`.

1. Open [`exercise.py`](./exercise.py) and implement `verify_vertex_inline_and_floor_config`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Vertex AI Integration | [https://docs.cloud.google.com/model-armor/model-armor-vertex-integration](https://docs.cloud.google.com/model-armor/model-armor-vertex-integration) |
| Configure Floor Settings (AI Platform) | [https://docs.cloud.google.com/model-armor/configure-floor-settings](https://docs.cloud.google.com/model-armor/configure-floor-settings) |
| REST Resource: FloorSetting (`AiPlatformFloorSetting`) | [https://docs.cloud.google.com/model-armor/reference/rest/v1/FloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/FloorSetting) |
