# Lesson 06.1 — Cloud Logging & Cloud Audit Logs (`log_sanitize_operations` & SIEM Queries)

> **Module:** `06_observability_governance_and_capstone` | **Lesson Folder:** `06_01_cloud_logging_and_audit_logs` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

Blocking an attack is only half the job—your SOC / SecOps team needs **structured telemetry**. Model Armor emits **two distinct log streams**: (1) **Operational Sanitization Logs** (controlled by `TemplateMetadata.log_sanitize_operations=True`) and (2) **Cloud Audit Logs** (`cloudaudit.googleapis.com/activity` for Admin Writes like template/floor edits, and `cloudaudit.googleapis.com/data_access` for `SanitizeUserPrompt` / `SanitizeModelResponse` calls).

---

## 2. 😈 The Attack ("Before Model Armor")

A rogue insider modifies a production template to weaken a filter, or an external IP launches a coordinated prompt-injection campaign across multiple endpoints.

```text
resource.type="modelarmor.googleapis.com/Template" AND jsonPayload.sanitizationResult.filterMatchState="MATCH_FOUND"
```

---

## 3. 🛡️ Model Armor in Action ("After")

We configure `log_template_operations=True` and `log_sanitize_operations=True`, generate structured Cloud Logging / Audit Log entries, and run a local Log Explorer filter parser to detect both admin policy changes and attack spikes.

```mermaid
flowchart TD
    MA["Model Armor API"] -->|"log_sanitize_operations=True"| OPS["Sanitization Operational Logs"]
    MA -->|"Admin Activity"| ADM["cloudaudit.googleapis.com/activity<br/>(Create/Update/Delete Template & Floor)"]
    MA -->|"Data Access"| DAT["cloudaudit.googleapis.com/data_access<br/>(SanitizeUserPrompt / Response)"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Sensitive Payload Logging:** If `log_sanitize_operations=True` is enabled, ensure Cloud Logging bucket IAM is restricted to authorized security analysts because log payloads include sanitization details.
- **Data Access Audit Logs Are Opt-In:** In Google Cloud IAM -> Audit Logs, `DATA_READ` / `DATA_WRITE` for `modelarmor.googleapis.com` must be explicitly enabled if you want `cloudaudit.googleapis.com/data_access` records.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `analyze_model_armor_audit_and_ops_logs()` to filter simulated Cloud Logging records and identify blocked requests and admin template mutations.

1. Open [`exercise.py`](./exercise.py) and implement `analyze_model_armor_audit_and_ops_logs`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Configure Logging for Model Armor | [https://docs.cloud.google.com/model-armor/configure-logging](https://docs.cloud.google.com/model-armor/configure-logging) |
| Model Armor Cloud Audit Logging | [https://docs.cloud.google.com/model-armor/audit-logging-model-armor](https://docs.cloud.google.com/model-armor/audit-logging-model-armor) |
| Manage Templates (`TemplateMetadata`) | [https://docs.cloud.google.com/model-armor/manage-templates](https://docs.cloud.google.com/model-armor/manage-templates) |
