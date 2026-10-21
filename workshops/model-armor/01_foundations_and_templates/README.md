# Module 01 — Foundations, Templates & Your First Guarded Gemini Call

| Lesson | Topic | Key APIs & Concepts |
| :--- | :--- | :--- |
| [`01_01_threat_landscape_and_first_sanitize`](./01_01_threat_landscape_and_first_sanitize/README.md) | GenAI Threat Landscape & Regional Endpoints | `sanitize_user_prompt`, `modelarmor.{location}.rep.googleapis.com` vs global `403` |
| [`01_02_templates_101_crud_and_metadata`](./01_02_templates_101_crud_and_metadata/README.md) | Templates 101: CRUD & `TemplateMetadata` | `create_template`, `get_template`, `list_templates`, `update_template`, `delete_template`, `INSPECT_ONLY` vs `INSPECT_AND_BLOCK` |
| [`01_03_anatomy_of_sanitization_result`](./01_03_anatomy_of_sanitization_result/README.md) | Anatomy of `SanitizationResult` | `filter_match_state`, `invocation_result`, `execution_state`, `DetectionConfidenceLevel` |
| [`01_04_guarded_gemini_chat_loop`](./01_04_guarded_gemini_chat_loop/README.md) | Guarded Vertex AI Gemini Chat Loop | `types.ModelArmorConfig`, mutual exclusivity with `safety_settings`, pre/post screening |

## Official Model Armor Documentation References

| Topic | Official Link |
| :--- | :--- |
| Model Armor Overview | [https://docs.cloud.google.com/model-armor/overview](https://docs.cloud.google.com/model-armor/overview) |
| Manage Templates | [https://docs.cloud.google.com/model-armor/manage-templates](https://docs.cloud.google.com/model-armor/manage-templates) |
| Sanitize Prompts and Responses | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
| Vertex AI Integration | [https://docs.cloud.google.com/model-armor/model-armor-vertex-integration](https://docs.cloud.google.com/model-armor/model-armor-vertex-integration) |
