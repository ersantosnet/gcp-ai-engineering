# Lesson 06.2 — Cloud Monitoring Dashboards, Alerting Policies, & Troubleshooting Playbook

> **Module:** `06_observability_governance_and_capstone` | **Lesson Folder:** `06_02_cloud_monitoring_dashboards_and_troubleshooting` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

Cloud Logging gives you individual security camera clips; **Cloud Monitoring** gives you the **live air-traffic radar** (request volume by filter, P95 sanitization latency, block-rate spikes, and `403`/`400` error rates) plus a systematic **Troubleshooting Playbook** for the 5 most common production failures.

---

## 2. 😈 The Attack ("Before Model Armor")

On-call engineers encounter: (1) `403 PERMISSION_DENIED` on `modelarmor.googleapis.com`, (2) `400 InvalidDocumentInputException` on a 40-byte file, or (3) a sudden 10x spike in `pi_and_jailbreak` detections.

```text
Troubleshooting Playbook: 403 Global Endpoint | 400 <69B File | 400 safety_settings Conflict | DLP Service Agent IAM
```

---

## 3. 🛡️ Model Armor in Action ("After")

We build a Cloud Monitoring dashboard JSON definition tracking filter match rates and latency, and run an automated diagnostic classifier that maps production exceptions to exact remediation steps.

```mermaid
flowchart LR
    METRICS["Model Armor Metrics"] --> DASH["📊 Cloud Monitoring Dashboard"]
    DASH --> ALERT["🚨 Spike Alert Policy"]
    ERR["400 / 403 / 429 Exception"] --> PLAY["🛠️ Automated Troubleshooting Playbook"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Top 3 Causes of `403 PERMISSION_DENIED`:** (1) Calling template/sanitize on `modelarmor.googleapis.com` instead of `modelarmor.{location}.rep.googleapis.com`, (2) missing `roles/modelarmor.user` on the caller SA, or (3) missing `roles/dlp.user` on the Model Armor service agent when using SDP Advanced.
- **Top 2 Causes of `400 INVALID_ARGUMENT`:** (1) `ByteDataItem` smaller than 69 bytes or larger than 4 MB, or (2) passing both `model_armor_config` and `safety_settings` to Vertex AI.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `diagnose_model_armor_error_and_build_dashboard()` to classify common Model Armor exceptions into actionable fixes and validate a Cloud Monitoring dashboard spec.

1. Open [`exercise.py`](./exercise.py) and implement `diagnose_model_armor_error_and_build_dashboard`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Monitoring Dashboard | [https://docs.cloud.google.com/model-armor/monitoring-dashboard](https://docs.cloud.google.com/model-armor/monitoring-dashboard) |
| Model Armor Troubleshooting Guide | [https://docs.cloud.google.com/model-armor/troubleshooting](https://docs.cloud.google.com/model-armor/troubleshooting) |
| Model Armor Support & Escalation | [https://docs.cloud.google.com/model-armor/support](https://docs.cloud.google.com/model-armor/support) |
