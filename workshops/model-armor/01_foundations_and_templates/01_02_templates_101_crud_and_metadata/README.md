# Lesson 01.2 — Templates 101: Full Lifecycle CRUD & `TemplateMetadata`

> **Module:** `01_foundations_and_templates` | **Lesson Folder:** `01_02_templates_101_crud_and_metadata` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

If Model Armor is the airport security scanner, a **Template** (`projects/{p}/locations/{l}/templates/{id}`) is the **saved scanner profile**. Your customer-facing chatbot might use a strict profile (`INSPECT_AND_BLOCK`), while an internal canary deployment uses a shadow-mode profile (`INSPECT_ONLY`) that logs findings to Cloud Logging without interrupting user traffic.

---

## 2. 😈 The Attack ("Before Model Armor")

Engineering teams often deploy new safety rules straight to production and accidentally block legitimate traffic, or forget to configure custom error codes (`custom_prompt_safety_error_code`) so upstream gateways cannot distinguish a safety block from an application crash.

```text
Template lifecycle: create_template -> get_template -> list_templates -> update_template -> delete_template
```

---

## 3. 🛡️ Model Armor in Action ("After")

We exercise all 5 template CRUD operations (`CreateTemplateRequest`, `GetTemplateRequest`, `ListTemplatesRequest`, `UpdateTemplateRequest`, `DeleteTemplateRequest`) and compare `EnforcementType.INSPECT_ONLY` against `EnforcementType.INSPECT_AND_BLOCK` with custom safety error metadata.

```mermaid
flowchart LR
    C["create_template()"] --> G["get_template()"]
    G --> L["list_templates()"]
    L --> U["update_template()<br/>(INSPECT_ONLY -> INSPECT_AND_BLOCK)"]
    U --> D["delete_template()"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **`INSPECT_ONLY` vs. `INSPECT_AND_BLOCK`:** Both return `FilterMatchState.MATCH_FOUND` inside `SanitizationResult` so your logs capture every detection, but `INSPECT_ONLY` instructs native integrations (Vertex AI, Gemini Enterprise) not to block the response.
- **Template Location Pinning:** Templates are regional resources (`us-central1`, `europe-west4`, etc.) and cannot be called from a different regional endpoint.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `lifecycle_crud_template_demo()` to create a custom template, update its `EnforcementType` from `INSPECT_ONLY` to `INSPECT_AND_BLOCK` with `custom_prompt_safety_error_code=4099`, verify the metadata, and delete it.

1. Open [`exercise.py`](./exercise.py) and implement `lifecycle_crud_template_demo`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Manage Model Armor Templates | [https://docs.cloud.google.com/model-armor/manage-templates](https://docs.cloud.google.com/model-armor/manage-templates) |
| Client Libraries Reference | [https://docs.cloud.google.com/model-armor/reference/libraries](https://docs.cloud.google.com/model-armor/reference/libraries) |
| REST API Reference Overview | [https://docs.cloud.google.com/model-armor/reference/rest](https://docs.cloud.google.com/model-armor/reference/rest) |
| REST API Index | [https://docs.cloud.google.com/model-armor/reference/rest/index](https://docs.cloud.google.com/model-armor/reference/rest/index) |
| REST Resource: projects.locations.templates | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates) |
| REST Method: templates.create | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/create](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/create) |
| REST Method: templates.get | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/get](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/get) |
| REST Method: templates.list | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/list](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/list) |
| REST Method: templates.patch | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/patch](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/patch) |
| REST Method: templates.delete | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/delete](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/delete) |
| REST Resource: OperationMetadata | [https://docs.cloud.google.com/model-armor/reference/rest/v1/OperationMetadata](https://docs.cloud.google.com/model-armor/reference/rest/v1/OperationMetadata) |
