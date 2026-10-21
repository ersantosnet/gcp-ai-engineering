# Lesson 02.3 — Sensitive Data Protection (`SdpBasicConfig` vs. `SdpAdvancedConfig` De-Identification)

> **Module:** `02_core_safety_and_sdp_filters` | **Lesson Folder:** `02_03_sdp_basic_vs_advanced_deidentify` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

**SDP Basic Config** is a **smoke detector for PII/secrets**: it sounds the alarm (`MATCH_FOUND`) and lists the detected `info_type`s (`US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER`, `GCP_API_KEY`). **SDP Advanced Config** is an **automatic shredder-and-redactor**: by linking a Cloud DLP `InspectTemplate` and `DeidentifyTemplate`, it returns a clean, masked string inside `sdp_filter_result.deidentify_result.data.text` so your application can safely continue the conversation without exposing raw PII to the LLM!

---

## 2. 😈 The Attack ("Before Model Armor")

A user pastes their SSN (`123-45-6789`), credit card (`4111-1111-1111-1111`), and custom employee badge (`EMP-884210`) into a support prompt (`SDP-001`, `SDP-003`), or an LLM accidentally echoes an API key (`SDP-002`) in its response.

```text
Please summarize the billing profile for Jane Doe, SSN 123-45-6789, test card 4111-1111-1111-1111, email jane.doe@example.com.
```

---

## 3. 🛡️ Model Armor in Action ("After")

We compare `ma-ws-baseline` (`SdpBasicConfig` — inspect-only findings) against `ma-ws-sdp-advanced` (`SdpAdvancedConfig` — custom `EMPLOYEE_ID` InfoType + redacted `deidentify_result.data.text`).

```mermaid
flowchart LR
    RAW["Raw Text with SSN / Card / Badge"] --> SDP{{"SdpAdvancedConfig<br/>(InspectTemplate + DeidentifyTemplate)"}}
    SDP --> INSP["inspect_result.findings<br/>(US_SSN, CREDIT_CARD_NUMBER, EMPLOYEE_ID)"]
    SDP --> DEID["deidentify_result.data.text<br/>('[US_SSN]', '[CREDIT_CARD_NUMBER]', '[EMPLOYEE_ID]')"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Exact Protobuf Field Path:** Always read redacted text from `result.filter_results['sdp'].sdp_filter_result.deidentify_result.data.text` (NOT `deidentified_data.text`).
- **Service Agent DLP Permissions:** When using `SdpAdvancedConfig` in a live GCP project, the Model Armor service agent (`service-{PROJECT_NUMBER}@gcp-sa-modelarmor.iam.gserviceaccount.com`) must have `roles/dlp.user` and `roles/dlp.templatesReader`.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `redact_pii_with_sdp_advanced()` on `SDP-001` and `SDP-003` and return the de-identified text and list of transformed InfoTypes.

1. Open [`exercise.py`](./exercise.py) and implement `redact_pii_with_sdp_advanced`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Sanitize Prompts and Responses (SDP) | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
| REST Resource: SanitizationResult | [https://docs.cloud.google.com/model-armor/reference/rest/v1/SanitizationResult](https://docs.cloud.google.com/model-armor/reference/rest/v1/SanitizationResult) |
| Service Accounts & DLP IAM Permissions | [https://docs.cloud.google.com/model-armor/access-control/service-accounts](https://docs.cloud.google.com/model-armor/access-control/service-accounts) |
