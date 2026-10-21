# 🛠️ Model Armor Troubleshooting Error Matrix

| HTTP / gRPC Error | Message Snippet | Root Cause | Fix |
| :--- | :--- | :--- | :--- |
| `403 PERMISSION_DENIED` | `Global endpoint 'modelarmor.googleapis.com' does not support...` | Calling template/sanitize on global endpoint | Set `ClientOptions(api_endpoint=f"modelarmor.{location}.rep.googleapis.com")` |
| `400 INVALID_ARGUMENT` | `InvalidDocumentInputException` (`< 69 bytes`) | Uploaded `ByteDataItem` is smaller than 69 bytes | Pad or reject files `< 69 bytes` before calling `sanitizeUserPrompt` |
| `400 INVALID_ARGUMENT` | `safety_settings must not be supplied` | Passing both `model_armor_config` and `safety_settings` | Remove `safety_settings` from `GenerateContentConfig` |
| `400 INVALID_ARGUMENT` | `Template violates active FloorSetting` | Template filter sensitivity is lower than `FloorSetting` | Increase template filter sensitivity to match or exceed the floor |
| `429 RESOURCE_EXHAUSTED` | `Quota exceeded` | Regional QPS burst | Wrap calls in `ma_lab.retry.call_with_backoff()` |

- **Reference:** [https://docs.cloud.google.com/model-armor/troubleshooting](https://docs.cloud.google.com/model-armor/troubleshooting)
