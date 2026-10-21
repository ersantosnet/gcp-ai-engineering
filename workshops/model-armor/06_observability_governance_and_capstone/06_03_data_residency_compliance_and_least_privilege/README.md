# Lesson 06.3 — Data Residency, Compliance Boundaries, & Least-Privilege IAM Architecture

> **Module:** `06_observability_governance_and_capstone` | **Lesson Folder:** `06_03_data_residency_compliance_and_least_privilege` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

For regulated industries (banking, healthcare, public sector), **where** your security scanner runs and **who** can modify its rules matter just as much as what it blocks. Model Armor's **Regional Endpoint (`rep.googleapis.com`)** guarantees that European prompts inspected at `modelarmor.europe-west4.rep.googleapis.com` never leave `europe-west4`.

---

## 2. 😈 The Attack ("Before Model Armor")

An EU healthcare application accidentally routes patient prompts to `modelarmor.us-central1.rep.googleapis.com` or grants `roles/modelarmor.admin` to its public-facing Cloud Run service account.

```text
EU Jurisdiction -> modelarmor.europe-west4.rep.googleapis.com + roles/modelarmor.user
```

---

## 3. 🛡️ Model Armor in Action ("After")

We build an automated Data Residency & IAM Compliance Auditor that verifies: (1) endpoint/template jurisdiction alignment (`us-central1`, `europe-west4`, `asia-southeast1`), and (2) strict separation of duties between `roles/modelarmor.admin`, `roles/modelarmor.user`, and `roles/modelarmor.viewer`.

```mermaid
flowchart TD
    EU["🇪🇺 EU Patient Prompt"] --> REP["modelarmor.europe-west4.rep.googleapis.com"]
    REP --> TMPL["projects/{p}/locations/europe-west4/templates/{t}"]
    SA["Cloud Run Runtime SA<br/>(roles/modelarmor.user ONLY)"] --> REP
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Endpoint-Template Jurisdiction Match:** Calling a `us-central1` template through `modelarmor.europe-west4.rep.googleapis.com` is rejected with `400 InvalidArgument`.
- **Zero-Persistence Guarantee:** When `log_sanitize_operations=False`, Model Armor processes prompts and responses in memory without persisting customer payload data at rest.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `audit_residency_and_iam_compliance()` to verify cross-region template/endpoint rejection and enforce least-privilege IAM role bindings.

1. Open [`exercise.py`](./exercise.py) and implement `audit_residency_and_iam_compliance`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Data Residency | [https://docs.cloud.google.com/model-armor/data-residency](https://docs.cloud.google.com/model-armor/data-residency) |
| Model Armor Compliance & Certifications | [https://docs.cloud.google.com/model-armor/compliance](https://docs.cloud.google.com/model-armor/compliance) |
| Model Armor Best Practices | [https://docs.cloud.google.com/model-armor/best-practices](https://docs.cloud.google.com/model-armor/best-practices) |
| Access Control with IAM | [https://docs.cloud.google.com/model-armor/access-control/access-control-iam](https://docs.cloud.google.com/model-armor/access-control/access-control-iam) |
| IAM Roles & Permissions | [https://docs.cloud.google.com/model-armor/access-control/roles-permissions](https://docs.cloud.google.com/model-armor/access-control/roles-permissions) |
